import pandas as pd


def reconcile_three_way_ledger(raw_df: pd.DataFrame, tolerance_kes: float = 1.0) -> pd.DataFrame:
    df = raw_df.copy()
    df["vat_variance"] = (df["erp_vat"] - df["portal_vat"]).round(2)
    df["rail_variance"] = (df["erp_gross"] - df["bank_mpesa_gross"]).round(2)

    def classify(row) -> str:
        if pd.isna(row["portal_vat"]) or float(row["portal_vat"]) == 0.0 and float(row["erp_vat"]) > 0:
            return "Missing e-Invoice"
        if abs(float(row["vat_variance"])) > tolerance_kes or abs(float(row["rail_variance"])) > tolerance_kes:
            return "Variance"
        return "Matched"

    df["status"] = df.apply(classify, axis=1)
    if "associate_action" not in df.columns:
        df["associate_action"] = "Pending Review"
    if "reviewer_signoff" not in df.columns:
        df["reviewer_signoff"] = "Awaiting Associate"
    return df


def compute_kpi_summary(df: pd.DataFrame) -> dict:
    sec_a = df[df["vat_section"] == "Output VAT (Sec A)"]
    sec_f = df[df["vat_section"] == "Input VAT (Sec F)"]

    out_erp = float(sec_a["erp_vat"].sum())
    out_portal = float(sec_a["portal_vat"].sum())
    in_erp = float(sec_f["erp_vat"].sum())
    in_portal = float(sec_f["portal_vat"].sum())

    net_erp = out_erp - in_erp
    net_portal = out_portal - in_portal

    if "norm_status" in df.columns:
        flagged = int(df["norm_status"].isin(["Partial (2 of 3)", "Unmatched"]).sum())
    else:
        flagged = int((df["status"] != "Matched").sum())

    return {
        "output_vat_erp": out_erp,
        "output_vat_portal": out_portal,
        "input_vat_erp": in_erp,
        "input_vat_portal": in_portal,
        "net_vat_payable_erp": net_erp,
        "net_vat_payable_portal": net_portal,
        "unreconciled_vat_delta": abs(net_erp - net_portal),
        "flagged_count": flagged,
        "total_rows": int(len(df)),
    }
