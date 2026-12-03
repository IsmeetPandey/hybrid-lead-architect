# Hybrid Lead Architect

[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue.svg)]()
[![Zero External Core Deps](https://img.shields.io/badge/audit%20engine-stdlib%20only-orange.svg)]()
[![Platform](https://img.shields.io/badge/platform-Antigravity%20%7C%20Claude%20Code%20%7C%20CLI-purple.svg)]()

An open-source, source-connected **Antigravity Skill** for autonomous B2B & local service lead discovery, live HTTP/HTML technical auditing, compliance/franchise gating, and Google Drive / Google Sheets / Excel CRM synchronization.

Simply install the skill, drop your Google Drive / Google Sheets / Excel link (or just say **`create`**), and Antigravity inspects the schema, audits live candidate websites, verifies decision-makers & reviews, eliminates duplicates, and syncs clean leads end-to-end.

---

## Quick Start (1-Command Install)

### Windows (PowerShell)
```powershell
git clone https://github.com/YOUR_USERNAME/hybrid-lead-architect.git
cd hybrid-lead-architect
.\install.ps1
```

### macOS / Linux
```bash
git clone https://github.com/YOUR_USERNAME/hybrid-lead-architect.git
cd hybrid-lead-architect
chmod +x install.sh && ./install.sh
```

### Workspace-Level Sharing (Alternative)
Copy this folder into any project's `.agents/skills/hybrid-lead-architect/` directory and Antigravity will auto-discover it for everyone working in that repository.

---

## How to Use in Antigravity ("Just Say `create`")

Once installed, prompt Antigravity naturally:

- **Start fresh from scratch:**
  > *"Using hybrid-lead-architect, create a new lead tracker and add 20 verified roofing & plumbing leads in Austin and Denver."*
- **Connect an existing Google Drive `.xlsx` or Google Sheet:**
  > *"Connect `https://docs.google.com/spreadsheets/d/YOUR_SHEET_ID/edit` and add 50 verified US/UK/AU trade leads dated today under Rep: Alex."*
- **Connect a local file:**
  > *"Inspect `./my_leads.xlsx`, avoid duplicates, and append 15 electrical contractors with slow websites or missing forms."*

*(Optional)* For full 5-tab `.xlsx` Excel creation/sync (`Qualified Leads`, `Verification Log`, `Outreach Planning`, `Rejected & Duplicate Leads`, `Country Dashboard`), install `openpyxl`:
```bash
pip install openpyxl
```
*(Core URL parsing, CSV syncing, and live website auditing in `scripts/audit_sites.py` and `scripts/source_connector.py` use Python standard library only.)*

---

## Architecture

```text
hybrid-lead-architect/
├── SKILL.md                   # Antigravity agent skill workflow & hard gates
├── install.ps1 / install.sh   # Auto-installs into ~/.gemini/config/skills/
├── templates/
│   ├── pipeline_schema.json   # Configurable 38-col CRM schema & validation rules
│   └── sample_leads.json      # Verified JSON lead contract template
├── scripts/
│   ├── source_connector.py    # Detects Drive/Sheet/XLSX/CSV & builds duplicate blacklist
│   ├── audit_sites.py         # Live HTTP, latency, CMS, viewport, form, WhatsApp & email auditor
│   └── sync_pipeline.py       # Initializes workbooks, enforces hard gates, syncs tabs & verifies
└── tests/
    ├── test_skill_purity.py   # Audits SKILL.md frontmatter, tool purity, and zero leaked secrets
    └── test_pipeline_e2e.py   # End-to-end mocked HTTP + CSV/XLSX pipeline verification suite
```

## Key Features
- **Source Agnostic**: Connect Google Drive `.xlsx`, Google Sheets, local `.xlsx`, or `.csv` — or bootstrap a new 5-tab master workbook with `sync_pipeline.py init`.
- **Zero-Duplicate Guard**: Automatically normalizes company names, trailing 9 phone digits, and root domains against every existing row before adding new leads.
- **Live Technical Stack Audit (`audit_sites.py`)**: Measures live HTTP status (`200`, `403`, `500`, `502`, timeouts), response latency, CMS (`WordPress`, `Wix`, `Squarespace`, `GoDaddy`, `Shopify`, `Custom`), mobile viewport (`vp`), inline HTML quote `<form>`, live WhatsApp widgets (`wa.me` / `api.whatsapp.com`), and extracts clean business emails while stripping template filler.
- **Hard Quality Gates**: Blocks missing contacts, placeholder text (`Not verified`, `TODO`), unverified ratings `< 4.1`, or misaligned Excel formulas (`=IF(Z{row}>=85,...)`).

## Running Tests

```bash
python -m unittest discover -s tests -v
```

## License

MIT License — see [LICENSE](LICENSE).
