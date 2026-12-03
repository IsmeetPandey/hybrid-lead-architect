import http.server
import importlib.util
import json
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = ROOT / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import audit_sites
import source_connector
import sync_pipeline

HAS_OPENPYXL = importlib.util.find_spec("openpyxl") is not None


class _FixtureHandler(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/clean-form":
            body = (
                "<html><head><meta name='viewport' content='width=device-width'>"
                "<script src='/wp-content/themes/demo/app.js'></script></head>"
                "<body><form><input name='email'></form>"
                "<a href='mailto:hello@demoroofing-acme.com'>Email</a>"
                "<a href='mailto:filler@godaddy.com'>Noise</a></body></html>"
            ).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        elif self.path == "/legacy-no-form":
            body = (
                "<html><head><title>Legacy</title></head>"
                "<body>Contact: office@legacy-acme.org</body></html>"
            ).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        else:
            self.send_response(500)
            self.end_headers()

    def log_message(self, format, *args):
        return


class TestSourceConnector(unittest.TestCase):
    def test_parse_source_reference_variants(self):
        gsheet = source_connector.parse_source_reference(
            "https://docs.google.com/spreadsheets/d/abc123XYZ_99/edit#gid=0"
        )
        self.assertEqual(gsheet["kind"], "gsheet_or_drive_xlsx")
        self.assertEqual(gsheet["id"], "abc123XYZ_99")

        folder = source_connector.parse_source_reference(
            "https://drive.google.com/drive/u/1/folders/folder987_ID"
        )
        self.assertEqual(folder["kind"], "gdrive_folder")
        self.assertEqual(folder["id"], "folder987_ID")

        gfile = source_connector.parse_source_reference(
            "https://drive.google.com/file/d/file555_ID/view"
        )
        self.assertEqual(gfile["kind"], "gdrive_file")
        self.assertEqual(gfile["id"], "file555_ID")

        self.assertEqual(source_connector.parse_source_reference("leads.csv")["kind"], "local_csv")
        self.assertEqual(source_connector.parse_source_reference("leads.xlsx")["kind"], "local_xlsx")
        self.assertEqual(source_connector.parse_source_reference("create")["kind"], "unknown")

    def test_normalizers(self):
        self.assertEqual(source_connector.norm_name("Northside Roofing Co."), "northsideroofingco")
        self.assertEqual(source_connector.norm_phone("+1 (512) 555-0148"), "125550148")
        self.assertEqual(source_connector.norm_domain("https://www.Example.COM/contact"), "example.com")


class TestAuditSites(unittest.TestCase):
    def test_audit_html_social_and_cms_detection(self):
        social = audit_sites.audit_html("https://www.facebook.com/demo-roofer", "", None, "", 0.0, None)
        self.assertEqual(social["website_status"], "NO INDEPENDENT WEBSITE FOUND")
        self.assertFalse(social["has_whatsapp"])

        wp_html = (
            "<html><head><meta name='viewport' content='width=device-width'>"
            "<link rel='stylesheet' href='/wp-content/style.css'></head>"
            "<body><a href='https://wa.me/15125550148'>Chat</a>"
            "<span>sales@roofers-acme.com</span>"
            "<span>user@example.com</span>"
            "<span>filler@godaddy.com</span></body></html>"
        )
        res = audit_sites.audit_html("https://roofers-acme.com", wp_html, 200, "https://roofers-acme.com", 2.5, None)
        self.assertEqual(res["cms"], "WordPress")
        self.assertTrue(res["has_viewport"])
        self.assertFalse(res["has_form"])
        self.assertTrue(res["has_whatsapp"])
        self.assertEqual(res["emails"], ["sales@roofers-acme.com"])
        self.assertIn("slow response latency", res["gap_summary"])

    def test_live_localhost_http_audit(self):
        server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _FixtureHandler)
        port = server.server_address[1]
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            r1 = audit_sites.audit_url(f"http://127.0.0.1:{port}/clean-form", timeout=5)
            self.assertEqual(r1["status"], 200)
            self.assertEqual(r1["cms"], "WordPress")
            self.assertTrue(r1["has_viewport"])
            self.assertTrue(r1["has_form"])
            self.assertFalse(r1["has_whatsapp"])
            self.assertEqual(r1["emails"], ["hello@demoroofing-acme.com"])

            r2 = audit_sites.audit_url(f"http://127.0.0.1:{port}/legacy-no-form", timeout=5)
            self.assertEqual(r2["cms"], "Custom")
            self.assertFalse(r2["has_viewport"])
            self.assertFalse(r2["has_form"])
            self.assertIn("office@legacy-acme.org", r2["emails"])
        finally:
            server.shutdown()
            server.server_close()


