"""Ingestion, data-quality validation, feature engineering and SQLite loading."""

from __future__ import annotations

import json
import sqlite3
from contextlib import closing
from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd

REQUIRED_COLUMNS = [
    "order_id",
    "order_date",
    "customer_id",
    "region",
    "channel",
    "product_code",
    "category",
    "units",
    "unit_price",
    "discount_pct",
    "returns_flag",
]

CATEGORY_COST_RATIO = {
    "Electronics": 0.68,
    "Home & Furniture": 0.62,
    "Apparel": 0.55,
    "Beauty": 0.48,
    "Sports": 0.60,
    "Grocery": 0.72,
}


@dataclass
class QualityReport:
    raw_rows: int = 0
    duplicate_rows_removed: int = 0
    invalid_date_rows_removed: int = 0
    invalid_numeric_rows_removed: int = 0
    missing_region_imputed: int = 0
    clean_rows: int = 0
    checks: dict[str, bool] = field(default_factory=dict)

    def to_dict(self) -> dict:
        return self.__dict__


def load_raw(path: Path) -> pd.DataFrame:
    df = pd.read_csv(path)
    missing = set(REQUIRED_COLUMNS) - set(df.columns)
    if missing:
        raise ValueError(f"Missing required columns: {sorted(missing)}")
    return df


def clean_transactions(raw: pd.DataFrame) -> tuple[pd.DataFrame, QualityReport]:
    report = QualityReport(raw_rows=len(raw))
    df = raw.copy()

    for col in ["region", "channel", "category", "product_code", "order_id", "customer_id"]:
        df[col] = df[col].astype("string").str.strip()

    before = len(df)
    df = df.drop_duplicates(subset=["order_id"], keep="last")
    report.duplicate_rows_removed = before - len(df)

    df["order_date"] = pd.to_datetime(df["order_date"], errors="coerce")
    bad_dates = df["order_date"].isna()
    report.invalid_date_rows_removed = int(bad_dates.sum())
    df = df.loc[~bad_dates].copy()

    for col in ["units", "unit_price", "discount_pct", "returns_flag"]:
        df[col] = pd.to_numeric(df[col], errors="coerce")

    bad_numeric = (
        df["units"].isna()
        | (df["units"] <= 0)
        | df["unit_price"].isna()
        | (df["unit_price"] <= 0)
        | df["discount_pct"].isna()
        | (df["discount_pct"] < 0)
        | (df["discount_pct"] > 0.5)
        | df["returns_flag"].isna()
    )
    report.invalid_numeric_rows_removed = int(bad_numeric.sum())
    df = df.loc[~bad_numeric].copy()

    missing_region = df["region"].isna() | (df["region"] == "")
    report.missing_region_imputed = int(missing_region.sum())
    df["region"] = df["region"].fillna("Unknown").replace("", "Unknown")

    cost_ratio = df["category"].map(CATEGORY_COST_RATIO).fillna(0.62)
    df["gross_revenue"] = (df["units"] * df["unit_price"] * (1 - df["discount_pct"])).round(2)
    df["cogs"] = (df["units"] * df["unit_price"] * cost_ratio).round(2)
    df["gross_profit"] = (df["gross_revenue"] - df["cogs"]).round(2)
    df["net_revenue"] = (df["gross_revenue"] * (1 - df["returns_flag"])).round(2)
    df["net_profit"] = (df["gross_profit"] * (1 - df["returns_flag"])).round(2)
    df["discount_amount"] = (df["units"] * df["unit_price"] * df["discount_pct"]).round(2)
    df["month"] = df["order_date"].dt.to_period("M").astype(str)
    df["quarter"] = df["order_date"].dt.to_period("Q").astype(str)
    df["year"] = df["order_date"].dt.year
    df["units"] = df["units"].astype(int)
    df["returns_flag"] = df["returns_flag"].astype(int)

    report.clean_rows = len(df)
    report.checks = {
        "unique_order_ids": bool(df["order_id"].is_unique),
        "no_null_dates": bool(df["order_date"].notna().all()),
        "positive_units_and_price": bool((df["units"] > 0).all() and (df["unit_price"] > 0).all()),
        "valid_discount_range": bool(df["discount_pct"].between(0, 0.5).all()),
        "valid_return_flag": bool(df["returns_flag"].isin([0, 1]).all()),
        "revenue_reconciles": bool(
            abs(df["net_revenue"].sum() - (df["gross_revenue"] * (1 - df["returns_flag"])).sum()) < 0.01
        ),
    }
    failed = [k for k, v in report.checks.items() if not v]
    if failed:
        raise ValueError(f"Data quality checks failed: {failed}")

    return df.sort_values("order_date").reset_index(drop=True), report


def write_sqlite(df: pd.DataFrame, db_path: Path) -> None:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(db_path)) as conn:
        conn.execute("DROP TABLE IF EXISTS fact_orders")
        df.to_sql("fact_orders", conn, index=False)
        conn.execute("CREATE INDEX idx_orders_date ON fact_orders(order_date)")
        conn.execute("CREATE INDEX idx_orders_customer ON fact_orders(customer_id)")
        conn.execute("CREATE INDEX idx_orders_category ON fact_orders(category)")
        conn.commit()


def run_pipeline(raw_path: Path = Path("data/raw/orders.csv"), out_dir: Path = Path("outputs")) -> tuple[pd.DataFrame, QualityReport]:
    df, report = clean_transactions(load_raw(raw_path))
    clean_dir = out_dir / "clean"
    clean_dir.mkdir(parents=True, exist_ok=True)
    df.to_csv(clean_dir / "orders_clean.csv", index=False)
    write_sqlite(df, out_dir / "retail.db")
    (clean_dir / "quality_report.json").write_text(json.dumps(report.to_dict(), indent=2), encoding="utf-8")
    print(f"Pipeline complete: {report.raw_rows} raw -> {report.clean_rows} clean rows")
    print(json.dumps(report.to_dict(), indent=2))
    return df, report


if __name__ == "__main__":
    run_pipeline()
