import datetime as dt
import pandas as pd
import streamlit as st

from src.agents.investigator import run_agent_investigation
from src.exports.workpapers import generate_excel_workpaper
from src.ui_shared import (
    COMMON_REASONS,
    SOURCE_META,
    STATUS_META,
    get_blocker_summary,
    get_kpis,
    mask_pin,
    record_audit_event,
    render_persistent_header,
    save_ledger,
    slugify,
)

client_id = st.session_state.ctx["client_id"]
period_id = st.session_state.ctx["period_id"]


def _header_cta():
    from src.ui_shared import get_ledger
    curr_df = get_ledger(client_id, period_id)
    blockers, blocker_kes = get_blocker_summary(curr_df)
    is_locked = st.session_state.signoffs.get(f"{client_id}_{period_id}", {}).get("locked", False)

    if st.button(
        "Generate workpapers",
        icon=":material/description:",
        type="primary",
        disabled=(blockers > 0 or is_locked),
        help=(
            f"Blocked by {blockers} unresolved exceptions totalling KES {blocker_kes:,.2f}."
            if blockers > 0
            else ("Period is locked after manager sign-off." if is_locked else "Create versioned audit workpaper pack")
        ),
        use_container_width=True,
    ):
        from src.ui_shared import get_client, get_period
        c = get_client(client_id)
        p = get_period(period_id)
        xlsx_data = generate_excel_workpaper(curr_df, c["name"], p["label"])
        wp_list = st.session_state.workpapers.setdefault(f"{client_id}_{period_id}", [])
        version_num = len(wp_list) + 1
        wp_list.insert(
            0,
            {
                "version": f"v{version_num}.0",
                "generated_by": "A. Mwangi (Associate)",
                "timestamp": dt.datetime.now().strftime("%d %b %Y %H:%M EAT"),
                "status": "Draft",
                "note": f"Generated after clearing all exceptions ({len(curr_df)} lines reconciled).",
                "xlsx": xlsx_data,
                "csv": curr_df.to_csv(index=False).encode("utf-8"),
                "filename": f"TaxWeaver_VAT3_{slugify(c['name'])}_{slugify(p['label'])}_v{version_num}.xlsx",
            },
        )
        record_audit_event(
            client_id, period_id, "WORKPAPER", "Generate workpaper", "—", f"v{version_num}.0", "All exceptions cleared"
        )
        st.toast(f"Workpaper v{version_num}.0 generated.")
        st.switch_page("pages/workpapers.py")


client, period, df = render_persistent_header("Reconcile", primary_slot=_header_cta)
is_locked = st.session_state.signoffs.get(f"{client_id}_{period_id}", {}).get("locked", False)

if is_locked:
    st.info(":material/lock: This period has been signed off and locked. Reopen in **Review & sign-off** to make changes.")

kpis = get_kpis(df)
settled_count = int((df["norm_status"].isin(["Matched (3 of 3)", "Overridden", "Excluded"])).sum())
match_rate = (settled_count / max(len(df), 1)) * 100

with st.container(border=True):
    b1, b2, b3, b4 = st.columns(4)
    b1.metric(
        f"{SOURCE_META['Ledger']['icon']} Ledger (Net VAT)",
        f"KES {kpis['net_vat_payable_erp']:,.2f}",
        delta=f"Out {kpis['output_vat_erp']:,.0f} / In {kpis['input_vat_erp']:,.0f}",
        delta_color="off",
    )
    b2.metric(
        f"{SOURCE_META['E-invoices']['icon']} E-invoices (eTIMS)",
        f"KES {kpis['net_vat_payable_portal']:,.2f}",
        delta=f"Delta vs Ledger: KES {kpis['unreconciled_vat_delta']:,.2f}",
        delta_color="inverse" if kpis["unreconciled_vat_delta"] > st.session_state.tolerances["amount_kes"] else "off",
    )
    b3.metric(
        f"{SOURCE_META['Tax authority']['icon']} Tax authority (VAT3)",
        f"KES {kpis['net_vat_payable_portal']:,.2f}",
        delta="iTax Sec A & F pre-fill",
        delta_color="off",
    )
    b4.metric(
        "Settled match rate",
        f"{match_rate:.0f}% ({settled_count}/{len(df)})",
        delta=f"Tolerance: KES {st.session_state.tolerances['amount_kes']:.2f} / {st.session_state.tolerances['days']}d",
        delta_color="normal" if settled_count == len(df) else "off",
    )

