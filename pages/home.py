import datetime as dt
import pandas as pd
import streamlit as st
from src.ui_shared import CLIENTS, PERIODS, get_blocker_summary, get_kpis, get_ledger

st.title("Close tracker")
st.caption("Monthly VAT3 portfolio • Currency: KES • Reference date: 07 Dec 2026")

rows = []
today = dt.date(2026, 12, 7)

for client in CLIENTS:
    for period in PERIODS[:2]:
        df = get_ledger(client["id"], period["id"])
        kpis = get_kpis(df)
        blockers, _ = get_blocker_summary(df)
        total = max(len(df), 1)
        settled = len(df[df["norm_status"].isin(["Matched (3 of 3)", "Overridden", "Excluded"])])
        progress = round(settled / total, 2)
        days_left = (period["due_date"] - today).days
        signoff = st.session_state.signoffs.get(f"{client['id']}_{period['id']}", {})

        if signoff.get("locked"):
            status_label = "Signed off"
        elif blockers == 0:
            status_label = "Ready for review"
        else:
            status_label = f"{blockers} exceptions"

        rows.append(
            {
                "client_id": client["id"],
                "period_id": period["id"],
                "Client": client["name"],
                "Period": period["label"],
                "Due Date": period["due_date"],
                "Days Left": max(days_left, 0),
                "Match Progress": progress,
                "Exceptions": blockers,
                "Net VAT Payable (KES)": float(kpis["net_vat_payable_portal"]),
                "Status": status_label,
                "Owner": client["owner"],
            }
        )

portfolio_df = pd.DataFrame(rows).sort_values(by=["Days Left", "Exceptions"], ascending=[True, False]).reset_index(drop=True)

due_this_week = int((portfolio_df["Days Left"] <= 14).sum())
total_exceptions = int(portfolio_df["Exceptions"].sum())
ready_review = int((portfolio_df["Status"] == "Ready for review").sum())
total_vat = float(portfolio_df["Net VAT Payable (KES)"].sum())

c1, c2, c3, c4 = st.columns(4)
c1.metric("Returns due this cycle", f"{due_this_week} files", delta="Due 20 Dec 2026", delta_color="off")
c2.metric("Unresolved exceptions", f"{total_exceptions} items", delta="Across all active clients", delta_color="inverse" if total_exceptions > 0 else "normal")
c3.metric("Ready for manager review", f"{ready_review} files", delta="Zero blockers", delta_color="normal")
c4.metric("Total net VAT payable", f"KES {total_vat:,.2f}", delta="iTax Sec A less Sec F", delta_color="off")

st.divider()
st.subheader("Client close queue")
st.caption("Select any client row to open its three-way reconciliation workspace.")

event = st.dataframe(
    portfolio_df[["Client", "Period", "Due Date", "Days Left", "Match Progress", "Exceptions", "Net VAT Payable (KES)", "Status", "Owner"]],
    use_container_width=True,
    hide_index=True,
    on_select="rerun",
    selection_mode="single-row",
    column_config={
        "Client": st.column_config.TextColumn("Client Entity", width="large"),
        "Period": st.column_config.TextColumn("Period", width="small"),
        "Due Date": st.column_config.DateColumn("Filing Due Date", format="DD MMM YYYY"),
        "Days Left": st.column_config.NumberColumn("Days Left", format="%d d"),
        "Match Progress": st.column_config.ProgressColumn("Settled %", min_value=0.0, max_value=1.0, format="%.0f%%"),
        "Exceptions": st.column_config.NumberColumn("Blockers", format="%d"),
        "Net VAT Payable (KES)": st.column_config.NumberColumn("Net VAT Payable (KES)", format="%,.2f"),
        "Status": st.column_config.TextColumn("Close Status", width="medium"),
        "Owner": st.column_config.TextColumn("Preparer", width="medium"),
    },
)

if event and hasattr(event, "selection") and event.selection.rows:
    picked = portfolio_df.iloc[event.selection.rows[0]]
    st.session_state.ctx["client_id"] = picked["client_id"]
    st.session_state.ctx["period_id"] = picked["period_id"]
    st.query_params["client"] = picked["client_id"]
    st.query_params["period"] = picked["period_id"]
    st.switch_page("pages/reconcile.py")
