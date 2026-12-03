#!/usr/bin/env python3
"""Zero-dependency live website & technical stack auditor for lead qualification.

Usage:
    python audit_sites.py audit --input candidates.json --out audited.json
    python audit_sites.py check-url https://example.com https://example.org
"""

import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import re
import socket
import ssl
import sys
import time
import urllib.error
import urllib.request
from typing import Any

USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/126.0.0.0 Safari/537.36"
EMAIL_NOISE = (
    "sentry",
    "wix",
    "example",
    ".png",
    ".jpg",
    ".jpeg",
    ".webp",
    "godaddy",
    "latofonts",
    "astigmatic",
    "mysite.com",
    "indiantypefoundry",
    "press@google.com",
)
SOCIAL_DOMAINS = (
    "facebook.com",
    "instagram.com",
    "linkedin.com",
    "google.com/maps",
    "google.co",
    "google.com.au",
    "yelp.com",
    "yell.com",
)


def _ssl_context() -> ssl.SSLContext:
    """Create unverified TLS context only for public diagnostic reachability checks."""
    return ssl._create_unverified_context()


def fetch_page(url: str, timeout: int = 6, max_bytes: int = 180000) -> dict[str, Any]:
    """Fetch a public URL and measure status, latency, redirect target, and HTML."""
    socket.setdefaulttimeout(timeout)
    t0 = time.time()
    try:
        req = urllib.request.Request(
            url,
            headers={"User-Agent": USER_AGENT, "Accept": "text/html,application/xhtml+xml"},
        )
        with urllib.request.urlopen(req, timeout=timeout, context=_ssl_context()) as resp:
            raw = resp.read(max_bytes).decode("utf-8", "ignore")
            return {
                "status": resp.status,
                "final_url": resp.geturl(),
                "latency_s": round(time.time() - t0, 2),
                "error": None,
                "html": raw,
            }
    except urllib.error.HTTPError as err:
        return {
            "status": err.code,
            "final_url": url,
            "latency_s": round(time.time() - t0, 2),
            "error": f"HTTP {err.code}",
            "html": "",
        }
    except Exception as exc:
        return {
            "status": None,
            "final_url": url,
            "latency_s": round(time.time() - t0, 2),
            "error": str(exc)[:80],
            "html": "",
        }


def detect_cms(html_low: str) -> str:
    """Identify the front-end CMS/platform from HTML markers."""
    if "wp-content" in html_low or "wp-includes" in html_low:
        return "WordPress"
    if "wix.com" in html_low or "wixstatic.com" in html_low:
        return "Wix"
    if "squarespace" in html_low or "sqspcdn" in html_low:
        return "Squarespace"
    if "godaddy" in html_low or "wsimg.com" in html_low:
        return "GoDaddy"
    if "cdn.shopify.com" in html_low:
        return "Shopify"
    return "Custom"


