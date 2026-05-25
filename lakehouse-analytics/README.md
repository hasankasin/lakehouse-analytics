# Lakehouse Analytics

> Modern lakehouse architecture on your laptop: MinIO (S3) + Apache Iceberg + DuckDB + Streamlit. Bronze/Silver/Gold medallion pattern with time travel and schema evolution.

![Architecture](docs/images/architecture.png)

---

## What This Project Demonstrates

The "lakehouse" architecture is the most important data platform trend of the 2020s. This project shows the modern open-source stack:

- **Object storage with MinIO** — S3-compatible, runs locally
- **Open table format (Apache Iceberg)** — ACID transactions on a data lake
- **Medallion architecture** — Bronze (raw) → Silver (cleaned) → Gold (aggregated)
- **DuckDB as query engine** — analytics in seconds on parquet files
- **Time travel queries** — query historical versions of tables
- **Schema evolution** — add columns without rewriting data
- **Streamlit dashboards** — analytics UI reading from Iceberg

The same architecture, scaled up with Spark/Trino, powers analytics at Netflix, Airbnb, Apple.

## The Business Problem

Traditional data warehouses (Redshift, BigQuery) are great but:

- **Vendor lock-in** — your data is in a proprietary format
- **Expensive at scale** — pay per query and per storage GB
- **Single workload focus** — analytics only, no ML training on the same data

Traditional data lakes (S3 + Parquet) have:

- **No ACID transactions** — concurrent writes break things
- **No schema enforcement** — bad data silently corrupts the lake
- **No metadata catalog** — hard to know what's in there

**Lakehouses combine both:**

- Data in open formats (Parquet) in object storage (cheap, no lock-in)
- Iceberg/Delta provides ACID, schema enforcement, time travel
- Multiple query engines (Spark, Trino, DuckDB, Snowflake) read the same data

## Tool Selection

### MinIO — S3-Compatible Object Storage

**Why:** MinIO speaks the S3 API. Your code that reads from `s3://bucket/file.parquet` works identically against MinIO and real AWS S3.

**Use case for local dev:** $0 cost, no internet needed, full S3 API.

### Apache Iceberg — Table Format

The most important data infrastructure innovation of the 2020s. Iceberg makes a folder of Parquet files act like a database table:

- **ACID transactions** — atomic appends, snapshot isolation
- **Schema evolution** — add/drop/rename columns without rewriting
- **Time travel** — `SELECT * FROM table FOR TIMESTAMP AS OF '2026-01-01'`
- **Partition evolution** — change partition strategy without rewriting
- **Hidden partitioning** — query without specifying partition keys

**Iceberg vs Delta Lake vs Hudi:** Iceberg is open-source-governed, supported by AWS, Snowflake, Google, Apple, Netflix. Delta is great too but more tied to Databricks.

### DuckDB — Embedded OLAP Query Engine

DuckDB has changed how data engineers think about analytics:

- **Embedded** (runs inside Python, like SQLite for OLAP)
- **Reads Parquet/Iceberg natively** — no server needed
- **Fast** — column-store, vectorized execution
- **Free, open source**

For small-to-medium analytics (up to a few hundred GB), DuckDB beats Spark in usability and rivals it in speed. Modern data stacks increasingly include DuckDB.

### Streamlit — Dashboard

Same as before — quick way to ship an analytics UI in Python.

### PyIceberg — Python Iceberg Library

The official Python library for Iceberg. Lets us write tables without needing a JVM or Spark cluster.

## Architecture Walkthrough

![Architecture](docs/images/architecture.png)

### The Medallion Pattern

Standard pattern at every modern data company:

**Bronze (raw)** — ingested data, minimal transformation
- Original schema preserved
- Used for backfills and debugging
- Examples: raw event logs, raw API responses

**Silver (cleaned)** — validated, deduplicated, joined
- Type casts, null handling
- One row per business entity
- Examples: `dim_customers`, `fct_orders`

**Gold (aggregated)** — business-ready metrics
- Pre-aggregated for fast queries
- Tables match dashboard layouts
- Examples: `daily_revenue`, `customer_segment_kpis`

### The Three Layers (Implementation)

**Ingestion (`ingest/batch_ingest.py`):**
1. Reads CSV files from `data/raw/`
2. Writes Parquet files to `s3://lakehouse/bronze/` (MinIO)
3. Creates an Iceberg table over them

**Transformation (`transform/bronze_silver_gold.py`):**
1. Reads from Bronze via DuckDB (querying Iceberg)
2. Cleans, joins
3. Writes Silver tables back to S3 as Iceberg
4. Aggregates to Gold

**Serving (`dashboard/app.py`):**
1. Streamlit queries Gold tables via DuckDB
2. Plots and tables update on data refresh

## Project Layout

```
lakehouse-analytics/
├── README.md
├── docker-compose.yml             # MinIO + Jupyter + Streamlit
├── ingest/
│   ├── batch_ingest.py            # CSV → Iceberg Bronze
│   └── requirements.txt
├── transform/
│   ├── bronze_silver_gold.py      # Medallion transformations
│   └── time_travel_demo.py        # Demo of Iceberg time travel
├── dashboard/
│   ├── app.py                     # Streamlit dashboard
│   └── requirements.txt
├── sql/
│   ├── duckdb_queries.sql         # Example queries
│   └── schema_evolution_demo.sql
├── notebooks/
│   └── exploration.ipynb          # Ad-hoc analysis
├── data/raw/
│   ├── orders.csv
│   └── customers.csv
└── docs/images/
    └── architecture.png
```

