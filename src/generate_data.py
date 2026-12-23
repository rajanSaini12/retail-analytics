"""Deterministic synthetic retail transaction generator with realistic data quality issues."""

from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

REGIONS = ["North", "South", "East", "West"]
CHANNELS = ["Online", "Retail Store", "Partner"]
CATEGORIES = {
    "Electronics": (12000, 38000, 0.68),
    "Home & Furniture": (3000, 18000, 0.62),
    "Apparel": (800, 6500, 0.55),
    "Beauty": (400, 3200, 0.48),
    "Sports": (1500, 12000, 0.60),
    "Grocery": (150, 900, 0.72),
}

PRODUCTS = {
    cat: [(f"{cat[:3].upper()}-{i:03d}", f"{cat} Item {i}") for i in range(1, 6)]
    for cat in CATEGORIES
}


def generate_transactions(seed: int = 42, n_orders: int = 6500) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    categories = list(CATEGORIES)
    product_map = {
        code: (cat, float(rng.uniform(*CATEGORIES[cat][:2])))
        for cat in categories
        for code, _ in PRODUCTS[cat]
    }
    codes = list(product_map)

    dates = pd.date_range("2025-01-01", "2025-12-31", freq="D")
    order_dates = rng.choice(dates, size=n_orders, p=np.linspace(0.7, 1.3, len(dates)) / np.linspace(0.7, 1.3, len(dates)).sum())

    customer_id = rng.integers(1001, 2201, size=n_orders)
    region = rng.choice(REGIONS, size=n_orders, p=[0.31, 0.26, 0.24, 0.19])
    channel = rng.choice(CHANNELS, size=n_orders, p=[0.52, 0.33, 0.15])
    code = rng.choice(codes, size=n_orders)
    category = [product_map[c][0] for c in code]
    unit_price = [round(product_map[c][1] * rng.uniform(0.92, 1.08), 2) for c in code]
    units = rng.integers(1, 6, size=n_orders)
    discount_pct = rng.choice([0, 0, 0, 0.05, 0.10, 0.15, 0.20], size=n_orders)
    returns_flag = rng.choice([0, 0, 0, 0, 0, 0, 0, 0, 1], size=n_orders)

    df = pd.DataFrame(
        {
            "order_id": [f"ORD-{i:06d}" for i in range(1, n_orders + 1)],
            "order_date": pd.to_datetime(order_dates).strftime("%Y-%m-%d"),
            "customer_id": [f"CUST-{c:04d}" for c in customer_id],
            "region": region,
            "channel": channel,
            "product_code": code,
            "category": category,
            "units": units,
            "unit_price": unit_price,
            "discount_pct": discount_pct,
            "returns_flag": returns_flag,
        }
    )

    return df.sample(frac=1.0, random_state=seed).reset_index(drop=True)


def inject_quality_issues(df: pd.DataFrame, seed: int = 99) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    dirty = df.copy()
    n = len(dirty)

    dupes = dirty.sample(frac=0.02, random_state=seed)
    dirty = pd.concat([dirty, dupes], ignore_index=True)

    missing_idx = rng.choice(dirty.index, size=int(n * 0.01), replace=False)
    dirty.loc[missing_idx, "region"] = None

    bad_units_idx = rng.choice(dirty.index, size=int(n * 0.003), replace=False)
    dirty.loc[bad_units_idx, "units"] = -1

    bad_price_idx = rng.choice(dirty.index, size=int(n * 0.003), replace=False)
    dirty.loc[bad_price_idx, "unit_price"] = np.nan

    bad_date_idx = rng.choice(dirty.index, size=5, replace=False)
    dirty.loc[bad_date_idx, "order_date"] = "not-a-date"

    cat_idx = rng.choice(dirty.index, size=int(n * 0.01), replace=False)
    dirty.loc[cat_idx, "category"] = "  " + dirty.loc[cat_idx, "category"].astype(str) + " "

    return dirty.sample(frac=1.0, random_state=seed).reset_index(drop=True)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, default=Path("data/raw/orders.csv"))
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--orders", type=int, default=6500)
    args = parser.parse_args()

    df = inject_quality_issues(generate_transactions(args.seed, args.orders), args.seed)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(args.out, index=False)
    print(f"Generated {len(df)} raw rows -> {args.out}")


if __name__ == "__main__":
    main()
