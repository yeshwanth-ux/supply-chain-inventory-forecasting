# Day 15 Airflow Setup

## Configuration

The project uses the pinned official Apache Airflow 3.4.0 Python 3.11 image. Docker Compose configures `LocalExecutor`, a dedicated PostgreSQL metadata database, API server, scheduler, and DAG processor. Source data, processed data, logs, plug-ins, and DAGs use project-mounted directories.

The local Compose deployment is for development and testing. Production deployments should use external secrets, managed persistence, monitoring, and a supported production deployment such as the official Helm chart or a managed Airflow service.

## Scheduled DAG

The `supply_chain_inventory_pipeline` DAG runs daily at 02:00 UTC with catch-up disabled and one active run. Tasks execute in this order:

1. `ingest_source_data` validates all six source datasets, copies them into staging, and writes an ingestion manifest.
2. `run_etl_pipeline` cleans the staged files, writes processed datasets and an ETL quality report, and optionally loads PostgreSQL.
3. `validate_etl_output` verifies every processed dataset exists, contains rows, and reconciles with the ETL report.

Each task retries twice with a five-minute delay. PostgreSQL loading is disabled by default and can be enabled with `AIRFLOW_LOAD_POSTGRES=true`.

## Verification

The task functions were executed locally in dependency order using the synthetic datasets. Ingestion staged six files, ETL processed all six without rejected rows, and final validation returned `success`.

Automated tests verify task execution, local orchestration, DAG ID and schedule, task identifiers, dependency declarations, and required Compose services. Docker is not installed on the development machine used for this implementation, so container image startup and scheduler health checks must be run on a Docker-enabled host using the README commands.
