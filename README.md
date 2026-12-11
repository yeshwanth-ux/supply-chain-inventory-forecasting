# Supply Chain Inventory Forecasting

An end-to-end supply-chain analytics platform that ingests operational data, cleans and stores it in PostgreSQL, trains demand-forecasting models, produces replenishment recommendations, transfers analytical datasets to SQL Server, schedules daily workflows with Airflow, and defines Power BI inventory, forecasting, and supplier dashboards.

## Capabilities

- Reproducible sales, order, product, inventory, supplier, and shipment data.
- Reusable Pandas ingestion, validation, cleaning, and ETL pipelines.
- PostgreSQL operational schema and SQL Server analytical schema with reporting views.
- Leakage-safe demand features, baseline forecasts, Random Forest, and Gradient Boosting models.
- MAE, RMSE, WAPE, bias, and accuracy evaluation with deterministic model selection.
- Safety stock, reorder points, stockout risk, and replenishment recommendations.
- Supplier lead-time, on-time delivery, delay, and purchase-order analysis.
- Daily Airflow orchestration, Docker Compose services, and Power BI dashboard contracts.
- One-command integration validation across the complete project.

## Architecture

```mermaid
flowchart LR
    A[CSV sources] --> B[Ingestion and validation] --> C[Pandas ETL]
    C --> D[(PostgreSQL)]
    C --> E[Feature engineering] --> F[Forecast models] --> G[Demand forecasts]
    G --> H[Replenishment engine] --> D
    D --> I[SQL reporting views] --> J[(SQL Server analytics)]
    D --> K[Power BI]
    J --> K
    L[Airflow] --> B
```

See [Architecture](docs/architecture.md) for component, data-flow, deployment, and model diagrams.

## Repository structure

| Path | Purpose |
| --- | --- |
| `src/data` | Synthetic generation, ingestion, and cleaning |
| `src/database` | PostgreSQL, SQL Server, and analytical transfer utilities |
| `src/features` | Leakage-safe demand feature engineering |
| `src/forecasting` | Preparation, baselines, ML training, evaluation, and automation |
| `src/inventory` | Inventory analysis and replenishment recommendations |
| `src/analysis` | Exploratory and supplier analysis |
| `src/pipeline` | Local and Airflow-compatible pipeline entry points |
| `src/validation` | Project-wide integration validation |
| `sql` | Database schemas, views, and analysis queries |
| `airflow/dags` | Scheduled supply-chain pipeline |
| `powerbi` | Semantic model, Power Query, DAX, dashboards, and previews |
| `docker` | Application, Airflow, and SQL Server initialization assets |
| `tests` | Unit, contract, integration, dashboard, and infrastructure tests |
| `docs` | Architecture, deployment, and operations documentation |
| `reports` | Versioned implementation and validation reports |

Generated datasets, trained models, Airflow logs, and local secrets are intentionally ignored by Git.

## Requirements

- Python 3.11 or newer
- Docker Desktop with Docker Compose v2 for containerized services
- Microsoft ODBC Driver 18 for SQL Server when connecting from the host
- Power BI Desktop to build the supplied report contracts

## Quick start

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
Copy-Item .env.example .env
python -m src.data.generate_synthetic --output-dir data/synthetic --seed 42
python -m src.pipeline.run_pipeline --input-dir data/synthetic --staging-dir data/processed/local/staging --output-dir data/processed/local/etl
python -m src.validation.integration
```

Replace every placeholder password in `.env` before starting databases. Never commit `.env`.

## Containerized environment

```powershell
docker compose config --quiet
docker compose up -d --build
docker compose wait app
docker compose ps --all
```

Optional SQL Server and Airflow services:

```powershell
docker compose --profile sqlserver up -d sqlserver sqlserver-init
docker compose --profile airflow up airflow-init
docker compose --profile airflow up -d airflow-api-server airflow-scheduler airflow-dag-processor
```

Airflow is available at `http://localhost:8080`. The DAG runs daily at 02:00 UTC:

`ingest_source_data` → `run_etl_pipeline` → `validate_etl_output` → `generate_forecasts_and_replenishment`

See [Deployment](docs/deployment.md) for environment preparation, validation, and release steps.

## Main workflows

### Data and ETL

```powershell
python -m src.data.generate_synthetic --output-dir data/synthetic --seed 42
python -m src.pipeline.run_etl --input-dir data/synthetic --output-dir data/processed --load-postgres
```

### Forecast training and evaluation

```powershell
python -m src.forecasting.prepare --data-dir data/synthetic --output-dir data/processed/forecasting
python -m src.forecasting.ml_models --data-dir data/synthetic --output-dir data/processed/forecasting/ml --model-dir models/day11
python -m src.forecasting.forecast_evaluation --data-dir data/synthetic --output-dir data/processed/forecasting/evaluation --model-path models/day12/best_forecasting_model.joblib
```

### Automation, replenishment, and supplier analysis

```powershell
python -m src.forecasting.automation --data-dir data/synthetic --model-path models/day12/best_forecasting_model.joblib --output-dir data/processed/forecasting/automation --store-postgres
python -m src.inventory.replenishment --data-dir data/synthetic --output-dir data/processed/inventory_optimization
python -m src.analysis.supplier_analysis --data-dir data/synthetic --output-dir data/processed/supplier_analysis
```

### Database integration

```powershell
python -m src.database.check_connections --database both
python -m src.database.sqlserver_integration
```

## Power BI

The `powerbi` directory contains an implementation-ready semantic model rather than a binary `.pbix` file:

- `model.json`: table grains, keys, and relationships.
- `power_query/`: PostgreSQL and SQL Server import definitions.
- `calculated_objects.dax` and `dax_measures.md`: calculated objects and measures.
- Three dashboard JSON contracts, build guides, themes, and previews.

Create the queries and relationships in Power BI Desktop, mark `DimDate[Date]` as the date table, add measures to a dedicated `_Measures` table, import `inventory_theme.json`, and build each page from its JSON contract.

## Testing and release validation

```powershell
python -m src.validation.integration
python -m src.validation.integration --live-databases --live-docker
```

The validator covers Python/ETL, SQL/database contracts, forecasting/inventory, Airflow/Docker, and Power BI. It writes `data/processed/validation/day23_validation.json`, updates `reports/day23_testing_and_integration.md`, and exits nonzero when any requested check fails.

## Configuration and security

- Copy `.env.example` to `.env`; never place real credentials in tracked files.
- Use a secrets manager in deployed environments.
- Replace development database passwords and Airflow administrator credentials.
- Use appropriate database TLS and certificate verification in the target environment.
- Treat raw data, model artifacts, and analytical exports as potentially sensitive.
- Back up database volumes before upgrades or destructive maintenance.

## Documentation

- [Architecture](docs/architecture.md)
- [Deployment guide](docs/deployment.md)
- [Operations runbook](docs/operations.md)
- [Data dictionary](config/data_dictionary.md)
- [Finalization report](reports/day24_finalization.md)

## Deployment status

The codebase is integrated and covered by automated validation. A final Git push is deliberately not performed by the Day 24 workflow; release only after reviewing the diff, validation report, credentials, and target environment.
