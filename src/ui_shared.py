import datetime as dt
import re
import pandas as pd
import streamlit as st

from src.reconciliation.engine import compute_kpi_summary, reconcile_three_way_ledger
from src.reconciliation.sandbox_data import load_sandbox_raw_transactions

CLIENTS = [
    {
        "id": "horizon-fmcg",
        "name": "Horizon FMCG Distributors Ltd",
        "internal_key": "Horizon FMCG Distributors Ltd (ERPNext)",
        "erp": "ERPNext",
        "owner": "A. Mwangi (Associate)",
        "currency": "KES",
    },
    {
        "id": "ngong-matonyok",
        "name": "Ngong Matonyok Wholesalers Ltd",
        "internal_key": "Ngong Matonyok Wholesalers Ltd (Sage 50)",
        "erp": "Sage 50",
        "owner": "A. Mwangi (Associate)",
        "currency": "KES",
    },
    {
        "id": "onestop-kilimani",
        "name": "OneStop Wholesalers Kilimani",
        "internal_key": "OneStop Wholesalers Kilimani (Odoo)",
        "erp": "Odoo",
        "owner": "B. Otieno (Associate)",
        "currency": "KES",
    },
]

PERIODS = [
    {"id": "2026-11", "label": "Nov 2026", "due_date": dt.date(2026, 12, 20)},
    {"id": "2026-10", "label": "Oct 2026", "due_date": dt.date(2026, 11, 20)},
    {"id": "2026-09", "label": "Sep 2026", "due_date": dt.date(2026, 10, 20)},
]

SOURCE_META = {
    "Ledger": {"label": "Ledger", "icon": ":material/menu_book:", "color": "#1F4E79"},
    "E-invoices": {"label": "E-invoices", "icon": ":material/receipt_long:", "color": "#0F766E"},
    "Tax authority": {"label": "Tax authority", "icon": ":material/account_balance:", "color": "#6D28D9"},
}

STATUS_META = {
    "Matched (3 of 3)": {"icon": ":material/check_circle:", "badge": "green"},
    "Partial (2 of 3)": {"icon": ":material/contrast:", "badge": "orange"},
    "Unmatched": {"icon": ":material/warning:", "badge": "red"},
    "Overridden": {"icon": ":material/edit:", "badge": "violet"},
    "Excluded": {"icon": ":material/remove_circle_outline:", "badge": "gray"},
}

COMMON_REASONS = [
    "Supplier e-invoice verified on eTIMS",
    "Defer input VAT to next period (within 6-month claim window)",
    "Credit note requested from supplier for returned/damaged stock",
    "Timing difference within tolerance (KES 1.00 / 3 days)",
    "Non-claimable / exempt supply excluded from VAT3",
    "Escalate to Tax Manager for client PIN follow-up",
]


