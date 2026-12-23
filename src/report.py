"""Generate a self-contained static HTML executive report for GitHub Pages."""

from __future__ import annotations

import base64
import io
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

from src.analytics import run_all
from src.pipeline import run_pipeline

PALETTE = ["#1f4e79", "#2e86ab", "#00a8a8", "#f4a261", "#e76f51", "#8d99ae"]
plt.rcParams.update({"font.size": 9, "axes.spines.top": False, "axes.spines.right": False, "figure.facecolor": "white"})


def fig_to_uri(fig: plt.Figure) -> str:
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=130, bbox_inches="tight")
    plt.close(fig)
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode("ascii")


def chart_monthly(monthly: pd.DataFrame) -> str:
    fig, ax = plt.subplots(figsize=(9, 3.4))
    ax.bar(monthly["month"], monthly["net_revenue"] / 1000, color=PALETTE[0], label="Net Revenue ($K)")
    ax2 = ax.twinx()
    ax2.plot(monthly["month"], monthly["gross_profit"] / 1000, color=PALETTE[3], marker="o", lw=2, label="Gross Profit ($K)")
    ax.set_ylabel("USD (thousands)")
    ax2.set_ylabel("Profit (thousands)")
    ax.set_title("Monthly Revenue & Gross Profit", fontweight="bold")
    ax.tick_params(axis="x", rotation=45)
    h1, l1 = ax.get_legend_handles_labels()
    h2, l2 = ax2.get_legend_handles_labels()
    ax.legend(h1 + h2, l1 + l2, loc="upper left", frameon=False)
    return fig_to_uri(fig)


def chart_dimension(df: pd.DataFrame, title: str) -> str:
    fig, ax = plt.subplots(figsize=(6, 3.2))
    ax.barh(df.iloc[::-1][df.columns[0]].astype(str), df.iloc[::-1]["net_revenue"] / 1000, color=PALETTE[1])
    ax.set_xlabel("Net Revenue ($K)")
    ax.set_title(title, fontweight="bold")
    return fig_to_uri(fig)


def chart_rfm(summary: pd.DataFrame) -> str:
    fig, ax = plt.subplots(figsize=(6, 3.2))
    ax.bar(summary["segment"], summary["revenue"] / 1000, color=PALETTE[: len(summary)])
    ax.set_ylabel("Revenue ($K)")
    ax.set_title("Revenue by RFM Customer Segment", fontweight="bold")
    ax.tick_params(axis="x", rotation=25)
    return fig_to_uri(fig)


def chart_cohort(cohort: pd.DataFrame) -> str:
    fig, ax = plt.subplots(figsize=(9, 3.2))
    data = cohort.fillna(0).to_numpy()
    im = ax.imshow(data, cmap="Blues", aspect="auto", vmin=0, vmax=max(60, data.max()))
    ax.set_xticks(range(len(cohort.columns)), cohort.columns, rotation=45, ha="right")
    ax.set_yticks(range(len(cohort.index)), cohort.index)
    ax.set_title("Monthly Cohort Retention (% of customers active)", fontweight="bold")
    fig.colorbar(im, ax=ax, label="Retention %", fraction=0.02, pad=0.02)
    return fig_to_uri(fig)


def table_html(df: pd.DataFrame, max_rows: int = 12) -> str:
    cols = [c for c in df.columns if not c.startswith("r_") and c not in ("rfm_score", "month", "quarter", "year")]
    subset = df[cols].head(max_rows).copy()
    for c in subset.select_dtypes("number").columns:
        subset[c] = subset[c].map(lambda v: f"{v:,.2f}" if abs(v) < 1e6 else f"{v:,.0f}")
    return subset.to_html(index=False, classes="data", border=0, escape=True)


def money(value: float) -> str:
    return f"${value:,.0f}"


