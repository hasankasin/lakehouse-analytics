-- Demonstrates Iceberg schema evolution
-- (Run from Python via pyiceberg.table API or Spark SQL)

-- Add a new column without rewriting existing data
ALTER TABLE silver.orders ADD COLUMN tax_amount DOUBLE;

-- Old queries continue to work; the new column is NULL for historical rows
SELECT order_id, order_amount, tax_amount
FROM silver.orders
LIMIT 5;

-- New writes can populate the column
INSERT INTO silver.orders VALUES
  ('O999999', 'C99999', '2026-05-23', 100.0, 'delivered', 8.50);

-- Drop a column (also non-destructive)
ALTER TABLE silver.orders DROP COLUMN tax_amount;
