import streamlit as st
from src.ui_shared import init_state, render_context_selector

st.set_page_config(
    page_title="TaxWeaver | Three-Way VAT3 Reconciliation",
    page_icon=":material/account_balance:",
    layout="wide",
    initial_sidebar_state="expanded",
)

init_state()

pages = {
    "Workflow": [
        st.Page("pages/home.py", title="Close tracker", icon=":material/dashboard:", default=True),
        st.Page("pages/reconcile.py", title="Reconcile", icon=":material/rule:"),
        st.Page("pages/exceptions.py", title="Exceptions", icon=":material/flag:"),
        st.Page("pages/workpapers.py", title="Workpapers", icon=":material/description:"),
        st.Page("pages/review.py", title="Review & sign-off", icon=":material/verified:"),
    ],
    "Admin": [
        st.Page("pages/settings.py", title="Data & settings", icon=":material/settings:"),
    ],
}

nav = st.navigation(pages, position="hidden")

with st.sidebar:
    # 1. Brand block first
    st.markdown("### :material/join_inner: TaxWeaver")
    st.caption("CrispNode Systems • VAT3 Close")

    # 2. Custom navigation
    for section, items in pages.items():
        st.markdown(f"**{section}**")
        for page in items:
            st.page_link(page)

    st.divider()

    # 3. Client entity and tax period selectors
    render_context_selector()

nav.run()