def extract_clean_emails(html: str) -> list[str]:
    """Extract public business emails while filtering framework/template noise."""
    found = re.findall(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", html)
    clean = {
        email
        for email in found
        if len(email) <= 80 and not any(noise in email.lower() for noise in EMAIL_NOISE)
    }
    return sorted(clean)[:6]


def audit_html(url: str, html: str, status: int | None, final_url: str, latency_s: float, error: str | None) -> dict[str, Any]:
    """Produce a deterministic technical gap audit record from fetched page metrics."""
    low = (url or "").lower()
    if not url or any(dom in low for dom in SOCIAL_DOMAINS):
        return {
            "status": None,
            "final_url": url or "",
            "latency_s": None,
            "cms": "Social/Directory Only",
            "has_viewport": None,
            "has_form": None,
            "has_whatsapp": False,
            "emails": [],
            "website_status": "NO INDEPENDENT WEBSITE FOUND",
            "gap_summary": "No independent domain found (directory/social profile only).",
            "error": "NO_INDEPENDENT_SITE",
        }

    if error or not html:
        return {
            "status": status,
            "final_url": final_url,
            "latency_s": latency_s,
            "cms": "Unreachable",
            "has_viewport": None,
            "has_form": None,
            "has_whatsapp": False,
            "emails": [],
            "website_status": "WEBSITE EXISTS — TECHNICAL ISSUE OBSERVED",
            "gap_summary": f"Website unreachable on live audit ({error or 'empty response'}, {latency_s}s).",
            "error": error or "EMPTY_RESPONSE",
        }

    html_low = html.lower()
    cms = detect_cms(html_low)
    has_viewport = "viewport" in html_low
    has_form = "<form" in html_low
    has_whatsapp = bool(re.search(r"(?:wa\.me|api\.whatsapp\.com|whatsapp://)", html, re.I))
    emails = extract_clean_emails(html)

    gaps = []
    if not url.lower().startswith("https://") and not final_url.lower().startswith("https://"):
        gaps.append("non-HTTPS default URL")
    if latency_s >= 2.2:
        gaps.append(f"slow response latency ({latency_s}s)")
    if not has_viewport:
        gaps.append("fails mobile-first check (vp=False)")
    if not has_form:
        gaps.append("no inline HTML lead-capture form (form=False)")
    if not has_whatsapp:
        gaps.append("no WhatsApp instant lead capture (wa=False)")
    if not gaps:
        gaps.append(f"active {cms} stack with static flow (conversion/AI triage opportunity)")

    return {
        "status": status,
        "final_url": final_url,
        "latency_s": latency_s,
        "cms": cms,
        "has_viewport": has_viewport,
        "has_form": has_form,
        "has_whatsapp": has_whatsapp,
        "emails": emails,
        "website_status": "WEBSITE EXISTS — TECHNICAL ISSUE OBSERVED",
        "gap_summary": f"{cms} site ({latency_s}s): " + "; ".join(gaps) + ".",
        "error": None,
    }


def audit_url(url: str, timeout: int = 6) -> dict[str, Any]:
    """Fetch and audit a single URL."""
    if not url or any(dom in url.lower() for dom in SOCIAL_DOMAINS):
        return audit_html(url, "", None, url, 0.0, "NO_INDEPENDENT_SITE")
    res = fetch_page(url, timeout=timeout)
    return audit_html(url, res["html"], res["status"], res["final_url"], res["latency_s"], res["error"])


def audit_candidate(record: dict[str, Any], timeout: int = 6) -> dict[str, Any]:
    """Attach live audit telemetry to a candidate dictionary."""
    out = dict(record)
    out["audit"] = audit_url(str(record.get("website") or ""), timeout=timeout)
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Live website technical & stack auditor")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_urls = sub.add_parser("check-url", help="Audit one or more URLs and print JSON results")
    p_urls.add_argument("urls", nargs="+", help="URLs to check")
    p_urls.add_argument("--timeout", type=int, default=6)

    p_batch = sub.add_parser("audit", help="Audit a JSON list of candidate dicts")
    p_batch.add_argument("--input", required=True, help="Path to JSON array of candidate dicts")
    p_batch.add_argument("--out", required=True, help="Path to write audited JSON")
    p_batch.add_argument("--workers", type=int, default=10)
    p_batch.add_argument("--timeout", type=int, default=6)

    args = parser.parse_args(argv)
    if args.cmd == "check-url":
        results = [{"url": u, "audit": audit_url(u, timeout=args.timeout)} for u in args.urls]
        print(json.dumps(results, indent=2))
        return 0

    with open(args.input, "r", encoding="utf-8") as fh:
        candidates = json.load(fh)
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        audited = list(pool.map(lambda c: audit_candidate(c, timeout=args.timeout), candidates))
    with open(args.out, "w", encoding="utf-8") as fh:
        json.dump(audited, fh, indent=2)
    wa_true = sum(1 for c in audited if c.get("audit", {}).get("has_whatsapp"))
    print(f"Audited {len(audited)} candidates -> {args.out} (wa=True active stacks: {wa_true})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