class TestSyncPipeline(unittest.TestCase):
    def _sample_leads(self):
        return json.loads((ROOT / "templates" / "sample_leads.json").read_text(encoding="utf-8"))

    def test_validate_leads_enforces_hard_gates(self):
        schema = sync_pipeline.load_schema()
        leads = self._sample_leads()
        self.assertEqual(sync_pipeline.validate_leads(leads, set(), set(), set(), schema), [])

        bad_rating = [dict(leads[0], rating=3.8)]
        self.assertTrue(sync_pipeline.validate_leads(bad_rating, set(), set(), set(), schema))

        bad_score = [dict(leads[0], score=60)]
        self.assertTrue(sync_pipeline.validate_leads(bad_score, set(), set(), set(), schema))

        dup_phone = sync_pipeline.validate_leads(leads, set(), {"125550148"}, set(), schema)
        self.assertTrue(dup_phone)

        banned = [dict(leads[0], owner="Not verified")]
        self.assertTrue(sync_pipeline.validate_leads(banned, set(), set(), set(), schema))

    def test_csv_init_append_inspect_verify_roundtrip(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            target = tmp_path / "pipeline.csv"
            leads_json = tmp_path / "leads.json"
            leads_json.write_text(json.dumps(self._sample_leads()), encoding="utf-8")

            for cmd in (
                [sys.executable, str(SCRIPTS_DIR / "sync_pipeline.py"), "init", "--out", str(target)],
                [
                    sys.executable,
                    str(SCRIPTS_DIR / "sync_pipeline.py"),
                    "append",
                    "--target",
                    str(target),
                    "--leads",
                    str(leads_json),
                    "--rep",
                    "Alex",
                    "--model",
                    "TestModel",
                    "--date",
                    "2026-12-03",
                ],
                [sys.executable, str(SCRIPTS_DIR / "sync_pipeline.py"), "verify", "--target", str(target), "--min-rows", "1"],
            ):
                proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
                self.assertEqual(proc.returncode, 0, f"{cmd}\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}")

            info = source_connector.inspect_csv(str(target))
            self.assertEqual(info["row_count"], 1)
            self.assertEqual(info["max_ids"].get("US"), 1)
            self.assertIn("northsidepremierroofingco", info["existing_names"])

    @unittest.skipUnless(HAS_OPENPYXL, "openpyxl not installed")
    def test_xlsx_init_append_inspect_verify_roundtrip(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            target = tmp_path / "Lead_Pipeline_Master.xlsx"
            leads_json = tmp_path / "leads.json"
            rejects_json = tmp_path / "rejects.json"
            export_dir = tmp_path / "exports"

            leads_json.write_text(json.dumps(self._sample_leads()), encoding="utf-8")
            rejects_json.write_text(
                json.dumps(
                    [
                        {
                            "company": "WhatsApp Already Builders",
                            "industry": "General Contractors",
                            "country": "United States",
                            "state": "Texas",
                            "city": "Austin",
                            "rating": 4.5,
                            "website": "https://example.org/rejected",
                            "website_status": "WEBSITE EXISTS — TECHNICAL ISSUE OBSERVED",
                            "observed_issues": "WhatsApp intake already active",
                            "score": 45,
                            "reason": "Rejected: wa=True already deployed",
                        }
                    ]
                ),
                encoding="utf-8",
            )

            for cmd in (
                [sys.executable, str(SCRIPTS_DIR / "sync_pipeline.py"), "init", "--out", str(target)],
                [
                    sys.executable,
                    str(SCRIPTS_DIR / "sync_pipeline.py"),
                    "append",
                    "--target",
                    str(target),
                    "--leads",
                    str(leads_json),
                    "--rejects",
                    str(rejects_json),
                    "--rep",
                    "Alex",
                    "--model",
                    "TestModel",
                    "--date",
                    "2026-12-03",
                    "--prefix",
                    "Batch1",
                    "--export-dir",
                    str(export_dir),
                ],
                [sys.executable, str(SCRIPTS_DIR / "sync_pipeline.py"), "verify", "--target", str(target), "--min-rows", "1"],
            ):
                proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
                self.assertEqual(proc.returncode, 0, f"{cmd}\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}")

            info = source_connector.inspect_xlsx(str(target))
            self.assertEqual(info["row_count"], 1)
            self.assertEqual(info["max_ids"].get("US"), 1)
            self.assertTrue((export_dir / "03 Dec Alex_1.xlsx").is_file())
            self.assertTrue((export_dir / "03 Dec Alex_1.csv").is_file())


if __name__ == "__main__":
    unittest.main()
