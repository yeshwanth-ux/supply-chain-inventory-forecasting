# Deployment Guide

## Prepare the host

Install Git, Python 3.11+, Docker Desktop with Compose v2, and Microsoft ODBC Driver 18 if Python accesses SQL Server from the host.

```powershell
git clone git@github.com:yeshwanth-ux/supply-chain-inventory-forecasting.git
Set-Location supply-chain-inventory-forecasting
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Replace every placeholder password. Never commit `.env`; deployed environments should inject credentials from a secret store.

## Prepare data and validate

```powershell
python -m src.data.generate_synthetic --output-dir data/synthetic --seed 42
python -m src.validation.integration
docker compose config --quiet
```

Do not deploy if a deterministic gate fails. Review `reports/day23_testing_and_integration.md` and its JSON evidence.

## Start the core stack

```powershell
docker compose up -d --build
docker compose wait app
docker compose ps --all
docker compose exec postgres pg_isready -U supply_chain -d supply_chain
```

The application performs ingestion and ETL, loads PostgreSQL idempotently, writes processed outputs, and exits. A zero exit code is expected.

## Train the production model

```powershell
python -m src.forecasting.forecast_evaluation --data-dir data/synthetic --output-dir data/processed/forecasting/evaluation --model-path models/day12/best_forecasting_model.joblib
```

Keep this bundle at `SUPPLY_CHAIN_MODEL_PATH` before enabling scheduled forecasts.

## Start optional services

```powershell
docker compose --profile sqlserver up -d sqlserver sqlserver-init
docker compose --profile airflow up airflow-init
docker compose --profile airflow up -d airflow-api-server airflow-scheduler airflow-dag-processor
```

Validate live infrastructure:

```powershell
python -m src.database.check_connections --database both
python -m src.validation.integration --live-databases --live-docker
docker compose --profile airflow run --rm airflow-api-server airflow dags test supply_chain_inventory_pipeline 2026-01-01
```

## Publish analytics

Run the SQL Server transfer, refresh Power BI, verify row totals and measures, then publish through the organization’s Power BI release process.

```powershell
python -m src.database.sqlserver_integration
```

## Release checklist

- Deterministic tests pass.
- Live database and container checks pass in the target environment.
- `.env` has no placeholders and is not tracked.
- Backups and restore procedures are verified.
- The model bundle matches the documented feature contract.
- Airflow DAG parsing and a representative DAG test succeed.
- Power BI refresh succeeds and totals reconcile to database queries.
- Logs, alerts, retention, access controls, and rollback ownership are assigned.
- An authorized operator tags and pushes the reviewed release commit.

## Rollback

Redeploy the last known-good image and model bundle. Database writes use primary-key upserts, but schema changes require a reviewed migration and rollback plan. Restore volumes only from verified backups; never delete volumes as a routine rollback action.
