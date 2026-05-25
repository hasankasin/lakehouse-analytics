"""
Batch ingestion: CSV → Bronze Iceberg tables in MinIO.
"""
import os
from datetime import datetime
from pathlib import Path

import pandas as pd
import pyarrow as pa
from pyiceberg.catalog.sql import SqlCatalog
from pyiceberg.exceptions import NoSuchTableError


WAREHOUSE = "s3://lakehouse/"
CATALOG_URI = "sqlite:////workspace/data/catalog.db"


def log(msg: str) -> None:
    print(f"[{datetime.now():%H:%M:%S}] {msg}")


def get_catalog():
    """Initialize Iceberg SQL catalog backed by SQLite."""
    catalog = SqlCatalog(
        "default",
        uri=CATALOG_URI,
        warehouse=WAREHOUSE,
        **{
            "s3.endpoint": os.getenv("S3_ENDPOINT", "http://minio:9000"),
            "s3.access-key-id": os.getenv("AWS_ACCESS_KEY_ID", "minioadmin"),
            "s3.secret-access-key": os.getenv("AWS_SECRET_ACCESS_KEY", "minioadmin"),
            "s3.region": "us-east-1",
        },
    )
    # Create namespaces
    for ns in ["bronze", "silver", "gold"]:
        try:
            catalog.create_namespace(ns)
        except Exception:
            pass  # already exists
    return catalog


def csv_to_iceberg(catalog, csv_path: Path, table_name: str):
    """Load a CSV into an Iceberg table."""
    df = pd.read_csv(csv_path)
    log(f"Loaded {csv_path.name}: {len(df)} rows")
    
    arrow_table = pa.Table.from_pandas(df)
    full_name = f"bronze.{table_name}"
    
    try:
        catalog.drop_table(full_name)
    except NoSuchTableError:
        pass
    
    table = catalog.create_table(
        identifier=full_name,
        schema=arrow_table.schema,
    )
    table.append(arrow_table)
    log(f"Wrote {full_name} as Iceberg table")
    return table


def main():
    log("Creating Iceberg catalog at " + WAREHOUSE)
    catalog = get_catalog()
    
    data_dir = Path("/workspace/data/raw")
    
    for csv in ["customers.csv", "orders.csv"]:
        path = data_dir / csv
        if not path.exists():
            log(f"WARNING: {path} not found, skipping")
            continue
        table_name = csv.replace(".csv", "")
        csv_to_iceberg(catalog, path, table_name)
    
    log("Done.")


if __name__ == "__main__":
    main()
