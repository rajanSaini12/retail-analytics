"""Excel analyst deliverable: formatted KPI workbook with a native chart."""

from __future__ import annotations

from pathlib import Path

import pandas as pd
from openpyxl import Workbook
from openpyxl.chart import BarChart, Reference
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from src.analytics import run_all

HEADER_FILL = PatternFill("solid", fgColor="1F4E79")
HEADER_FONT = Font(color="FFFFFF", bold=True)
TITLE_FONT = Font(color="1F4E79", bold=True, size=14)


def write_sheet(wb: Workbook, name: str, df: pd.DataFrame, start_row: int = 1) -> None:
    ws = wb.create_sheet(name)
    ws.append(list(df.columns))
    for cell in ws[1]:
        cell.fill = HEADER_FILL
        cell.font = HEADER_FONT
        cell.alignment = Alignment(horizontal="center")
    for row in df.itertuples(index=False, name=None):
        ws.append([None if pd.isna(v) else (v.item() if hasattr(v, "item") else v) for v in row])
    ws.freeze_panes = "A2"
    for col_idx, col in enumerate(df.columns, 1):
        max_len = max([len(str(col))] + [len(str(v)) for v in df[col].head(100)])
        ws.column_dimensions[get_column_letter(col_idx)].width = min(max(max_len + 3, 12), 32)
        if pd.api.types.is_numeric_dtype(df[col]):
            decimals = any(t in str(col) for t in ("pct", "aov", "margin", "avg_", "monetary", "revenue", "profit"))
            for cell in ws.iter_rows(min_row=2, min_col=col_idx, max_col=col_idx):
                cell[0].number_format = "#,##0.00" if decimals else "#,##0"


def build_excel(res: dict, quality: dict, out_path: Path) -> Path:
    wb = Workbook()
    ws = wb.active
    ws.title = "Executive Summary"
    ws["A1"] = "Retail Sales & Customer Analytics - FY2025"
    ws["A1"].font = TITLE_FONT
    ws.append([])
    ws.append(["Metric", "Value"])
    for cell in ws[3]:
        cell.fill = HEADER_FILL
        cell.font = HEADER_FONT
    labels = {
        "net_revenue": "Net Revenue ($)",
        "gross_revenue": "Gross Revenue ($)",
        "gross_profit": "Gross Profit ($)",
        "gross_margin_pct": "Gross Margin (%)",
        "orders": "Orders",
        "customers": "Active Customers",
        "aov": "Average Order Value ($)",
        "return_rate_pct": "Return Rate (%)",
        "discount_rate_pct": "Discount Rate (%)",
        "mom_growth_pct": "Latest MoM Growth (%)",
    }
    for key, label in labels.items():
        ws.append([label, round(res["kpis"][key], 2)])
    ws.append([])
    ws.append(["Data Quality Gate", "Status"])
    for cell in ws[ws.max_row]:
        cell.fill = HEADER_FILL
        cell.font = HEADER_FONT
    for key, passed in quality["checks"].items():
        ws.append([key, "PASS" if passed else "FAIL"])
    ws.column_dimensions["A"].width = 32
    ws.column_dimensions["B"].width = 20
    ws.freeze_panes = "A4"

    write_sheet(wb, "Monthly Trend", res["monthly"])
    write_sheet(wb, "Category", res["category"])
    write_sheet(wb, "Region", res["region"])
    write_sheet(wb, "Channel", res["channel"])
    write_sheet(wb, "Top Products", res["top_products"])
    write_sheet(wb, "RFM Segments", res["rfm_summary"])
    write_sheet(wb, "RFM Customers", res["rfm"].head(500))
    write_sheet(wb, "Cohort Retention", res["cohort"].reset_index())

    chart = BarChart()
    chart.title = "Net Revenue by Month ($)"
    chart.y_axis.title = "USD"
    chart.x_axis.title = "Month"
    monthly = res["monthly"]
    data = Reference(wb["Monthly Trend"], min_col=2, min_row=1, max_row=len(monthly) + 1)
    cats = Reference(wb["Monthly Trend"], min_col=1, min_row=2, max_row=len(monthly) + 1)
    chart.add_data(data, titles_from_data=True)
    chart.set_categories(cats)
    chart.width = 18
    chart.height = 9
    ws.add_chart(chart, "D3")

    out_path.parent.mkdir(parents=True, exist_ok=True)
    wb.save(out_path)
    print(f"Excel workbook written -> {out_path}")
    return out_path


def main() -> None:
    from src.pipeline import run_pipeline

    df, quality = run_pipeline()
    build_excel(run_all(df), quality.to_dict(), Path("outputs/retail_analysis.xlsx"))


if __name__ == "__main__":
    main()
