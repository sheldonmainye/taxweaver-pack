import io
import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from src.reconciliation.engine import compute_kpi_summary


def generate_excel_workpaper(df: pd.DataFrame, client_name: str, period_label: str) -> bytes:
    wb = Workbook()

    navy_fill = PatternFill(start_color="1F4E79", end_color="1F4E79", fill_type="solid")
    sub_fill = PatternFill(start_color="F4F6F9", end_color="F4F6F9", fill_type="solid")
    header_font = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
    title_font = Font(name="Calibri", size=14, bold=True, color="1F4E79")
    bold_font = Font(name="Calibri", size=10, bold=True, color="1B2430")
    body_font = Font(name="Calibri", size=10, color="1B2430")
    thin_side = Side(border_style="thin", color="D1D5DB")
    cell_border = Border(left=thin_side, right=thin_side, top=thin_side, bottom=thin_side)

    # Tab 1: VAT3 Reconciliation Bridge
    ws1 = wb.active
    ws1.title = "1_VAT3_Bridge"
    ws1["A1"] = f"TaxWeaver VAT3 Audit Workpaper — {client_name}"
    ws1["A1"].font = title_font
    ws1["A2"] = f"Tax Period: {period_label} | Currency: KES | Tick Marks: [M3] Matched 3-of-3, [OV] Associate Override, [EX] Excluded/Deferred"
    ws1["A2"].font = Font(name="Calibri", size=9, italic=True, color="4B5563")

    kpis = compute_kpi_summary(df)
    bridge_headers = ["VAT3 Schedule Line", "Ledger (KES)", "Tax Authority Pre-Fill (KES)", "Variance (KES)"]
    ws1.append([])
    ws1.append(bridge_headers)
    for col_idx in range(1, 5):
        cell = ws1.cell(row=4, column=col_idx)
        cell.fill = navy_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="left" if col_idx == 1 else "right", vertical="center")

    bridge_rows = [
        ("Output VAT (Section A)", kpis["output_vat_erp"], kpis["output_vat_portal"], kpis["output_vat_erp"] - kpis["output_vat_portal"]),
        ("Claimable Input VAT (Section F)", kpis["input_vat_erp"], kpis["input_vat_portal"], kpis["input_vat_erp"] - kpis["input_vat_portal"]),
        ("Net VAT Payable / (Refundable)", kpis["net_vat_payable_erp"], kpis["net_vat_payable_portal"], kpis["net_vat_payable_erp"] - kpis["net_vat_payable_portal"]),
    ]
    for r_idx, r_vals in enumerate(bridge_rows, start=5):
        for c_idx, val in enumerate(r_vals, start=1):
            c = ws1.cell(row=r_idx, column=c_idx, value=val)
            c.font = bold_font if r_idx == 7 else body_font
            c.border = cell_border
            if r_idx == 7:
                c.fill = sub_fill
            if c_idx > 1:
                c.number_format = "#,##0.00"
                c.alignment = Alignment(horizontal="right")

    # Tab 2: Full Reconciled Three-Way Ledger
    ws2 = wb.create_sheet(title="2_Three_Way_Ledger")
    export_cols = [
        "doc_id",
        "date",
        "vat_section",
        "counterparty",
        "kra_pin",
        "etims_cuin",
        "erp_net",
        "erp_vat",
        "portal_vat",
        "vat_variance",
        "bank_mpesa_gross",
        "rail_variance",
        "associate_action",
        "reason_note",
    ]
    available_cols = [c for c in export_cols if c in df.columns]
    ws2.append([c.replace("_", " ").title() for c in available_cols])
    for col_idx in range(1, len(available_cols) + 1):
        cell = ws2.cell(row=1, column=col_idx)
        cell.fill = navy_fill
        cell.font = header_font

    num_cols = {"erp_net", "erp_vat", "portal_vat", "vat_variance", "bank_mpesa_gross", "rail_variance"}
    for row_idx, (_, row) in enumerate(df[available_cols].iterrows(), start=2):
        for col_idx, col_name in enumerate(available_cols, start=1):
            val = row[col_name]
            c = ws2.cell(row=row_idx, column=col_idx, value=val)
            c.font = body_font
            c.border = cell_border
            if col_name in num_cols:
                c.number_format = "#,##0.00"
                c.alignment = Alignment(horizontal="right")

    # Tab 3: Overrides & Audit Sign-Off Log
    ws3 = wb.create_sheet(title="3_Exceptions_SignOff")
    exc_mask = df["associate_action"] != "Pending Review"
    exc_df = df[exc_mask][available_cols] if exc_mask.any() else df.head(0)[available_cols]
    ws3.append([c.replace("_", " ").title() for c in available_cols])
    for col_idx in range(1, len(available_cols) + 1):
        cell = ws3.cell(row=1, column=col_idx)
        cell.fill = navy_fill
        cell.font = header_font

    for row_idx, (_, row) in enumerate(exc_df.iterrows(), start=2):
        for col_idx, col_name in enumerate(available_cols, start=1):
            c = ws3.cell(row=row_idx, column=col_idx, value=row[col_name])
            c.font = body_font
            c.border = cell_border

    for ws in (ws1, ws2, ws3):
        ws.views.sheetView[0].showGridLines = True
        for col in ws.columns:
            max_len = max(len(str(cell.value or "")) for cell in col)
            ws.column_dimensions[get_column_letter(col[0].column)].width = min(max(max_len + 4, 14), 42)

    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    return buf.getvalue()
