# Retail Sales & Customer Analytics

End-to-end Data Analyst portfolio project following production analytics standards: reproducible synthetic data with intentional quality defects, governed ETL, automated data-quality gates, SQL business queries, KPI/RFM/cohort modelling, an interactive Streamlit dashboard, unit tests, CI, and a GitHub Pages executive report.

## Business Questions Answered
- How do net revenue, gross profit, margin and AOV trend month over month?
- Which categories, regions, channels and SKUs drive revenue and margin?
- Do top 20% SKUs follow the Pareto (80/20) revenue concentration?
- Which customer segments (RFM) generate the most value, and how is monthly cohort retention trending?
- What data quality issues exist in raw orders, and how are they governed?

## Data Analyst Tech Stack
| Layer | Tool | Deliverable |
| --- | --- | --- |
| Data generation & cleaning | Python, pandas, NumPy | `data/raw/orders.csv`, `outputs/clean/orders_clean.csv` |
| Data warehouse & SQL | SQLite, star schema (fact + dims) | `outputs/retail.db`, `sql/business_queries.sql` |
| Exploratory analysis | Jupyter Notebook | `notebooks/eda_retail.ipynb` |
| Statistical / business modelling | pandas, SciPy-style metrics, RFM, cohort | `src/analytics.py`, `outputs/kpis.json` |
| BI / dashboarding | Streamlit, Matplotlib | `app.py` (interactive filters) |
| Excel reporting | openpyxl | `outputs/retail_analysis.xlsx` (formatted sheets + native chart) |
| Power BI / Tableau handoff | Star-schema CSV mart | `outputs/bi/fact_orders.csv`, `dim_customer.csv`, `dim_product.csv`, `dim_date.csv` |
| Governance & automation | Git, GitHub Actions, unittest | DQ gates, CI tests, GitHub Pages report |

## Architecture
```
src/generate_data.py   deterministic raw order generator + injected DQ defects
src/pipeline.py        schema check, dedupe, type validation, feature engineering, SQLite loader, DQ gates
src/analytics.py       KPIs, monthly trend, dimensions, RFM, Pareto, cohort retention
src/bi_export.py       star schema (fact_orders + 3 dims) & Power BI / Tableau CSV exports
src/excel_export.py    formatted Excel KPI workbook with native chart
src/report.py          self-contained static HTML report -> docs/index.html
app.py                 interactive Streamlit dashboard with filters
notebooks/eda_retail.ipynb  reproducible EDA notebook
sql/business_queries.sql  documented analyst SQL queries
tests/test_pipeline.py unittest suite for ETL and metric correctness
.github/workflows/     CI (tests) + GitHub Pages deployment
```

## Metrics (Definitions)
- **Gross Revenue** = `units * unit_price * (1 - discount_pct)`
- **Net Revenue** = `gross_revenue * (1 - returns_flag)`
- **Gross Profit** = `net_revenue - COGS`, where `COGS = units * unit_price * category_cost_ratio`
- **AOV** = `net_revenue / distinct order_id`
- **RFM** = quintile scores for Recency, Frequency and Monetary mapped to Champions / Loyal / Potential / At Risk / Dormant

## Run Locally
```bash
pip install -r requirements.txt
python -m src.generate_data
python -m src.pipeline
python -m src.report
python -m unittest discover -s tests -v
streamlit run app.py
```

Outputs: `data/raw/orders.csv`, `outputs/clean/orders_clean.csv`, `outputs/clean/quality_report.json`, `outputs/retail.db`, `outputs/kpis.json`, `docs/index.html`.

## Deploy
Every push to `main` runs the test suite and publishes `docs/index.html` to GitHub Pages via GitHub Actions.
