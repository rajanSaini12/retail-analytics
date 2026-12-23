"""Business KPI and analytical layer for retail sales and customer behaviour."""

from __future__ import annotations

import pandas as pd


def kpi_summary(df: pd.DataFrame) -> dict[str, float]:
    monthly = monthly_trend(df)
    mom = monthly["net_revenue"].pct_change().dropna()
    orders = df["order_id"].nunique()
    return {
        "net_revenue": float(df["net_revenue"].sum()),
        "gross_revenue": float(df["gross_revenue"].sum()),
        "gross_profit": float(df["net_profit"].sum()),
        "gross_margin_pct": float(df["net_profit"].sum() / df["net_revenue"].sum() * 100),
        "orders": int(orders),
        "customers": int(df["customer_id"].nunique()),
        "aov": float(df["net_revenue"].sum() / orders),
        "return_rate_pct": float(df["returns_flag"].mean() * 100),
        "discount_rate_pct": float(df["discount_amount"].sum() / df["gross_revenue"].sum() * 100),
        "mom_growth_pct": float(mom.iloc[-1] * 100) if len(mom) else 0.0,
        "avg_monthly_revenue": float(monthly["net_revenue"].mean()),
    }


def monthly_trend(df: pd.DataFrame) -> pd.DataFrame:
    out = (
        df.groupby("month", as_index=False)
        .agg(
            net_revenue=("net_revenue", "sum"),
            gross_profit=("net_profit", "sum"),
            orders=("order_id", "nunique"),
            units=("units", "sum"),
            returns=("returns_flag", "sum"),
        )
        .sort_values("month")
    )
    out["aov"] = (out["net_revenue"] / out["orders"]).round(2)
    out["margin_pct"] = (out["gross_profit"] / out["net_revenue"] * 100).round(2)
    out["mom_growth_pct"] = (out["net_revenue"].pct_change() * 100).round(2)
    return out


def dimension_performance(df: pd.DataFrame, dimension: str) -> pd.DataFrame:
    revenue = df["net_revenue"].sum()
    out = (
        df.groupby(dimension, as_index=False)
        .agg(
            net_revenue=("net_revenue", "sum"),
            gross_profit=("net_profit", "sum"),
            orders=("order_id", "nunique"),
            units=("units", "sum"),
        )
        .sort_values("net_revenue", ascending=False)
    )
    out["revenue_share_pct"] = (out["net_revenue"] / revenue * 100).round(2)
    out["margin_pct"] = (out["gross_profit"] / out["net_revenue"] * 100).round(2)
    out["aov"] = (out["net_revenue"] / out["orders"]).round(2)
    return out


def rfm_segmentation(df: pd.DataFrame, snapshot: pd.Timestamp | None = None) -> pd.DataFrame:
    snapshot = snapshot or df["order_date"].max() + pd.Timedelta(days=1)
    rfm = (
        df.groupby("customer_id")
        .agg(
            recency=("order_date", lambda s: (snapshot - s.max()).days),
            frequency=("order_id", "nunique"),
            monetary=("net_revenue", "sum"),
        )
        .reset_index()
    )
    rfm["r_score"] = pd.qcut(rfm["recency"], 5, labels=False, duplicates="drop").rsub(4) + 1
    rfm["f_score"] = pd.qcut(rfm["frequency"].rank(method="first"), 5, labels=False, duplicates="drop") + 1
    rfm["m_score"] = pd.qcut(rfm["monetary"].rank(method="first"), 5, labels=False, duplicates="drop") + 1
    rfm["rfm_score"] = rfm["r_score"] + rfm["f_score"] + rfm["m_score"]

    def segment(row: pd.Series) -> str:
        r, f, m = int(row["r_score"]), int(row["f_score"]), int(row["m_score"])
        if r >= 4 and f >= 4 and m >= 4:
            return "Champions"
        if r >= 3 and f >= 3:
            return "Loyal"
        if r >= 3 and (f <= 2 or m <= 2):
            return "Potential"
        if r == 2:
            return "At Risk"
        return "Dormant"

    rfm["segment"] = rfm.apply(segment, axis=1)
    return rfm.sort_values("monetary", ascending=False).reset_index(drop=True)


def rfm_summary(rfm: pd.DataFrame) -> pd.DataFrame:
    total = rfm["monetary"].sum()
    out = (
        rfm.groupby("segment", as_index=False)
        .agg(customers=("customer_id", "nunique"), revenue=("monetary", "sum"), avg_recency=("recency", "mean"), avg_frequency=("frequency", "mean"))
        .sort_values("revenue", ascending=False)
    )
    out["revenue_share_pct"] = (out["revenue"] / total * 100).round(2)
    out["avg_recency"] = out["avg_recency"].round(1)
    out["avg_frequency"] = out["avg_frequency"].round(2)
    return out


def pareto_products(df: pd.DataFrame) -> dict[str, float | int]:
    prod = df.groupby("product_code", as_index=False)["net_revenue"].sum().sort_values("net_revenue", ascending=False)
    top_n = max(1, int(len(prod) * 0.2))
    top_share = prod.head(top_n)["net_revenue"].sum() / prod["net_revenue"].sum() * 100
    return {"total_products": int(len(prod)), "top_20pct_products": int(top_n), "top_20pct_revenue_share_pct": round(float(top_share), 2)}


def cohort_retention(df: pd.DataFrame) -> pd.DataFrame:
    first = df.groupby("customer_id")["month"].min().rename("cohort_month")
    joined = df.join(first, on="customer_id")
    cohort_size = joined.groupby("cohort_month")["customer_id"].nunique()
    table = joined.groupby(["cohort_month", "month"])["customer_id"].nunique().unstack()
    retention = table.div(cohort_size, axis=0).mul(100).round(1)
    return retention


def channel_performance(df: pd.DataFrame) -> pd.DataFrame:
    return dimension_performance(df, "channel")


def run_all(df: pd.DataFrame) -> dict:
    rfm = rfm_segmentation(df)
    return {
        "kpis": kpi_summary(df),
        "monthly": monthly_trend(df),
        "category": dimension_performance(df, "category"),
        "region": dimension_performance(df, "region"),
        "channel": channel_performance(df),
        "top_products": dimension_performance(df, "product_code").head(15),
        "rfm": rfm,
        "rfm_summary": rfm_summary(rfm),
        "pareto": pareto_products(df),
        "cohort": cohort_retention(df),
    }