## How to Run It

### Step 1 — Start the Stack
```bash
git clone https://github.com/YOUR_USERNAME/lakehouse-analytics.git
cd lakehouse-analytics
docker compose up -d
```

This starts:
- MinIO on `localhost:9000` (console at `:9001`, login `minioadmin/minioadmin`)
- Jupyter on `localhost:8888`
- Streamlit on `localhost:8501`

### Step 2 — Ingest to Bronze
```bash
docker compose exec jupyter python /workspace/ingest/batch_ingest.py
```

Output:
```
[14:30:01] Creating Iceberg catalog at s3://lakehouse/
[14:30:02] Loading data/raw/customers.csv (1500 rows)
[14:30:03] Wrote bronze.customers as Iceberg table v1
[14:30:03] Loading data/raw/orders.csv (3862 rows)
[14:30:05] Wrote bronze.orders as Iceberg table v1
[14:30:05] Done.
```

### Step 3 — Transform Bronze → Silver → Gold
```bash
docker compose exec jupyter python /workspace/transform/bronze_silver_gold.py
```

### Step 4 — Open the Dashboard
Visit `http://localhost:8501` — see live analytics queries over Iceberg tables.

### Step 5 — Try Time Travel
```bash
docker compose exec jupyter python /workspace/transform/time_travel_demo.py
```

This demonstrates querying the same Iceberg table at different snapshots — a feature no traditional database has built in.

## What Makes This Special

### Schema Evolution Demo

Run this in DuckDB:
```sql
-- v1: original schema
SELECT * FROM iceberg_scan('s3://lakehouse/silver/orders/');

-- Add a new column without rewriting data
ALTER TABLE silver.orders ADD COLUMN tax_amount DOUBLE;

-- Old queries still work; new column is NULL for historical data
-- New writes can populate it
```

### Time Travel Demo

```sql
-- Snapshots are automatic — every write creates one
SELECT * FROM silver.orders FOR VERSION AS OF 1;  -- yesterday's state
SELECT * FROM silver.orders FOR VERSION AS OF 2;  -- today's state

-- Reproduce a model that was trained yesterday with yesterday's data
```

### Cross-Engine Compatibility

Same Iceberg table can be queried by:
- DuckDB (this project)
- Spark SQL
- Trino / Presto
- Snowflake (external tables)
- AWS Athena

You write once, query from any engine. No lock-in.

## Sample Queries

**Gold layer: daily revenue dashboard**
```sql
SELECT order_date, n_orders, total_revenue, n_unique_customers
FROM gold.daily_revenue
WHERE order_date >= CURRENT_DATE - 30
ORDER BY order_date;
```

**Silver layer: customer 360**
```sql
SELECT customer_id, country, n_orders, lifetime_spend
FROM silver.customers
WHERE n_orders >= 5
ORDER BY lifetime_spend DESC
LIMIT 20;
```

**Bronze layer: raw audit query**
```sql
-- "What did the raw data look like for customer C00042?"
SELECT * FROM bronze.orders WHERE customer_id = 'C00042';
```

## What Would Be Different in Production

- **Iceberg catalog:** Production uses AWS Glue, Polaris, or Nessie. We use SQLite for simplicity
- **Compute:** Spark on Kubernetes, or Trino cluster, instead of DuckDB
- **Orchestration:** Airflow (Project 3 pattern) calling these transformation scripts
- **Streaming ingestion:** Flink/Spark writing to Iceberg in real time (Iceberg supports this)
- **Governance:** Lake Formation / Unity Catalog for access control
- **Cataloging:** DataHub, OpenMetadata, Amundsen for discovery
- **Cost optimization:** Auto-compaction of small files, partition pruning, sort orders

## Why This Pattern Wins

The lakehouse pattern is winning because:

1. **Costs decouple** — storage (S3) is cheap; compute can scale up/down independently
2. **No vendor lock-in** — your data lives in your S3 bucket as standard Parquet
3. **One copy of data** — analytics, ML, real-time all read the same tables
4. **Open standards** — Iceberg is owned by the Apache Foundation, not a vendor

By 2030, most large data platforms will be lakehouses. Learning this pattern now is the highest-leverage data infrastructure skill.

## Related Articles

- [Lakehouse Architecture](https://data-engineering-notes.netlify.app/articles/lakehouse.html)
- [Data Modeling](https://data-engineering-notes.netlify.app/articles/data-modeling.html)
- [BigQuery](https://data-engineering-notes.netlify.app/articles/bigquery.html) — comparison with managed warehouse
- [Data Mesh](https://data-engineering-notes.netlify.app/articles/data-mesh.html) — pattern often built on lakehouses

## License

MIT.

---

**Built by [Hasan](https://github.com/YOUR_USERNAME) · Part of a 5-project end-to-end data engineering portfolio.**
