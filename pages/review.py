import datetime as dt
import streamlit as st

from src.ui_shared import get_blocker_summary, get_kpis, record_audit_event, render_persistent_header

client, period, df = render_persistent_header("Review & sign-off")
client_id, period_id = client["id"], period["id"]
signoff_key = f"{client_id}_{period_id}"
signoff_info = st.session_state.signoffs.get(signoff_key, {})
is_locked = signoff_info.get("locked", False)

blockers, blocker_kes = get_blocker_summary(df)
kpis = get_kpis(df)
overrides = df[df["norm_status"].isin(["Overridden", "Excluded"])]


@st.dialog("Attest and sign off VAT3 reconciliation")
def signoff_dialog() -> None:
    st.write(
        f"You are attesting that the **{period['label']}** VAT3 reconciliation for **{client['name']}** "
        f"(Net VAT Payable: **KES {kpis['net_vat_payable_portal']:,.2f}**) has been reviewed against "
        "Ledger, E-invoices, and Tax authority records, and that all overrides are substantiated."
    )
    reviewer_name = st.text_input("Reviewer full name", value="J. Kamau, CPA")
    reviewer_role = st.selectbox("Role", ["Tax Manager", "Outsourcing Director", "Engagement Partner"])
    if st.button("Confirm sign-off & lock period", type="primary", use_container_width=True):
        ts = dt.datetime.now().strftime("%d %b %Y %H:%M EAT")
        st.session_state.signoffs[signoff_key] = {
            "locked": True,
            "status": "Signed off",
            "reviewer": reviewer_name,
            "role": reviewer_role,
            "timestamp": ts,
        }
        record_audit_event(
            client_id, period_id, "PERIOD_CLOSE", "Sign off & lock", "In review", "Signed off",
            f"Attested by {reviewer_name} ({reviewer_role})", actor=f"{reviewer_name} ({reviewer_role})"
        )
        st.toast("Period signed off and locked.")
        st.rerun()


@st.dialog("Reopen signed-off period")
def reopen_dialog() -> None:
    st.warning("Reopening unlocks editing and requires generating a new workpaper version before re-approval.")
    reopen_reason = st.text_input("Reason for reopening (required)", placeholder="e.g. Late supplier eTIMS credit note received")
    if st.button("Reopen period", type="primary", disabled=(not reopen_reason.strip()), use_container_width=True):
        st.session_state.signoffs[signoff_key] = {"locked": False, "status": "Reopened"}
        record_audit_event(
            client_id, period_id, "PERIOD_CLOSE", "Reopen period", "Signed off", "Reopened",
            reopen_reason.strip(), actor="J. Kamau (Tax Manager)"
        )
        st.toast("Period reopened.")
        st.rerun()


if is_locked:
    st.success(
        f":material/verified: **Signed off** by **{signoff_info['reviewer']}** ({signoff_info['role']}) "
        f"on **{signoff_info['timestamp']}**. Period is locked for iTax submission."
    )
    if st.button("Reopen period", icon=":material/lock_open:"):
        reopen_dialog()
else:
    if blockers > 0:
        st.warning(
            f":material/warning: Sign-off blocked: **{blockers} unresolved exceptions** totalling "
            f"**KES {blocker_kes:,.2f}** remain open in **Reconcile**."
        )
    if st.button(
        "Sign off & lock period",
        icon=":material/verified:",
        type="primary",
        disabled=(blockers > 0),
    ):
        signoff_dialog()

st.divider()
m1, m2, m3 = st.columns(3)
m1.metric("Net VAT payable (iTax)", f"KES {kpis['net_vat_payable_portal']:,.2f}")
m2.metric("Unreconciled delta", f"KES {kpis['unreconciled_vat_delta']:,.2f}")
m3.metric("Associate overrides / exclusions", f"{len(overrides)} items")

st.subheader("Items resolved by exception / override")
if overrides.empty:
    st.caption("No manual overrides or exclusions recorded in this period.")
else:
    st.dataframe(
        overrides[["doc_id", "counterparty", "norm_status", "vat_variance", "reason_note", "resolved_by", "resolved_at"]],
        use_container_width=True,
        hide_index=True,
        column_config={
            "doc_id": st.column_config.TextColumn("Invoice #"),
            "counterparty": st.column_config.TextColumn("Counterparty"),
            "norm_status": st.column_config.TextColumn("Resolution"),
            "vat_variance": st.column_config.NumberColumn("Variance (KES)", format="%,.2f"),
            "reason_note": st.column_config.TextColumn("Documented Reason", width="large"),
            "resolved_by": st.column_config.TextColumn("Preparer"),
            "resolved_at": st.column_config.TextColumn("Timestamp"),
        },
    )
