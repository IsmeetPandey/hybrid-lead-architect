---
name: hybrid-lead-architect
description: Use when sourcing, verifying, and syncing high-ticket B2B or local service business leads into a connected Google Sheet, Google Drive Excel workbook, or local CSV/XLSX pipeline.
---

# Hybrid Lead Architect: Source-Connected Autonomous Lead Engine

Hybrid Lead Architect turns Antigravity into a turnkey lead prospecting and verification pipeline. Connect any Google Sheet, Google Drive Excel file, or local `.xlsx`/`.csv` tracker — or simply say **`create`** to initialize a brand-new multi-tab pipeline and start harvesting verified, non-duplicate, technically audited leads.

---

## 1. Source Connection Protocol (Start Here)

Inspect what source the user provided and execute the matching branch immediately before any research:

### Branch A: User Provided a Google Drive / Google Sheets Link
1. Classify the link with the bundled parser:
   ```bash
   python scripts/source_connector.py parse-url "<USER_LINK>"
   ```
2. Check connected plugin credentials via `list_plugin_accounts`.
   - If `gdrive` or `gsheets` is `not connected`, trigger a read command without guessing account overrides so the user receives the native Antigravity sign-in prompt, and wait for reconnection.
   - If multiple accounts exist, confirm which account label/email owns the target file and pass `AGY_ACCOUNT=<account>`.
3. **For Google Drive Excel (`.xlsx`)**:
   - Download locally: `gdrive readonly download <FILE_ID> --out "<workspace>/Lead_Pipeline_Master.xlsx"`
   - Introspect tabs, headers, Lead ID counters, and cumulative duplicate blacklist:
     ```bash
     python scripts/source_connector.py inspect "<workspace>/Lead_Pipeline_Master.xlsx" --summary-only
     ```
4. **For Native Google Sheets**:
   - Read sheet metadata and existing rows via `gsheets` CLI. Export or normalize existing company names, phones, and domains before sourcing new rows.

### Branch B: User Just Says `"create"` or Provides No Existing File
1. Scaffold a clean, 5-tab master workbook (or pure-stdlib `.csv`) immediately:
   ```bash
   python scripts/sync_pipeline.py init --out Lead_Pipeline_Master.xlsx
   ```
   *(If `openpyxl` is unavailable in the user's Python environment, initialize `Lead_Pipeline_Master.csv` or install `openpyxl` first.)*

---

## 2. Single-Pass Intake Check (Skip If Already Specified)

If the user has NOT stated them already, ask ONE concise set of defaults before harvesting:
- **Target Country / Cities** (e.g., United States, United Kingdom, Australia, India, or specific metro areas)
- **Target Niche / Trades** (e.g., Roofing, Plumbing, Electrical, Painting, HVAC, Specialty Clinics, Hospitality)
- **Batch Quantity** (default `10` for a quick test batch, or `20`/`50`/`100`)
- **Attribution Name** (`Added By` / Sales Rep name, e.g. Git user name or user's first name)
- **Technical Angle** (default: No-Website OR Live Technical Gaps such as slow load `>= 2.2s`, HTTP errors `403/500/502`, missing viewport `vp=False`, missing inline form `form=False`, missing WhatsApp `wa=False`)

---

## 3. Hard Verification & Disqualification Gates

NEVER fabricate, guess, or pad missing lead attributes. Every qualified lead MUST pass all gates before appending:

1. **Deduplication Gate**: Reject any business whose normalized name, trailing 9 phone digits, or root domain already appears in the connected source OR earlier in the current batch.
2. **Minimum Reputation Gate**: Rating MUST be **`>= 4.1`** with an explicit verified review count and clickable review source URL (`search_web` or public directory).
3. **Dual-Channel Contact Gate**: Must include BOTH a verified phone number AND a verified public email (`info@`, `office@`, `sales@`, owner inbox — NEVER template leftovers like `filler@godaddy.com` or `press@google.com`).
4. **Named Decision-Maker Gate**: Verify Owner, Founder, Partner, Managing Director, or Practice Lead via company filings, About/Team pages, or `search_web`.
5. **Live Website Technical Audit Gate**: Run real HTTP/HTML verification via `audit_sites.py` (never assume site speed, CMS, forms, or WhatsApp status):
   ```bash
   python scripts/audit_sites.py audit --input candidates.json --out audited.json
   ```
   - Businesses with `has_whatsapp=True` (when targeting missing-WhatsApp upgrades), national franchise chains, unresolved fraud/compliance flags, or `Not verified` / placeholder strings MUST be routed to `Rejected & Duplicate Leads` instead of `Qualified Leads`.

---

## 4. Q-Score Qualification Rubric (0–100)

Score each lead deterministically using real audit findings (`>= 85` = Priority 1, `70–84` = Priority 2):

| Signal | Max Pts | Criteria |
| :--- | :---: | :--- |
| **Critical Site Failure / No Domain** | 30 | Unreachable site (`HTTP 500/502`, timeout, connection closed), `vp=False`, or Social/Directory-only (`NO INDEPENDENT WEBSITE FOUND`). |
| **Lead Leakage & Speed Deficit** | 25 | Missing inline `<form>` (`form=False`), slow load (`>= 2.2s`), or missing WhatsApp instant dispatch (`wa=False`). |
| **Verified Review Velocity** | 20 | `>= 4.7★` with high review count (`50–1,000+`). |
| **Brand Credibility Gap** | 15 | Publicly using free webmail (`@gmail.com`, `@yahoo`, `@hotmail`, `@icloud`) despite strong offline reputation. |
| **Decision-Maker Clarity** | 10 | Named Founder/Director/Owner + verified business address verified live. |

---

## 5. Sync, Export & Empirical Verification Gate

Append ONLY verified JSON records through `sync_pipeline.py` so formulas, phone text formatting (`@`), Priority fills, and auxiliary tabs (`Verification Log`, `Outreach Planning`, `Rejected & Duplicate Leads`) remain intact:

```bash
python scripts/sync_pipeline.py append \
  --target Lead_Pipeline_Master.xlsx \
  --leads verified_leads.json \
  --rejects rejected_leads.json \
  --rep "<RepName>" \
  --export-dir "." \
  --require-no-whatsapp

python scripts/sync_pipeline.py verify --target Lead_Pipeline_Master.xlsx --min-rows 10
```

### Mandatory Round-Trip Check (When Connected to Google Drive)
1. Upload the updated workbook: `gdrive mutate update <FILE_ID> "<workspace>/Lead_Pipeline_Master.xlsx"`
2. Re-download to a temporary file (`verify_live.xlsx`) and re-run `sync_pipeline.py verify --target verify_live.xlsx`.
3. Clean up temporary JSON/staging scripts after exit code `0`, leaving only the synced master workbook and standalone `.xlsx` / `.csv` deliverables.

---

## 6. Anti-Rationalization Rules & Red Flags

| Rationalization | Reality & Required Action |
| :--- | :--- |
| *"I can fill unverified emails or owners as `N/A` or `Not verified`."* | Disqualified immediately. Only append fully verified contacts; discard or re-research incomplete rows. |
| *"The URL looks WordPress-based; I don't need to curl/audit it."* | Always run `audit_sites.py` on live URLs; sites often have `wa=True` or `HTTP 403/500`. |
| *"I'll append directly from memory without inspecting the Google Sheet."* | Always download/inspect live first so team additions and `Lead ID` counters never collide. |
| *"Google Drive upload succeeded, no need to verify again."* | Re-download and run `verify` on the cloud copy before reporting completion. |
| *"Let me include outreach email scripts in the chat reply."* | Keep chat output strictly focused on verified metrics, links, and deliverables. |