def build_report(res: dict, quality: dict) -> str:
    k = res["kpis"]
    p = res["pareto"]
    cards = [
        ("Net Revenue", money(k["net_revenue"])),
        ("Gross Profit", money(k["gross_profit"])),
        ("Gross Margin", f"{k['gross_margin_pct']:.1f}%"),
        ("Orders", f"{k['orders']:,}"),
        ("Active Customers", f"{k['customers']:,}"),
        ("Average Order Value", money(k["aov"])),
        ("Return Rate", f"{k['return_rate_pct']:.1f}%"),
        ("Latest MoM Growth", f"{k['mom_growth_pct']:+.1f}%"),
    ]
    card_html = "".join(f'<div class="card"><span>{label}</span><strong>{val}</strong></div>' for label, val in cards)

    dq_rows = "".join(f"<li>{key}: <b>{'PASS' if val else 'FAIL'}</b></li>" for key, val in quality["checks"].items())
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Retail Sales &amp; Customer Analytics | Executive Report</title>
<style>
body{{font-family:Inter,Segoe UI,Arial,sans-serif;margin:0;background:#f4f6f9;color:#1d2b3a}}
header{{background:#1f4e79;color:#fff;padding:32px 6%}}
header h1{{margin:0 0 6px;font-size:26px}} header p{{margin:0;opacity:.85}}
main{{max-width:1180px;margin:0 auto;padding:24px 4% 60px}}
.grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:14px;margin-bottom:24px}}
.card{{background:#fff;border-radius:10px;padding:16px 18px;box-shadow:0 1px 4px #d9e1ea}}
.card span{{display:block;font-size:12px;color:#65778a;text-transform:uppercase;letter-spacing:.5px}}
.card strong{{display:block;font-size:24px;margin-top:6px;color:#1f4e79}}
section{{background:#fff;border-radius:10px;padding:20px 22px;margin-bottom:20px;box-shadow:0 1px 4px #d9e1ea}}
h2{{margin:0 0 12px;font-size:17px;color:#1f4e79;border-bottom:2px solid #e6edf4;padding-bottom:8px}}
.row{{display:grid;grid-template-columns:1fr 1fr;gap:20px}}
@media(max-width:820px){{.row{{grid-template-columns:1fr}}}}
img{{width:100%;height:auto}}
table.data{{width:100%;border-collapse:collapse;font-size:12px;margin-top:10px}}
table.data th{{background:#1f4e79;color:#fff;text-align:left;padding:8px}}
table.data td{{padding:7px 8px;border-bottom:1px solid #e6edf4}}
table.data tr:nth-child(even){{background:#f8fafc}}
ul{{columns:2;font-size:13px;line-height:1.8}}
.note{{background:#eef5fb;border-left:4px solid #2e86ab;padding:12px 16px;font-size:13px}}
footer{{text-align:center;font-size:12px;color:#7a8a9a;padding:20px}}
</style></head><body>
<header><h1>Retail Sales &amp; Customer Analytics</h1>
<p>Executive performance report &middot; FY2025 &middot; Generated by automated ETL + SQL + Python analytics pipeline</p></header>
<main>
{card_html}
<section><h2>1. Revenue &amp; Profit Trend</h2><img src="{chart_monthly(res['monthly'])}" alt="Monthly trend">
<div class="note"><b>Pareto insight:</b> Top {p['top_20pct_products']} of {p['total_products']} products ({p['top_20pct_products']/p['total_products']*100:.0f}%) generate <b>{p['top_20pct_revenue_share_pct']:.1f}%</b> of net revenue. Focus inventory and promotions on these SKUs.</div></section>
<section class="row"><div><h2>2. Category Performance</h2>{table_html(res['category'], 6)}</div>
<div><h2>3. Region &amp; Channel</h2>{table_html(res['region'], 4)}{table_html(res['channel'], 3)}</div></section>
<section class="row"><div><h2>4. RFM Customer Value</h2><img src="{chart_rfm(res['rfm_summary'])}" alt="RFM">{table_html(res['rfm_summary'], 6)}</div>
<div><h2>5. Top Products by Revenue</h2>{table_html(res['top_products'], 10)}</div></section>
<section><h2>6. Cohort Retention</h2><img src="{chart_cohort(res['cohort'])}" alt="Cohort retention"></section>
<section><h2>7. Data Quality &amp; Governance</h2>
<p>Raw rows: <b>{quality['raw_rows']:,}</b> &middot; Duplicates removed: <b>{quality['duplicate_rows_removed']}</b> &middot; Invalid dates: <b>{quality['invalid_date_rows_removed']}</b> &middot; Invalid numeric: <b>{quality['invalid_numeric_rows_removed']}</b> &middot; Region imputed: <b>{quality['missing_region_imputed']}</b> &middot; Clean rows: <b>{quality['clean_rows']:,}</b></p>
<ul>{dq_rows}</ul></section>
</main><footer>Automated Data Analytics Pipeline &middot; Python / pandas / SQLite / GitHub Actions</footer>
</body></html>"""


def main() -> None:
    df, quality = run_pipeline()
    res = run_all(df)
    docs = Path("docs")
    docs.mkdir(exist_ok=True)
    html = build_report(res, quality.to_dict())
    (docs / "index.html").write_text(html, encoding="utf-8")
    (Path("outputs") / "kpis.json").write_text(json.dumps(res["kpis"], indent=2), encoding="utf-8")
    print(f"Report written -> {docs / 'index.html'} ({len(html):,} bytes)")


if __name__ == "__main__":
    main()
