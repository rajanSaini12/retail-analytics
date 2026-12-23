import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

import pandas as pd

from src.analytics import kpi_summary, pareto_products, rfm_segmentation, rfm_summary
from src.bi_export import build_star_schema
from src.excel_export import build_excel
from src.generate_data import generate_transactions, inject_quality_issues
from src.pipeline import clean_transactions


class RetailPipelineTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw = inject_quality_issues(generate_transactions(seed=42, n_orders=400), seed=99)
        cls.clean, cls.report = clean_transactions(cls.raw)

    def test_deduplication(self):
        self.assertTrue(self.clean["order_id"].is_unique)
        self.assertGreater(self.report.duplicate_rows_removed, 0)

    def test_invalid_rows_removed(self):
        self.assertTrue((self.clean["units"] > 0).all())
        self.assertTrue((self.clean["unit_price"] > 0).all())
        self.assertTrue(self.clean["order_date"].notna().all())
        self.assertEqual(self.report.invalid_date_rows_removed, 5)

    def test_all_quality_gates_pass(self):
        self.assertTrue(all(self.report.checks.values()), self.report.checks)

    def test_revenue_math(self):
        expected = (self.clean["units"] * self.clean["unit_price"] * (1 - self.clean["discount_pct"])).sum()
        self.assertAlmostEqual(self.clean["gross_revenue"].sum(), expected, places=1)
        self.assertTrue((self.clean["gross_profit"] <= self.clean["gross_revenue"]).all())

    def test_kpi_consistency(self):
        k = kpi_summary(self.clean)
        self.assertEqual(k["orders"], self.clean["order_id"].nunique())
        self.assertEqual(k["customers"], self.clean["customer_id"].nunique())
        self.assertGreater(k["net_revenue"], 0)
        self.assertTrue(0 < k["gross_margin_pct"] < 100)

    def test_rfm_segments(self):
        rfm = rfm_segmentation(self.clean)
        self.assertEqual(len(rfm), self.clean["customer_id"].nunique())
        self.assertTrue(rfm["rfm_score"].between(3, 15).all())
        self.assertAlmostEqual(rfm_summary(rfm)["revenue"].sum(), self.clean["net_revenue"].sum(), places=1)

    def test_pareto(self):
        p = pareto_products(self.clean)
        self.assertGreaterEqual(p["top_20pct_revenue_share_pct"], 0)
        self.assertLessEqual(p["top_20pct_revenue_share_pct"], 100)

    def test_star_schema_exports(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp) / "mart.db"
            build_star_schema(self.clean, db)
            with closing(sqlite3.connect(db)) as conn:
                tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            self.assertTrue({"fact_orders", "dim_customer", "dim_product", "dim_date"} <= tables)

    def test_excel_workbook(self):
        from src.analytics import run_all

        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "report.xlsx"
            build_excel(run_all(self.clean), self.report.to_dict(), out)
            self.assertTrue(out.exists() and out.stat().st_size > 1000)
            with pd.ExcelFile(out) as xls:
                sheets = xls.sheet_names
            self.assertIn("Executive Summary", sheets)
            self.assertIn("Monthly Trend", sheets)


if __name__ == "__main__":
    unittest.main()
