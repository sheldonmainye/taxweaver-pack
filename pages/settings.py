import pandas as pd
import streamlit as st
from src.ui_shared import render_persistent_header

client, period, df = render_persistent_header("Data & settings")

t_rules, t_sources, t_log = st.tabs(["Matching tolerances", "Connected sources", "Audit log"])

with t_rules:
    with st.form("tolerance_form"):
        st.subheader("Three-way reconciliation tolerances")
        amt = st.number_input(
            "Amount variance tolerance (KES)",
            min_value=0.0,
            max_value=500.0,
            value=float(st.session_state.tolerances["amount_kes"]),
            step=0.5,
        )
        days = st.number_input(
            "Date window tolerance (days)",
            min_value=0,
            max_value=30,
            value=int(st.session_state.tolerances["days"]),
            step=1,
        )
        auto_exact = st.checkbox(
            "Automatically mark 3-of-3 matches within tolerance as Matched",
            value=bool(st.session_state.tolerances["auto_match_exact"]),
        )
        if st.form_submit_button("Save tolerance rules", type="primary"):
            st.session_state.tolerances = {
                "amount_kes": amt,
                "days": days,
                "auto_match_exact": auto_exact,
            }
            st.toast("Tolerance rules saved.")

with t_sources:
    st.subheader(f"Active sources for {client['name']}")
    src_df = pd.DataFrame(
        [
            {"Source": "Ledger", "System": client["erp"], "Last Synced": "07 Dec 2026 19:45 EAT", "Status": "Connected"},
            {"Source": "E-invoices", "System": "KRA eTIMS OSCU / VSCU", "Last Synced": "07 Dec 2026 19:45 EAT", "Status": "Connected"},
            {"Source": "Tax authority", "System": "KRA iTax VAT3 Pre-Fill (Sec A & F)", "Last Synced": "07 Dec 2026 19:45 EAT", "Status": "Connected"},
        ]
    )
    st.dataframe(src_df, use_container_width=True, hide_index=True)

with t_log:
    st.subheader("Immutable audit trail")
    if not st.session_state.audit_log:
        st.caption("No actions recorded yet in this session.")
    else:
        st.dataframe(pd.DataFrame(st.session_state.audit_log), use_container_width=True, hide_index=True)
