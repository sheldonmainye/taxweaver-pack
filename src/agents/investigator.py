import os
import pandas as pd
from src.connectors.kra_adapters import check_kra_pin_gavaconnect, fetch_etims_oscu_status


def run_agent_investigation(
    selected_row: pd.Series,
    full_df: pd.DataFrame,
    model_provider: str = "",
    api_key: str = "",
    model_id: str = "gpt-4o-mini",
    mcp_provider: str = "",
) -> str:
    doc_id = str(selected_row["doc_id"])
    counterparty = str(selected_row["counterparty"])
    vat_var = float(selected_row["vat_variance"])
    rail_var = float(selected_row["rail_variance"])
    cuin = str(selected_row.get("etims_cuin", "")).strip()

    pin_info = check_kra_pin_gavaconnect(str(selected_row["kra_pin"]))
    etims_info = fetch_etims_oscu_status(cuin)

    effective_key = (api_key or os.getenv("OPENAI_API_KEY") or os.getenv("HF_TOKEN") or "").strip()
    if effective_key:
        try:
            from smolagents import CodeAgent, InferenceClientModel, OpenAIServerModel, tool

            @tool
            def verify_counterparty_pin(pin: str) -> str:
                """Verify KRA PIN format and VAT registration status."""
                return str(check_kra_pin_gavaconnect(pin))

            @tool
            def verify_etims_cuin(control_unit_id: str) -> str:
                """Check KRA eTIMS clearance status for a CUIN."""
                return str(fetch_etims_oscu_status(control_unit_id))

            model = (
                OpenAIServerModel(model_id=model_id, api_key=effective_key)
                if "OpenAI" in model_provider
                else InferenceClientModel(model_id=model_id, token=effective_key)
            )
            agent = CodeAgent(tools=[verify_counterparty_pin, verify_etims_cuin], model=model, max_steps=3)
            prompt = (
                f"Draft a concise 3-bullet Kenyan VAT3 audit workpaper note for {doc_id} ({counterparty}). "
                f"Ledger VAT: KES {selected_row['erp_vat']:,.2f}, Tax Authority VAT: KES {selected_row['portal_vat']:,.2f}, "
                f"VAT Variance: KES {vat_var:,.2f}, Payment Rail Variance: KES {rail_var:,.2f}, CUIN: '{cuin}'."
            )
            return str(agent.run(prompt))
        except Exception:
            pass

    if not cuin and vat_var < 0:
        finding = (
            f"Credit note `{doc_id}` (KES {abs(vat_var):,.2f} VAT) is posted in **Ledger** under Output VAT (Sec A) "
            "but has not been transmitted via eTIMS to **Tax authority** pre-fill."
        )
        recommendation = "Transmit eTIMS credit note linked to original buyer invoice before filing VAT3, or hold adjustment."
    elif not cuin and vat_var > 0:
        finding = (
            f"Purchase `{doc_id}` from **{counterparty}** lacks a valid eTIMS CUIN in **Tax authority** Section F pre-fill "
            f"(KES {vat_var:,.2f} unsubstantiated input VAT)."
        )
        recommendation = (
            "Defer input VAT claim to next period (within the 6-month statutory claim window) until supplier transmits "
            "an eTIMS invoice with client PIN, avoiding 16% VAT disallowance and 30% CIT exposure."
        )
    elif abs(vat_var) > 1.0:
        finding = (
            f"**Ledger** records KES {selected_row['erp_vat']:,.2f} VAT while **E-invoices / Tax authority** shows "
            f"KES {selected_row['portal_vat']:,.2f} (variance of **KES {vat_var:,.2f}**)."
        )
        recommendation = "Verify mixed 16% / 0% / exempt SKU split on supplier eTIMS invoice and request partial credit note if overbilled."
    elif abs(rail_var) > 1.0:
        finding = (
            f"VAT agrees across **Ledger** and **Tax authority** (KES {selected_row['erp_vat']:,.2f}), but payment rail "
            f"({selected_row['payment_rail']}) differs from gross invoice by **KES {rail_var:,.2f}**."
        )
        recommendation = "Accept VAT3 match and document partial payment / retention balance on the supplier ledger."
    else:
        finding = "All three sources (**Ledger**, **E-invoices**, and **Tax authority**) agree within tolerance."
        recommendation = "No adjustment required; include in monthly VAT3 schedule."

    return (
        f"- **Provenance Check:** {pin_info['status']} | {etims_info['status']}\n"
        f"- **Root Cause:** {finding}\n"
        f"- **Suggested Treatment:** {recommendation}"
    )
