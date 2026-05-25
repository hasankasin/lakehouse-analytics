"""
Demonstrate Iceberg time travel — query the same table at different snapshots.
"""
import os
from datetime import datetime

from pyiceberg.catalog.sql import SqlCatalog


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


def main():
    print("=== Iceberg Time Travel Demo ===\n")
    catalog = get_catalog()
    table = catalog.load_table("silver.orders")
    
    # List all snapshots
    print("Available snapshots:")
    for snap in table.snapshots():
        ts = datetime.fromtimestamp(snap.timestamp_ms / 1000)
        print(f"  Snapshot {snap.snapshot_id}: {ts:%Y-%m-%d %H:%M:%S}")
    
    snapshots = list(table.snapshots())
    if len(snapshots) < 1:
        print("\nNo snapshots yet. Run transform/bronze_silver_gold.py first.")
        return
    
    # Query current
    current_count = len(table.scan().to_pandas())
    print(f"\nCurrent row count: {current_count}")
    
    # Query first snapshot (oldest version)
    first_snap = snapshots[0]
    first_df = table.scan(snapshot_id=first_snap.snapshot_id).to_pandas()
    print(f"Row count at first snapshot: {len(first_df)}")
    
    print("\n💡 In production:")
    print("   - Append new orders to silver.orders")
    print("   - Re-query the old snapshot to see the table BEFORE the append")
    print("   - Reproduce yesterday's analytics with yesterday's data, exactly")


if __name__ == "__main__":
    main()