f1, f2, f3, f4 = st.columns([2.2, 1.4, 1.4, 0.8], vertical_alignment="bottom")
search_q = f1.text_input("Search invoice, counterparty, or PIN", placeholder="e.g. INV-2026 or P051...", key="rec_search")
sec_choice = f2.selectbox("VAT3 schedule", ["All sections", "Output VAT (Sec A)", "Input VAT (Sec F)"], key="rec_sec")
slice_choice = f3.selectbox("Saved slice", ["All items", "Variance over KES 10,000", "Missing e-invoice"], key="rec_slice")
if f4.button("Clear filters", use_container_width=True):
    st.session_state["rec_search"] = ""
    st.session_state["rec_sec"] = "All sections"
    st.session_state["rec_slice"] = "All items"
    st.rerun()

view_df = df.copy()
if search_q:
    q = search_q.lower()
    view_df = view_df[
        view_df["doc_id"].str.lower().str.contains(q, na=False)
        | view_df["counterparty"].str.lower().str.contains(q, na=False)
        | view_df["kra_pin"].str.lower().str.contains(q, na=False)
    ]
if sec_choice != "All sections":
    view_df = view_df[view_df["vat_section"] == sec_choice]
if slice_choice == "Variance over KES 10,000":
    view_df = view_df[view_df["vat_variance"].abs() > 10000]
elif slice_choice == "Missing e-invoice":
    view_df = view_df[view_df["cause"] == "Missing e-invoice"]

exc_df = view_df[view_df["norm_status"].isin(["Partial (2 of 3)", "Unmatched"])]
mat_df = view_df[view_df["norm_status"].isin(["Matched (3 of 3)", "Overridden", "Excluded"])]

tab_exc, tab_mat, tab_all, tab_rules = st.tabs(
    [
        f"Exceptions ({len(exc_df)})",
        f"Matched ({len(mat_df)})",
        f"All ({len(view_df)})",
        "Rules",
    ]
)


