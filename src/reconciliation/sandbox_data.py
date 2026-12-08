import pandas as pd


def load_sandbox_raw_transactions(client_key: str, period_label: str) -> pd.DataFrame:
    base_rows = [
        {
            "doc_id": "INV-2026-8801",
            "date": "2026-11-04",
            "vat_section": "Output VAT (Sec A)",
            "counterparty": "Naivas Supermarket Ltd (Westlands)",
            "kra_pin": "P051123498A",
            "tax_rate_label": "16% Standard",
            "etims_cuin": "KRA-CUIN-99104421",
            "payment_rail": "EFT / RTGS Bank",
            "erp_net": 450000.00,
            "erp_vat": 72000.00,
            "erp_gross": 522000.00,
            "portal_vat": 72000.00,
            "bank_mpesa_gross": 522000.00,
        },
        {
            "doc_id": "INV-2026-8819",
            "date": "2026-11-09",
            "vat_section": "Output VAT (Sec A)",
            "counterparty": "Quickmart Kilimani Branch",
            "kra_pin": "P051448902K",
            "tax_rate_label": "16% Standard",
            "etims_cuin": "KRA-CUIN-99104988",
            "payment_rail": "M-Pesa Paybill 402910",
            "erp_net": 310000.00,
            "erp_vat": 49600.00,
            "erp_gross": 359600.00,
            "portal_vat": 49600.00,
            "bank_mpesa_gross": 359600.00,
        },
        {
            "doc_id": "CRN-2026-0114",
            "date": "2026-11-14",
            "vat_section": "Output VAT (Sec A)",
            "counterparty": "Chandarana Foodplus Karen",
            "kra_pin": "P051009312M",
            "tax_rate_label": "16% Credit Note",
            "etims_cuin": "KRA-CUIN-99105310",
            "payment_rail": "Account Credit Offset",
            "erp_net": -85000.00,
            "erp_vat": -13600.00,
            "erp_gross": -98600.00,
            "portal_vat": 0.00,
            "bank_mpesa_gross": -98600.00,
        },
        {
            "doc_id": "PUR-2026-4410",
            "date": "2026-11-06",
            "vat_section": "Input VAT (Sec F)",
            "counterparty": "Pwani Oil Products Ltd",
            "kra_pin": "P000598123R",
            "tax_rate_label": "16% Standard",
            "etims_cuin": "KRA-CUIN-77401129",
            "payment_rail": "KCB Corporate EFT",
            "erp_net": 620000.00,
            "erp_vat": 99200.00,
            "erp_gross": 719200.00,
            "portal_vat": 99200.00,
            "bank_mpesa_gross": 719200.00,
        },
        {
            "doc_id": "PUR-2026-4452",
            "date": "2026-11-12",
            "vat_section": "Input VAT (Sec F)",
            "counterparty": "Kapa Oil Refineries Ltd",
            "kra_pin": "P000602411X",
            "tax_rate_label": "16% Standard",
            "etims_cuin": "KRA-CUIN-77409832",
            "payment_rail": "Equity RTGS",
            "erp_net": 480000.00,
            "erp_vat": 76800.00,
            "erp_gross": 556800.00,
            "portal_vat": 64000.00,
            "bank_mpesa_gross": 556800.00,
        },
        {
            "doc_id": "PUR-2026-4489",
            "date": "2026-11-18",
            "vat_section": "Input VAT (Sec F)",
            "counterparty": "Rift Valley Logistics & Hauliers",
            "kra_pin": "P051883210W",
            "tax_rate_label": "16% Standard",
            "etims_cuin": "",
            "payment_rail": "M-Pesa B2B Till 883920",
            "erp_net": 145000.00,
            "erp_vat": 23200.00,
            "erp_gross": 168200.00,
            "portal_vat": 0.00,
            "bank_mpesa_gross": 168200.00,
        },
        {
            "doc_id": "PUR-2026-4503",
            "date": "2026-11-22",
            "vat_section": "Input VAT (Sec F)",
            "counterparty": "Brookside Dairy Ltd",
            "kra_pin": "P051109445P",
            "tax_rate_label": "0% Zero-Rated",
            "etims_cuin": "KRA-CUIN-77418200",
            "payment_rail": "NCBA Direct Debit",
            "erp_net": 290000.00,
            "erp_vat": 0.00,
            "erp_gross": 290000.00,
            "portal_vat": 0.00,
            "bank_mpesa_gross": 290000.00,
        },
        {
            "doc_id": "PUR-2026-4517",
            "date": "2026-11-25",
            "vat_section": "Input VAT (Sec F)",
            "counterparty": "Norda Industries Ltd",
            "kra_pin": "P051332901L",
            "tax_rate_label": "16% Standard",
            "etims_cuin": "KRA-CUIN-77421905",
            "payment_rail": "M-Pesa Paybill 522522",
            "erp_net": 175000.00,
            "erp_vat": 28000.00,
            "erp_gross": 203000.00,
            "portal_vat": 28000.00,
            "bank_mpesa_gross": 195000.00,
        },
    ]

    df = pd.DataFrame(base_rows)
    if "Matonyok" in client_key:
        df["erp_net"] = (df["erp_net"] * 1.25).round(2)
        df["erp_vat"] = (df["erp_vat"] * 1.25).round(2)
        df["erp_gross"] = (df["erp_gross"] * 1.25).round(2)
        df["portal_vat"] = (df["portal_vat"] * 1.25).round(2)
        df["bank_mpesa_gross"] = (df["bank_mpesa_gross"] * 1.25).round(2)
    elif "OneStop" in client_key:
        df["erp_net"] = (df["erp_net"] * 0.85).round(2)
        df["erp_vat"] = (df["erp_vat"] * 0.85).round(2)
        df["erp_gross"] = (df["erp_gross"] * 0.85).round(2)
        df["portal_vat"] = (df["portal_vat"] * 0.85).round(2)
        df["bank_mpesa_gross"] = (df["bank_mpesa_gross"] * 0.85).round(2)

    if "Oct" in period_label:
        df["portal_vat"] = df["erp_vat"]
        df["bank_mpesa_gross"] = df["erp_gross"]
        df.loc[df["etims_cuin"] == "", "etims_cuin"] = "KRA-CUIN-77390011"

    return df
