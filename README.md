# TaxWeaver — Automated Three-Way VAT3 & eTIMS Reconciliation
**CrispNode Systems | Mid-Sized Accounting Firm Edition**

TaxWeaver helps accounting associates at medium-sized accounting firms eliminate manual monthly VAT and e-invoicing preparation with continuous three-way cross-ledger matching (**Ledger** ↔ **E-invoices** ↔ **Tax authority**) and versioned, audit-ready workpapers.

## Quickstart
```bash
python -m venv .venv
source .venv/bin/activate  # On Windows: .venv\Scripts\activate
pip install -r requirements.txt
streamlit run app.py
```

## Architecture
- `app.py`: Multi-page `st.navigation` entrypoint with persistent client/period context (`st.session_state` + `st.query_params`).
- `pages/home.py`: **Close tracker** portfolio queue across assigned clients and filing deadlines.
- `pages/reconcile.py`: **Reconcile** three-way reconciliation bridge, tabbed views (`Exceptions`, `Matched`, `All`, `Rules`), and `@st.fragment` 60/40 split inspector.
- `pages/exceptions.py`: **Exceptions** queue grouped by root cause with bulk confirmation dialogs.
- `pages/workpapers.py`: **Workpapers** versioned audit snapshots, tick-mark legend, and `.xlsx`/`.csv` exports.
- `pages/review.py`: **Review & sign-off** Tax Manager attestation gate and period lock.
- `pages/settings.py`: **Data & settings** matching tolerances, source status, and immutable audit trail.
- `src/reconciliation/`: Three-way matching engine and Kenyan FMCG/wholesale sandbox datasets.
- `src/agents/`: Audit investigator (`smolagents` + deterministic offline fallback).
- `src/connectors/`: ERPNext/Odoo MCP & KRA GavaConnect/eTIMS OSCU adapters.
- `src/exports/`: Styled 3-tab Excel workpaper generator (`openpyxl`).
