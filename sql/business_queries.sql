-- Retail Analytics: production-style business queries against outputs/retail.db (fact_orders)
-- Usage: sqlite3 outputs/retail.db < sql/business_queries.sql

-- 1. Executive KPI summary
SELECT
  ROUND(SUM(net_revenue), 2) AS net_revenue,
  ROUND(SUM(net_profit), 2) AS gross_profit,
  ROUND(100.0 * SUM(net_profit) / SUM(net_revenue), 2) AS gross_margin_pct,
  COUNT(DISTINCT order_id) AS orders,
  COUNT(DISTINCT customer_id) AS customers,
  ROUND(SUM(net_revenue) / COUNT(DISTINCT order_id), 2) AS aov,
  ROUND(100.0 * AVG(returns_flag), 2) AS return_rate_pct
FROM fact_orders;

-- 2. Monthly revenue, profit and MoM growth
WITH monthly AS (
  SELECT substr(month, 1, 7) AS month,
         SUM(net_revenue) AS net_revenue,
         SUM(net_profit) AS gross_profit
  FROM fact_orders GROUP BY 1
)
SELECT month, ROUND(net_revenue, 2) AS net_revenue, ROUND(gross_profit, 2) AS gross_profit,
       ROUND(100.0 * (net_revenue - LAG(net_revenue) OVER (ORDER BY month))
             / LAG(net_revenue) OVER (ORDER BY month), 2) AS mom_growth_pct
FROM monthly ORDER BY month;

-- 3. Category profitability ranked by net revenue
SELECT category,
       ROUND(SUM(net_revenue), 2) AS net_revenue,
       ROUND(100.0 * SUM(net_revenue) / (SELECT SUM(net_revenue) FROM fact_orders), 2) AS revenue_share_pct,
       ROUND(100.0 * SUM(net_profit) / SUM(net_revenue), 2) AS margin_pct
FROM fact_orders GROUP BY category ORDER BY net_revenue DESC;

-- 4. Top 20% products by revenue (Pareto)
WITH ranked AS (
  SELECT product_code, SUM(net_revenue) AS revenue,
         ROW_NUMBER() OVER (ORDER BY SUM(net_revenue) DESC) AS rn,
         COUNT(*) OVER () AS total_skus
  FROM fact_orders GROUP BY product_code
)
SELECT COUNT(*) AS top_skus, ROUND(SUM(revenue), 2) AS top_revenue,
       ROUND(100.0 * SUM(revenue) / (SELECT SUM(net_revenue) FROM fact_orders), 2) AS revenue_share_pct
FROM ranked WHERE rn <= CAST(total_skus * 0.2 AS INTEGER);

-- 5. Customer RFM with decile scores
WITH base AS (
  SELECT customer_id,
         MAX(order_date) AS last_order,
         COUNT(DISTINCT order_id) AS frequency,
         SUM(net_revenue) AS monetary
  FROM fact_orders GROUP BY customer_id
),
scored AS (
  SELECT customer_id,
         CAST((SELECT MAX(julianday(last_order)) FROM base) - julianday(last_order) AS INTEGER) AS recency_days,
         frequency, monetary
  FROM base
)
SELECT customer_id, recency_days, frequency, ROUND(monetary, 2) AS monetary,
       CASE WHEN recency_days <= 30 AND frequency >= 5 THEN 'Champions'
            WHEN recency_days <= 90 AND frequency >= 3 THEN 'Loyal'
            WHEN recency_days <= 90 THEN 'Potential'
            WHEN recency_days <= 180 THEN 'At Risk'
            ELSE 'Dormant' END AS segment
FROM scored ORDER BY monetary DESC LIMIT 50;
