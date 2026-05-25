"""Lakehouse analytics dashboard."""
import os

import duckdb
import pandas as pd
import plotly.express as px
import streamlit as st
from pyiceberg.catalog.sql import SqlCatalog


@st.cache_resource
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


@st.cache_data(ttl=60)
def load_table(name: str) -> pd.DataFrame:
    """Load an Iceberg table as a pandas DataFrame."""
    catalog = get_catalog()
    return catalog.load_table(name).scan().to_pandas()


st.set_page_config(page_title="Lakehouse Analytics", layout="wide")
st.title("📊 Lakehouse Analytics")
st.caption("Iceberg tables on MinIO, queried with DuckDB · Bronze → Silver → Gold pattern")

try:
    daily = load_table("gold.daily_revenue")
    segments = load_table("gold.customer_segments")
    customers = load_table("silver.customers")
except Exception as e:
    st.error(f"Could not load tables: {e}")
    st.info("Run `python ingest/batch_ingest.py` then `python transform/bronze_silver_gold.py` first.")
    st.stop()

# KPIs
col1, col2, col3, col4 = st.columns(4)
col1.metric("Total Revenue", f"${daily['total_revenue'].sum():,.0f}")
col2.metric("Total Orders", f"{daily['n_orders'].sum():,}")
col3.metric("Customers", f"{len(customers):,}")
col4.metric("Avg Order Value", f"${daily['total_revenue'].sum() / daily['n_orders'].sum():,.2f}")

st.divider()

# Daily revenue trend
st.subheader("Daily Revenue Trend")
daily_sorted = daily.sort_values("order_date")
fig = px.line(daily_sorted, x="order_date", y="total_revenue",
              title="Revenue over time")
st.plotly_chart(fig, use_container_width=True)

# Two columns
col_left, col_right = st.columns(2)

with col_left:
    st.subheader("Customer Segments")
    seg_agg = segments.groupby("segment", as_index=False).agg(
        n_customers=("n_customers", "sum"),
        total_spend=("total_spend", "sum"),
    )
    fig2 = px.pie(seg_agg, names="segment", values="n_customers")
    st.plotly_chart(fig2, use_container_width=True)

with col_right:
    st.subheader("Revenue by Country")
    country_revenue = segments.groupby("country", as_index=False).agg(
        revenue=("total_spend", "sum"),
        customers=("n_customers", "sum"),
    ).sort_values("revenue", ascending=False).head(10)
    fig3 = px.bar(country_revenue, x="country", y="revenue")
    st.plotly_chart(fig3, use_container_width=True)

# Raw data table
st.divider()
st.subheader("Top Loyal Customers")
top_customers = customers[customers["n_orders"] >= 5].nlargest(20, "lifetime_spend")
st.dataframe(top_customers, use_container_width=True, hide_index=True)

st.caption("Data refreshes every 60 seconds. Powered by Apache Iceberg + DuckDB + MinIO.")
