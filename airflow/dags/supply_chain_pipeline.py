"""Daily ingestion and ETL workflow for supply-chain datasets."""

from __future__ import annotations

import os
from datetime import datetime, timedelta, timezone

from airflow.sdk import dag, task

from src.pipeline.airflow_tasks import (
    run_etl_task,
    run_ingestion_task,
    validate_etl_task,
)


DAG_ID = "supply_chain_inventory_pipeline"
SCHEDULE = "0 2 * * *"
TASK_DEPENDENCIES = (
    ("ingest_source_data", "run_etl_pipeline"),
    ("run_etl_pipeline", "validate_etl_output"),
)

INPUT_DIR = os.getenv("SUPPLY_CHAIN_INPUT_DIR", "/opt/airflow/data/synthetic")
STAGING_DIR = os.getenv(
    "SUPPLY_CHAIN_STAGING_DIR", "/opt/airflow/data/processed/airflow/staging"
)
OUTPUT_DIR = os.getenv(
    "SUPPLY_CHAIN_OUTPUT_DIR", "/opt/airflow/data/processed/airflow/etl"
)
MANIFEST_PATH = os.getenv(
    "SUPPLY_CHAIN_MANIFEST_PATH",
    "/opt/airflow/data/processed/airflow/ingestion_manifest.json",
)
LOAD_POSTGRES = os.getenv("AIRFLOW_LOAD_POSTGRES", "false").lower() in {
    "1",
    "true",
    "yes",
}


@dag(
    dag_id=DAG_ID,
    description="Validate source files, run ETL, and verify processed outputs",
    schedule=SCHEDULE,
    start_date=datetime(2025, 1, 1, tzinfo=timezone.utc),
    catchup=False,
    max_active_runs=1,
    default_args={
        "owner": "supply-chain-data",
        "retries": 2,
        "retry_delay": timedelta(minutes=5),
    },
    tags=["supply-chain", "ingestion", "etl"],
)
def supply_chain_inventory_pipeline():
    """Create the ingestion, ETL, and validation task dependency chain."""

    @task(task_id="ingest_source_data")
    def ingest_source_data() -> dict:
        return run_ingestion_task(INPUT_DIR, STAGING_DIR, MANIFEST_PATH)

    @task(task_id="run_etl_pipeline")
    def execute_etl(_ingestion_result: dict) -> dict:
        return run_etl_task(STAGING_DIR, OUTPUT_DIR, LOAD_POSTGRES)

    @task(task_id="validate_etl_output")
    def validate_etl(_etl_result: dict) -> dict:
        return validate_etl_task(OUTPUT_DIR)

    ingestion_result = ingest_source_data()
    etl_result = execute_etl(ingestion_result)
    validate_etl(etl_result)


supply_chain_pipeline = supply_chain_inventory_pipeline()
