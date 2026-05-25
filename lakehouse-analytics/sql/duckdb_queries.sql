-- Example DuckDB queries against Iceberg tables.
-- Run these in a DuckDB shell or notebook with the iceberg extension loaded.

-- Setup (run once)
INSTALL httpfs;
INSTALL iceberg;
LOAD httpfs;
LOAD iceberg;

SET s3_endpoint='minio:9000';
SET s3_access_key_id='minioadmin';
SET s3_secret_access_key='minioadmin';
SET s3_url_style='path';
SET s3_use_ssl=false;

-- =====================================================
-- Querying Gold layer (analytics-ready)
-- =====================================================

-- Daily revenue trend
SELECT order_date, n_orders, total_revenue, avg_order_value
FROM iceberg_scan('s3://lakehouse/gold/daily_revenue/')
ORDER BY order_date DESC
LIMIT 30;

-- Top countries by segment
SELECT country, segment, n_customers, total_spend
FROM iceberg_scan('s3://lakehouse/gold/customer_segments/')
ORDER BY total_spend DESC
LIMIT 20;

-- =====================================================
-- Querying Silver layer (cleaned, deduplicated)
-- =====================================================

-- Customer 360
SELECT customer_id, customer_name, country, n_orders, lifetime_spend
FROM iceberg_scan('s3://lakehouse/silver/customers/')
WHERE n_orders >= 5
ORDER BY lifetime_spend DESC
LIMIT 50;

-- Orders by status
SELECT status, COUNT(*) AS n, SUM(order_amount) AS revenue
FROM iceberg_scan('s3://lakehouse/silver/orders/')
GROUP BY status;

-- =====================================================
-- Querying Bronze layer (raw, for audit)
-- =====================================================

-- Original raw orders
SELECT *
FROM iceberg_scan('s3://lakehouse/bronze/orders/')
LIMIT 10;
