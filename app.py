"""Interactive Streamlit dashboard for retail sales and customer analytics."""

from __future__ import annotations

from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd
import streamlit as st

from src.analytics import run_all
from src.pipeline import run_pipeline

st.set_page_config(page_title="Retail Analytics", page_icon="📊", layout="wide")


@st.cache_data
def load_data() -> tuple[pd.DataFrame, dict]:
    raw = Path("data/raw/orders.csv")
    if not raw.exists():
        df, report = run_pipeline(raw)
    else:
        df, report = run_pipeline(raw)
    return df, report.to_dict()


df, quality = load_data()
res = run_all(df)

st.title("Retail Sales & Customer Analytics")
st.caption("FY2025 | Automated ETL, data-quality gates, KPI layer and RFM segmentation")

with st.sidebar:
    st.header("Filters")
    months = sorted(df["month"].unique())
    month_range = st.selectbox("Month", ["All"] + months[::-1])
    regions = st.multiselect("Region", sorted(df["region"].unique()), default=sorted(df["region"].unique()))
    categories = st.multiselect("Category", sorted(df["category"].unique()), default=sorted(df["category"].unique()))
    st.divider()
    st.metric("DQ Checks Passed", f"{sum(quality['checks'].values())}/{len(quality['checks'])}")
    st.caption(f"Clean rows: {quality['clean_rows']:,} / {quality['raw_rows']:,}")

f = df[df["region"].isin(regions) & df["category"].isin(categories)]
if month_range != "All":
    f = f[f["month"] == month_range]

k = res["kpis"] if month_range == "All" and set(regions) == set(df["region"].unique()) and set(categories) == set(df["category"].unique()) else None
c1, c2, c3, c4 = st.columns(4)
c1.metric("Net Revenue", f"${f['net_revenue'].sum():,.0f}", delta=f"{k['mom_growth_pct']:+.1f}% MoM" if k else None)
c2.metric("Gross Profit", f"${f['net_profit'].sum():,.0f}")
c3.metric("Gross Margin", f"{f['net_profit'].sum() / f['net_revenue'].sum() * 100:.1f}%")
c4.metric("AOV", f"${f['net_revenue'].sum() / f['order_id'].nunique():,.0f}")

tab1, tab2, tab3, tab4 = st.tabs(["Trends", "Segments", "Customers (RFM)", "Data Quality"])

with tab1:
    trend = f.groupby("month", as_index=False).agg(net_revenue=("net_revenue", "sum"), gross_profit=("net_profit", "sum"), orders=("order_id", "nunique"))
    fig, ax = plt.subplots(figsize=(10, 3.5))
    ax.bar(trend["month"], trend["net_revenue"] / 1000, color="#1f4e79", label="Net Revenue ($K)")
    ax.plot(trend["month"], trend["gross_profit"] / 1000, color="#f4a261", marker="o", label="Gross Profit ($K)")
    ax.set_ylabel("USD (thousands)")
    ax.legend(frameon=False)
    ax.tick_params(axis="x", rotation=45)
    st.pyplot(fig, use_container_width=True)
    st.dataframe(trend, use_container_width=True, hide_index=True)

with tab2:
    col1, col2 = st.columns(2)
    for col, dim in [(col1, "category"), (col2, "region")]:
        agg = f.groupby(dim, as_index=False).agg(net_revenue=("net_revenue", "sum"), orders=("order_id", "nunique"))
        agg["share_pct"] = (agg["net_revenue"] / agg["net_revenue"].sum() * 100).round(1)
        col.subheader(dim.title())
        col.dataframe(agg.sort_values("net_revenue", ascending=False), use_container_width=True, hide_index=True)

with tab3:
    rfm = res["rfm"]
    st.dataframe(res["rfm_summary"], use_container_width=True, hide_index=True)
    segment = st.selectbox("Inspect segment", sorted(rfm["segment"].unique()))
    st.dataframe(rfm[rfm["segment"] == segment].head(25), use_container_width=True, hide_index=True)

with tab4:
    st.json(quality)
    st.download_button("Download clean dataset (CSV)", f.to_csv(index=False).encode("utf-8"), "orders_clean.csv", "text/csv")

if (Path("outputs") / "kpis.json").exists():
    st.sidebar.caption("KPI snapshot: outputs/kpis.json")
