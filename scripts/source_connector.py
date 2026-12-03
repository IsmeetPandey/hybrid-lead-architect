#!/usr/bin/env python3
"""Universal lead source parser & schema inspector (Google Drive, Google Sheets, XLSX, CSV).

Auto-detects source type from URL or file path, extracts Google file/folder IDs,
reads headers, row counts, Lead ID prefixes/counters, and builds a normalized duplicate
blacklist across names, phones, and domains.
"""

import argparse
import csv
import json
import os
import re
import sys
from typing import Any
from urllib.parse import urlparse


def norm_name(value: str) -> str:
    """Normalize company names for strict fuzzy duplicate matching."""
    return re.sub(r"[^a-z0-9]", "", (value or "").lower())


def norm_phone(value: str) -> str:
    """Extract trailing 9 digits for cross-format phone deduplication."""
    digits = re.sub(r"\D", "", value or "")
    return digits[-9:] if len(digits) >= 7 else ""


def norm_domain(url: str) -> str:
    """Extract root host from a URL without scheme or www."""
    if not url:
        return ""
    try:
        host = urlparse(url if "://" in url else f"https://{url}").netloc.lower()
        return host.removeprefix("www.")
    except Exception:
        return ""


def parse_source_reference(ref: str) -> dict[str, Any]:
    """Identify whether a user-supplied source is a Google Sheet, Drive File/Folder, or local file."""
    text = (ref or "").strip()
    if "docs.google.com/spreadsheets/d/" in text:
        m = re.search(r"/spreadsheets/d/([A-Za-z0-9_-]+)", text)
        return {"kind": "gsheet_or_drive_xlsx", "id": m.group(1) if m else "", "source": text}
    if "drive.google.com/drive" in text and "/folders/" in text:
        m = re.search(r"/folders/([A-Za-z0-9_-]+)", text)
        return {"kind": "gdrive_folder", "id": m.group(1) if m else "", "source": text}
    if "drive.google.com/file/d/" in text or "id=" in text:
        m = re.search(r"(?:/d/|id=)([A-Za-z0-9_-]+)", text)
        return {"kind": "gdrive_file", "id": m.group(1) if m else "", "source": text}
    ext = os.path.splitext(text)[1].lower()
    if ext == ".csv":
        return {"kind": "local_csv", "id": "", "source": text}
    if ext in (".xlsx", ".xlsm"):
        return {"kind": "local_xlsx", "id": "", "source": text}
    return {"kind": "unknown", "id": "", "source": text}


def _find_col(headers: list[str], keywords: tuple[str, ...], default_idx: int | None = None) -> int | None:
    for idx, h in enumerate(headers):
        low = (h or "").lower()
        if any(kw in low for kw in keywords):
            return idx
    return default_idx


def _extract_id_counters(lead_ids: list[str]) -> tuple[str, dict[str, int]]:
    """Detect prefix patterns such as KW-US-129 or LEAD-US-010 and track max counters."""
    prefix = "LEAD"
    counters: dict[str, int] = {}
    for lid in lead_ids:
        m = re.match(r"^([A-Za-z0-9]+)-([A-Z]{2})-(\d+)$", str(lid or "").strip())
        if m:
            prefix = m.group(1)
            code = m.group(2)
            num = int(m.group(3))
            counters[code] = max(counters.get(code, 0), num)
    return prefix, counters


def inspect_csv(path: str) -> dict[str, Any]:
    """Inspect a local CSV file and build deduplication metadata."""
    with open(path, "r", encoding="utf-8-sig", newline="") as fh:
        rows = list(csv.reader(fh))
    if not rows:
        return {"kind": "local_csv", "path": path, "headers": [], "row_count": 0, "existing_names": [], "existing_phones": [], "existing_domains": []}

    headers = rows[0]
    data = [r for r in rows[1:] if any(str(c or "").strip() for c in r)]
    id_i = _find_col(headers, ("lead id", "id"), 0)
    nm_i = _find_col(headers, ("company", "business name"), 3 if len(headers) > 3 else 0)
    ph_i = _find_col(headers, ("phone", "mobile", "whatsapp"), None)
    wb_i = _find_col(headers, ("website", "domain", "url"), None)

    lids = [r[id_i] for r in data if id_i is not None and id_i < len(r)]
    prefix, counters = _extract_id_counters(lids)

    names = sorted({norm_name(r[nm_i]) for r in data if nm_i is not None and nm_i < len(r) and norm_name(r[nm_i])})
    phones = sorted({norm_phone(r[ph_i]) for r in data if ph_i is not None and ph_i < len(r) and norm_phone(r[ph_i])})
    domains = sorted({norm_domain(r[wb_i]) for r in data if wb_i is not None and wb_i < len(r) and norm_domain(r[wb_i])})

    return {
        "kind": "local_csv",
        "path": path,
        "headers": headers,
        "row_count": len(data),
        "last_row": len(data) + 1,
        "id_prefix": prefix,
        "max_ids": counters,
        "existing_names": names,
        "existing_phones": phones,
        "existing_domains": domains,
    }


