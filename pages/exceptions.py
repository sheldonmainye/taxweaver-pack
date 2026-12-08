import datetime as dt
import streamlit as st

from src.ui_shared import (
    COMMON_REASONS,
    record_audit_event,
    render_persistent_header,
    save_ledger,
)

client, period, df = render_persistent_header("Exceptions")
client_id, period_id = client["id"], period["id"]
is_locked = st.session_state.signoffs.get(f"{client_id}_{period_id}", {}).get("locked", False)

unresolved_df = df[df["norm_status"].isin(["Partial (2 of 3)", "Unmatched"])].copy()

if unresolved_df.empty:
    st.success(":material/check_circle: All exceptions are resolved for this period. Head to **Reconcile** to generate workpapers.")
    st.stop()


@st.dialog("Confirm bulk resolution")
def confirm_bulk_dialog(cause_name: str, count: int, total_kes: float, mode: str) -> None:
    st.write(
        f"{'Accept suggested matches for' if mode == 'accept' else 'Exclude'} **{count} items** "
        f"under **{cause_name}** totalling **KES {total_kes:,.2f}**?"
    )
    reason = st.selectbox("Audit trail reason", options=COMMON_REASONS, key="bulk_reason_sel")
    c1, c2 = st.columns(2)
    if c1.button("Confirm", type="primary", use_container_width=True):
        target_mask = (df["cause"] == cause_name) & (df["norm_status"].isin(["Partial (2 of 3)", "Unmatched"]))
        new_status = "Overridden" if mode == "accept" else "Excluded"
        new_action = "Approve & Include in iTax VAT3" if mode == "accept" else "Defer Input VAT (6-Month Claim Window)"
        for idx in df[target_mask].index:
            doc_id = df.at[idx, "doc_id"]
            before_st = df.at[idx, "norm_status"]
            df.at[idx, "norm_status"] = new_status
            df.at[idx, "associate_action"] = new_action
            df.at[idx, "reason_note"] = reason
            df.at[idx, "resolved_by"] = "A. Mwangi"
            df.at[idx, "resolved_at"] = dt.datetime.now().strftime("%d %b %Y %H:%M")
            record_audit_event(client_id, period_id, doc_id, f"Bulk {mode}", before_st, new_status, reason)
        save_ledger(client_id, period_id, df)
        st.toast(f"Resolved {count} items ({cause_name}).")
        st.rerun()
    if c2.button("Cancel", use_container_width=True):
        st.rerun()


causes = unresolved_df["cause"].unique().tolist()
for cause in causes:
    grp = unresolved_df[unresolved_df["cause"] == cause]
    grp_total = float(grp["vat_variance"].abs().sum())

    with st.container(border=True):
        h_left, h_mid, h_right = st.columns([2.6, 1.2, 1.2], vertical_alignment="center")
        with h_left:
            st.subheader(f":material/flag: {cause} ({len(grp)})")
            st.caption(f"Total VAT variance exposure: **KES {grp_total:,.2f}**")
        with h_mid:
            if st.button(
                f"Accept {len(grp)} matches",
                key=f"bulk_acc_{cause}",
                type="primary",
                disabled=is_locked,
                use_container_width=True,
            ):
                confirm_bulk_dialog(cause, len(grp), grp_total, "accept")
        with h_right:
            if st.button(
                f"Exclude {len(grp)} items",
                key=f"bulk_exc_{cause}",
                disabled=is_locked,
                use_container_width=True,
            ):
                confirm_bulk_dialog(cause, len(grp), grp_total, "exclude")

        st.dataframe(
            grp[["doc_id", "date", "vat_section", "counterparty", "erp_vat", "portal_vat", "vat_variance", "diff_summary"]],
            use_container_width=True,
            hide_index=True,
            column_config={
                "doc_id": st.column_config.TextColumn("Invoice #"),
                "date": st.column_config.TextColumn("Date"),
                "vat_section": st.column_config.TextColumn("VAT3 Sec"),
                "counterparty": st.column_config.TextColumn("Counterparty"),
                "erp_vat": st.column_config.NumberColumn("Ledger VAT (KES)", format="%,.2f"),
                "portal_vat": st.column_config.NumberColumn("Tax Auth VAT (KES)", format="%,.2f"),
                "vat_variance": st.column_config.NumberColumn("Variance (KES)", format="%,.2f"),
                "diff_summary": st.column_config.TextColumn("Discrepancy Detail", width="large"),
            },
        )