def inject_minimal_css() -> None:
    st.markdown(
        """
        <style>
        [data-testid="stMetricValue"], table td, [data-testid="stDataFrame"] {
            font-variant-numeric: tabular-nums;
        }
        .block-container {
            padding-top: 1.5rem;
            padding-bottom: 2rem;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def _normalize_ledger(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()

    def map_status(row) -> str:
        raw = str(row.get("status", ""))
        action = str(row.get("associate_action", "Pending Review"))
        if "Exclude" in action or "Defer" in action:
            return "Excluded"
        if action not in ("Pending Review", "", "None"):
            return "Overridden"
        if raw == "Matched":
            return "Matched (3 of 3)"
        if raw == "Variance":
            return "Partial (2 of 3)"
        return "Unmatched"

    def map_cause(row) -> str:
        raw = str(row.get("status", ""))
        if raw == "Missing e-Invoice":
            return "Missing e-invoice"
        if abs(float(row.get("vat_variance", 0.0))) > 1.0:
            return "Rate / PIN mismatch"
        if abs(float(row.get("rail_variance", 0.0))) > 1.0:
            return "Payment / timing variance"
        return "Within tolerance"

    def map_reason_detail(row) -> str:
        st_norm = row["norm_status"]
        if st_norm == "Matched (3 of 3)":
            return "All 3 sources agree within tolerance (KES 1.00 / 3 days)"
        if row["cause"] == "Missing e-invoice":
            return "Missing in Tax authority pre-fill; no eTIMS CUIN linked"
        if row["cause"] == "Rate / PIN mismatch":
            return f"VAT amount differs by KES {abs(float(row['vat_variance'])):,.2f} between Ledger and E-invoices"
        return f"Settlement differs by KES {abs(float(row['rail_variance'])):,.2f} on payment rail"

    out["norm_status"] = out.apply(map_status, axis=1)
    out["cause"] = out.apply(map_cause, axis=1)
    out["diff_summary"] = out.apply(map_reason_detail, axis=1)
    if "reason_note" not in out.columns:
        out["reason_note"] = ""
    if "resolved_by" not in out.columns:
        out["resolved_by"] = ""
    if "resolved_at" not in out.columns:
        out["resolved_at"] = ""
    return out


def init_state() -> None:
    inject_minimal_css()
    qp_client = st.query_params.get("client", CLIENTS[0]["id"])
    qp_period = st.query_params.get("period", PERIODS[0]["id"])

    valid_client_ids = {c["id"] for c in CLIENTS}
    valid_period_ids = {p["id"] for p in PERIODS}

    if "ctx" not in st.session_state:
        st.session_state.ctx = {
            "client_id": qp_client if qp_client in valid_client_ids else CLIENTS[0]["id"],
            "period_id": qp_period if qp_period in valid_period_ids else PERIODS[0]["id"],
        }

    if "tolerances" not in st.session_state:
        st.session_state.tolerances = {
            "amount_kes": 1.00,
            "days": 3,
            "auto_match_exact": True,
        }

    if "audit_log" not in st.session_state:
        st.session_state.audit_log = []

    if "workpapers" not in st.session_state:
        st.session_state.workpapers = {}

    if "signoffs" not in st.session_state:
        st.session_state.signoffs = {}


def get_client(client_id: str) -> dict:
    return next((c for c in CLIENTS if c["id"] == client_id), CLIENTS[0])


def get_period(period_id: str) -> dict:
    return next((p for p in PERIODS if p["id"] == period_id), PERIODS[0])


def get_ledger(client_id: str, period_id: str) -> pd.DataFrame:
    key = f"ledger_{client_id}_{period_id}"
    if key not in st.session_state:
        client = get_client(client_id)
        period = get_period(period_id)
        raw_df = load_sandbox_raw_transactions(client["internal_key"], period["label"])
        reconciled = reconcile_three_way_ledger(raw_df)
        st.session_state[key] = _normalize_ledger(reconciled)
    return st.session_state[key]


def save_ledger(client_id: str, period_id: str, df: pd.DataFrame) -> None:
    st.session_state[f"ledger_{client_id}_{period_id}"] = df


def record_audit_event(
    client_id: str,
    period_id: str,
    item_id: str,
    action: str,
    before_val: str,
    after_val: str,
    reason: str,
    actor: str = "A. Mwangi (Associate)",
) -> None:
    st.session_state.audit_log.insert(
        0,
        {
            "timestamp": dt.datetime.now().strftime("%d %b %Y %H:%M"),
            "client": get_client(client_id)["name"],
            "period": get_period(period_id)["label"],
            "item": item_id,
            "actor": actor,
            "action": action,
            "before": before_val,
            "after": after_val,
            "reason": reason,
        },
    )


def render_context_selector() -> None:

        client_ids = [c["id"] for c in CLIENTS]
        period_ids = [p["id"] for p in PERIODS]

        selected_client = st.selectbox(
            "Client entity",
            options=client_ids,
            index=client_ids.index(st.session_state.ctx["client_id"]),
            format_func=lambda cid: get_client(cid)["name"],
            key="sidebar_client_select",
        )
        selected_period = st.selectbox(
            "Tax period",
            options=period_ids,
            index=period_ids.index(st.session_state.ctx["period_id"]),
            format_func=lambda pid: f"{get_period(pid)['label']} (Due {get_period(pid)['due_date'].strftime('%d %b %Y')})",
            key="sidebar_period_select",
        )

        st.session_state.ctx["client_id"] = selected_client
        st.session_state.ctx["period_id"] = selected_period
        st.query_params["client"] = selected_client
        st.query_params["period"] = selected_period

        period = get_period(selected_period)
        days_left = (period["due_date"] - dt.date(2026, 12, 7)).days
        if days_left >= 0:
            st.caption(f":material/schedule: **{days_left} days left** until {period['due_date'].strftime('%d %b %Y')} filing")
        else:
            st.caption(f":material/check_circle: Period closed ({period['due_date'].strftime('%d %b %Y')})")
        st.divider()


def render_persistent_header(page_title: str, primary_slot=None) -> tuple[dict, dict, pd.DataFrame]:
    client = get_client(st.session_state.ctx["client_id"])
    period = get_period(st.session_state.ctx["period_id"])
    df = get_ledger(client["id"], period["id"])

    signoff_key = f"{client['id']}_{period['id']}"
    is_locked = st.session_state.signoffs.get(signoff_key, {}).get("locked", False)

    left, right = st.columns([3.2, 1.3], vertical_alignment="center")
    with left:
        st.title(page_title)
        lock_text = " • :material/lock: **Signed off & locked**" if is_locked else ""
        st.caption(
            f"**{client['name']}** ({client['erp']}) • Period: **{period['label']}** • "
            f"Currency: **{client['currency']}** • Last synced 19:45 EAT, 3 sources{lock_text}"
        )
    with right:
        if primary_slot is not None:
            primary_slot()

    return client, period, df


def mask_pin(pin: str) -> str:
    clean = str(pin or "").strip()
    if len(clean) < 5:
        return clean
    return f"{clean[:3]}*****{clean[-2:]}"


def get_blocker_summary(df: pd.DataFrame) -> tuple[int, float]:
    unresolved = df[df["norm_status"].isin(["Partial (2 of 3)", "Unmatched"])]
    return int(len(unresolved)), float(unresolved["vat_variance"].abs().sum())


def get_kpis(df: pd.DataFrame) -> dict:
    return compute_kpi_summary(df)


def slugify(text: str) -> str:
    return re.sub(r"[^a-zA-Z0-9]+", "_", text).strip("_")