def inspect_xlsx(path: str) -> dict[str, Any]:
    """Inspect an Excel workbook across all tabs without modifying it."""
    try:
        import openpyxl
    except ImportError as exc:
        raise RuntimeError("openpyxl is required to inspect .xlsx files (pip install openpyxl)") from exc

    wb = openpyxl.load_workbook(path, read_only=True, data_only=False)
    tabs_info: dict[str, Any] = {}
    primary_name = "Qualified Leads" if "Qualified Leads" in wb.sheetnames else wb.sheetnames[0]

    existing_names, existing_phones, existing_domains, lids = set(), set(), set(), []
    primary_headers: list[str] = []

    for name in wb.sheetnames:
        ws = wb[name]
        rows_iter = ws.iter_rows(values_only=True)
        header_row = next(rows_iter, None)
        headers = [str(h) if h is not None else "" for h in (header_row or [])]
        while headers and headers[-1] == "":
            headers.pop()

        last_non_empty = 1 if header_row else 0
        count = 0
        if name == primary_name:
            primary_headers = headers
            id_i = _find_col(headers, ("lead id", "id"), 0)
            nm_i = _find_col(headers, ("company", "business name"), 3 if len(headers) > 3 else 0)
            ph_i = _find_col(headers, ("phone", "mobile"), None)
            wb_i = _find_col(headers, ("website",), None)
            for idx, r in enumerate(rows_iter, start=2):
                if any(v is not None and str(v).strip() != "" for v in r):
                    last_non_empty = idx
                    count += 1
                    if id_i is not None and id_i < len(r) and r[id_i]:
                        lids.append(str(r[id_i]))
                    if nm_i is not None and nm_i < len(r) and r[nm_i]:
                        nn = norm_name(str(r[nm_i]))
                        if nn:
                            existing_names.add(nn)
                    if ph_i is not None and ph_i < len(r) and r[ph_i]:
                        np_val = norm_phone(str(r[ph_i]))
                        if np_val:
                            existing_phones.add(np_val)
                    if wb_i is not None and wb_i < len(r) and r[wb_i]:
                        nd = norm_domain(str(r[wb_i]))
                        if nd and "google." not in nd and "facebook." not in nd:
                            existing_domains.add(nd)
        else:
            for idx, r in enumerate(rows_iter, start=2):
                if any(v is not None and str(v).strip() != "" for v in r):
                    last_non_empty = idx
                    count += 1
        tabs_info[name] = {"last_row": last_non_empty, "data_rows": count, "headers": headers}

    wb.close()
    prefix, counters = _extract_id_counters(lids)
    return {
        "kind": "local_xlsx",
        "path": path,
        "primary_tab": primary_name,
        "tabs": tabs_info,
        "headers": primary_headers,
        "row_count": tabs_info[primary_name]["data_rows"],
        "last_row": tabs_info[primary_name]["last_row"],
        "id_prefix": prefix,
        "max_ids": counters,
        "existing_names": sorted(existing_names),
        "existing_phones": sorted(existing_phones),
        "existing_domains": sorted(existing_domains),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Inspect lead pipeline source files or URLs")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_url = sub.add_parser("parse-url", help="Classify a Google Sheet/Drive URL or file path")
    p_url.add_argument("source", help="URL or file path")

    p_ins = sub.add_parser("inspect", help="Inspect a local XLSX or CSV source")
    p_ins.add_argument("path", help="Local .xlsx or .csv file path")
    p_ins.add_argument("--summary-only", action="store_true", help="Omit full duplicate lists")

    args = parser.parse_args(argv)
    if args.cmd == "parse-url":
        print(json.dumps(parse_source_reference(args.source), indent=2))
        return 0

    ref = parse_source_reference(args.path)
    if ref["kind"] == "local_csv":
        report = inspect_csv(args.path)
    elif ref["kind"] == "local_xlsx":
        report = inspect_xlsx(args.path)
    else:
        print(json.dumps({"error": f"Unsupported local file type for inspect: {args.path}", "parsed": ref}))
        return 2

    if args.summary_only:
        report["existing_names_count"] = len(report.pop("existing_names", []))
        report["existing_phones_count"] = len(report.pop("existing_phones", []))
        report["existing_domains_count"] = len(report.pop("existing_domains", []))
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