@st.fragment
def render_split_workspace(subset_df: pd.DataFrame, tab_key: str) -> None:
    if subset_df.empty:
        st.success(":material/check_circle: Zero exceptions in this view. Generate workpapers when all sections are clear.")
        return

    left_col, right_col = st.columns([3, 2], gap="large")
    with left_col:
        st.caption(
            f"Showing {len(subset_df)} of {len(df)} transactions • "
            f"Subtotal VAT variance: **KES {subset_df['vat_variance'].sum():,.2f}**"
        )
        display_df = subset_df.copy()
        display_df["Status"] = display_df["norm_status"].apply(
            lambda s: f"{STATUS_META[s]['icon']} {s}" if s in STATUS_META else s
        )
        cols = ["doc_id", "counterparty", "date", "erp_vat", "portal_vat", "vat_variance", "Status"]
        sel = st.dataframe(
            display_df[cols],
            use_container_width=True,
            hide_index=True,
            height=450,
            on_select="rerun",
            selection_mode="single-row",
            key=f"grid_{tab_key}",
            column_config={
                "doc_id": st.column_config.TextColumn("Invoice #", width="medium"),
                "counterparty": st.column_config.TextColumn("Counterparty", width="medium"),
                "date": st.column_config.TextColumn("Date", width="small"),
                "erp_vat": st.column_config.NumberColumn("Ledger VAT (KES)", format="%,.2f"),
                "portal_vat": st.column_config.NumberColumn("Tax Auth VAT (KES)", format="%,.2f"),
                "vat_variance": st.column_config.NumberColumn("Variance (KES)", format="%,.2f"),
                "Status": st.column_config.TextColumn("Match Status", width="medium"),
            },
        )

    rows_picked = sel.selection.rows if sel and hasattr(sel, "selection") else []
    row = subset_df.iloc[rows_picked[0]] if rows_picked else subset_df.iloc[0]
    doc_id = row["doc_id"]

    with right_col:
        with st.container(border=True):
            st.subheader(f"Item detail: {doc_id}")
            st.caption(
                f"**{row['counterparty']}** • PIN: `{mask_pin(row['kra_pin'])}` • {row['vat_section']}"
            )
            st.warning(f"**Why flagged:** {row['diff_summary']}")

            s1, s2, s3 = st.columns(3)
            with s1:
                st.markdown(f"**{SOURCE_META['Ledger']['icon']} Ledger**")
                st.caption(f"Net: {row['erp_net']:,.2f}\n\nVAT: **{row['erp_vat']:,.2f}**\n\nRate: {row['tax_rate_label']}")
            with s2:
                st.markdown(f"**{SOURCE_META['E-invoices']['icon']} E-invoices**")
                cuin = row["etims_cuin"] if row["etims_cuin"] else "Missing"
                st.caption(f"CUIN: `{cuin}`\n\nVAT: **{row['portal_vat']:,.2f}**\n\nRail: {row['payment_rail']}")
            with s3:
                st.markdown(f"**{SOURCE_META['Tax authority']['icon']} Tax authority**")
                sec_short = row["vat_section"].split("(")[-1].rstrip(")")
                st.caption(f"Pre-fill: **{row['portal_vat']:,.2f}**\n\nPaid: {row['bank_mpesa_gross']:,.2f}\n\nSec: {sec_short}")

            memo_key = f"note_{client_id}_{period_id}_{doc_id}"
            if st.button(
                "Explain variance & suggest match",
                icon=":material/troubleshoot:",
                key=f"ai_btn_{tab_key}_{doc_id}",
                use_container_width=True,
            ):
                with st.spinner("Checking source rules and eTIMS provenance..."):
                    st.session_state[memo_key] = run_agent_investigation(
                        selected_row=row,
                        full_df=df,
                        model_provider="OpenAI-Compatible (OpenAI / Groq / Together)",
                        api_key="",
                        model_id="gpt-4o-mini",
                        mcp_provider="None (Direct Pandas / REST)",
                    )

            if memo_key in st.session_state:
                with st.expander("Suggested match & audit trace", expanded=True):
                    st.markdown(st.session_state[memo_key])

            st.divider()
            reason_choice = st.selectbox(
                "Resolution reason (required for audit trail)",
                options=COMMON_REASONS,
                key=f"rsn_{tab_key}_{doc_id}",
                disabled=is_locked,
            )
            custom_note = st.text_input(
                "Workpaper note (optional)",
                value=row.get("reason_note", ""),
                placeholder="Add invoice reference, credit note #, or supplier follow-up note...",
                key=f"txt_{tab_key}_{doc_id}",
                disabled=is_locked,
            )

            b_accept, b_excl = st.columns(2)
            with b_accept:
                if st.button(
                    "Accept match",
                    icon=":material/check:",
                    type="primary",
                    key=f"acc_{tab_key}_{doc_id}",
                    disabled=is_locked,
                    use_container_width=True,
                ):
                    idx = df.index[df["doc_id"] == doc_id][0]
                    before_st = df.at[idx, "norm_status"]
                    df.at[idx, "norm_status"] = "Overridden"
                    df.at[idx, "associate_action"] = "Approve & Include in iTax VAT3"
                    df.at[idx, "reason_note"] = f"{reason_choice}. {custom_note}".strip()
                    df.at[idx, "resolved_by"] = "A. Mwangi"
                    df.at[idx, "resolved_at"] = dt.datetime.now().strftime("%d %b %Y %H:%M")
                    save_ledger(client_id, period_id, df)
                    record_audit_event(
                        client_id, period_id, doc_id, "Accept match", before_st, "Overridden", df.at[idx, "reason_note"]
                    )
                    rem, _ = get_blocker_summary(df)
                    st.toast(f"Accepted {doc_id} ({rem} remaining)")
                    st.rerun()

            with b_excl:
                if st.button(
                    "Exclude from VAT return",
                    icon=":material/block:",
                    key=f"exc_{tab_key}_{doc_id}",
                    disabled=is_locked,
                    use_container_width=True,
                ):
                    idx = df.index[df["doc_id"] == doc_id][0]
                    before_st = df.at[idx, "norm_status"]
                    df.at[idx, "norm_status"] = "Excluded"
                    df.at[idx, "associate_action"] = "Defer Input VAT (6-Month Claim Window)"
                    df.at[idx, "reason_note"] = f"{reason_choice}. {custom_note}".strip()
                    df.at[idx, "resolved_by"] = "A. Mwangi"
                    df.at[idx, "resolved_at"] = dt.datetime.now().strftime("%d %b %Y %H:%M")
                    save_ledger(client_id, period_id, df)
                    record_audit_event(
                        client_id, period_id, doc_id, "Exclude from VAT return", before_st, "Excluded", df.at[idx, "reason_note"]
                    )
                    rem, _ = get_blocker_summary(df)
                    st.toast(f"Excluded {doc_id} ({rem} remaining)")
                    st.rerun()


with tab_exc:
    render_split_workspace(exc_df, "exc")

with tab_mat:
    render_split_workspace(mat_df, "mat")

with tab_all:
    render_split_workspace(view_df, "all")

with tab_rules:
    tol = st.session_state.tolerances
    st.markdown(
        f"- **Auto-match tolerance:** Amount within **KES {tol['amount_kes']:,.2f}** and posting date within **{tol['days']} days**.\n"
        "- **Three-way check:** Requires agreement across **Ledger**, **E-invoices (eTIMS CUIN)**, and **Tax authority (iTax Sec A/F)**.\n"
        "- **Human-in-the-loop rule:** Any variance exceeding tolerance or missing an eTIMS CUIN requires explicit associate reason before workpaper generation."
    )
