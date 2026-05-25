FROM python:3.11-slim

WORKDIR /workspace

RUN pip install --no-cache-dir \
    duckdb==0.10.0 \
    pyarrow==15.0.0 \
    pandas==2.1.4 \
    pyiceberg[s3fs,sql-sqlite]==0.5.1 \
    boto3==1.34.0 \
    s3fs==2024.2.0 \
    streamlit==1.31.0 \
    plotly==5.18.0 \
    jupyter==1.0.0

ENV PYTHONUNBUFFERED=1
EXPOSE 8888 8501
