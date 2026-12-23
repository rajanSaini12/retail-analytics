"""Star-schema data mart and BI-ready CSV exports for Power BI / Tableau."""

from __future__ import annotations

import sqlite3
from contextlib import closing
from pathlib import Path

import pandas as pd

from src.analytics import rfm_segmentation
from src.pipeline import write_sqlite


def build_star_schema(df: pd.DataFrame, db_path: Path) -> None:
    write_sqlite(df, db_path)
    rfm = rfm_segmentation(df)

    dim_customer = rfm[["customer_id", "recency", "frequency", "monetary", "rfm_score", "segment"]].rename(
        columns={"recency": "recency_days", "frequency": "order_count", "monetary": "lifetime_revenue"}
    )
    dim_product = (
        df.groupby(["product_code", "category"], as_index=False)
        .agg(avg_unit_price=("unit_price", "mean"), units_sold=("units", "sum"), net_revenue=("net_revenue", "sum"))
        .round(2)
    )
    dim_date = (
        df[["order_date", "month", "quarter", "year"]]
        .drop_duplicates()
        .assign(order_date=lambda d: d["order_date"].dt.strftime("%Y-%m-%d"))
        .sort_values("order_date")
        .reset_index(drop=True)
    )
    dim_date["day_of_week"] = pd.to_datetime(dim_date["order_date"]).dt.day_name()

    with closing(sqlite3.connect(db_path)) as conn:
        dim_customer.to_sql("dim_customer", conn, index=False, if_exists="replace")
        dim_product.to_sql("dim_product", conn, index=False, if_exists="replace")
        dim_date.to_sql("dim_date", conn, index=False, if_exists="replace")
        conn.execute("CREATE INDEX idx_dim_customer_id ON dim_customer(customer_id)")
        conn.execute("CREATE INDEX idx_dim_product_code ON dim_product(product_code)")
        conn.execute("CREATE INDEX idx_dim_date_order ON dim_date(order_date)")
        conn.commit()


def export_bi_csvs(df: pd.DataFrame, out_dir: Path) -> list[Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    rfm = rfm_segmentation(df)
    tables = {
        "fact_orders.csv": df,
        "dim_customer.csv": rfm.rename(columns={"recency": "recency_days", "frequency": "order_count", "monetary": "lifetime_revenue"}),
        "dim_product.csv": df.groupby(["product_code", "category"], as_index=False).agg(avg_unit_price=("unit_price", "mean")),
        "dim_date.csv": dim_date_frame(df),
    }
    paths = []
    for name, frame in tables.items():
        path = out_dir / name
        frame.to_csv(path, index=False)
        paths.append(path)
    print(f"Exported {len(paths)} BI tables -> {out_dir}")
    return paths


def dim_date_frame(df: pd.DataFrame) -> pd.DataFrame:
    out = df[["order_date", "month", "quarter", "year"]].drop_duplicates().sort_values("order_date").copy()
    out["order_date"] = out["order_date"].dt.strftime("%Y-%m-%d")
    out["day_of_week"] = pd.to_datetime(out["order_date"]).dt.day_name()
    return out.reset_index(drop=True)


def main() -> None:
    from src.pipeline import run_pipeline

    df, _ = run_pipeline()
    build_star_schema(df, Path("outputs/retail.db"))
    export_bi_csvs(df, Path("outputs/bi"))


if __name__ == "__main__":
    main()
