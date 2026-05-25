"""
Medallion transformations: Bronze → Silver → Gold using DuckDB on Iceberg.
"""
import os
from datetime import datetime

import duckdb
import pyarrow as pa
from pyiceberg.catalog.sql import SqlCatalog
from pyiceberg.exceptions import NoSuchTableError


def log(msg: str) -> None:
    print(f"[{datetime.now():%H:%M:%S}] {msg}")


def get_catalog():
    return SqlCatalog(
        "default",
        uri="sqlite:////workspace/data/catalog.db",
        warehouse="s3://lakehouse/",
        **{
            "s3.endpoint": os.getenv("S3_ENDPOINT", "http://minio:9000"),
            "s3.access-key-id": os.getenv("AWS_ACCESS_KEY_ID", "minioadmin"),
            "s3.secret-access-key": os.getenv("AWS_SECRET_ACCESS_KEY", "minioadmin"),
            "s3.region": "us-east-1",
        },
    )


def write_iceberg(catalog, name: str, arrow_table: pa.Table):
    """Drop & recreate Iceberg table from an Arrow table."""
    try:
        catalog.drop_table(name)
    except NoSuchTableError:
        pass
    t = catalog.create_table(name, schema=arrow_table.schema)
    t.append(arrow_table)
    log(f"Wrote {name} ({arrow_table.num_rows} rows)")


def main():
    catalog = get_catalog()
    
    # Read Bronze tables as DataFrames via PyIceberg
    log("Reading Bronze tables...")
    bronze_orders = catalog.load_table("bronze.orders").scan().to_pandas()
    bronze_customers = catalog.load_table("bronze.customers").scan().to_pandas()
    log(f"  bronze.orders: {len(bronze_orders)}")
    log(f"  bronze.customers: {len(bronze_customers)}")
    
    # === SILVER ===
    log("Building Silver layer with DuckDB...")
    con = duckdb.connect()
    con.register("bronze_orders", bronze_orders)
    con.register("bronze_customers", bronze_customers)
    
    silver_customers = con.execute("""
        WITH order_stats AS (
            SELECT
                customer_id,
                COUNT(*) AS n_orders,
                SUM(total_amount) AS lifetime_spend
            FROM bronze_orders
            WHERE status != 'cancelled'
            GROUP BY customer_id
        )
        SELECT
            c.customer_id,
            c.name AS customer_name,
            c.email,
            c.country,
            CAST(c.signup_date AS DATE) AS signup_date,
            COALESCE(o.n_orders, 0) AS n_orders,
            COALESCE(o.lifetime_spend, 0.0) AS lifetime_spend
        FROM bronze_customers c
        LEFT JOIN order_stats o USING (customer_id)
    """).arrow()
    write_iceberg(catalog, "silver.customers", silver_customers)
    
    silver_orders = con.execute("""
        SELECT
            order_id,
            customer_id,
            CAST(created_at AS TIMESTAMP) AS ordered_at,
            CAST(created_at AS DATE) AS order_date,
            total_amount AS order_amount,
            LOWER(status) AS status
        FROM bronze_orders
        WHERE order_id IS NOT NULL
    """).arrow()
    write_iceberg(catalog, "silver.orders", silver_orders)
    
    # === GOLD ===
    log("Building Gold layer...")
    con.register("silver_orders", silver_orders.to_pandas())
    con.register("silver_customers", silver_customers.to_pandas())
    
    daily_revenue = con.execute("""
        SELECT
            order_date,
            COUNT(*) AS n_orders,
            COUNT(DISTINCT customer_id) AS n_unique_customers,
            SUM(order_amount) AS total_revenue,
            AVG(order_amount) AS avg_order_value
        FROM silver_orders
        WHERE status != 'cancelled'
        GROUP BY order_date
        ORDER BY order_date
    """).arrow()
    write_iceberg(catalog, "gold.daily_revenue", daily_revenue)
    
    customer_segments = con.execute("""
        SELECT
            CASE
                WHEN n_orders = 0 THEN 'never_ordered'
                WHEN n_orders = 1 THEN 'one_time'
                WHEN n_orders BETWEEN 2 AND 5 THEN 'repeat'
                ELSE 'loyal'
            END AS segment,
            country,
            COUNT(*) AS n_customers,
            SUM(lifetime_spend) AS total_spend,
            AVG(lifetime_spend) AS avg_spend
        FROM silver_customers
        GROUP BY 1, 2
        ORDER BY total_spend DESC
    """).arrow()
    write_iceberg(catalog, "gold.customer_segments", customer_segments)
    
    log("Done. Gold tables ready for dashboards.")


if __name__ == "__main__":
    main()
