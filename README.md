# Supply Chain Inventory Forecasting

Starter scaffold for demand forecasting, inventory analysis, and replenishment planning.

## Status

Data collection, database setup, Pandas ETL, SQL reporting, exploratory analysis, inventory analysis, and forecasting preparation are implemented. Forecast model training and Airflow components remain placeholders.

## Structure

- data/raw, data/processed, data/synthetic: input, cleaned, and generated datasets
- notebooks: exploration, inventory analysis, and forecasting starter notebooks
- src/data: ingestion and cleaning
- src/database: PostgreSQL and SQL Server helpers
- src/features: feature engineering
- src/forecasting: training, prediction, and evaluation
- src/inventory: replenishment
- src/pipeline: pipeline entry point
- sql/schema, sql/queries, sql/views: SQL definitions
- airflow/dags: scheduling placeholder
- powerbi: planned measures and data model
- models, reports/figures: generated artifacts
- tests, config: future tests and configuration
- docker/Dockerfile and docker-compose.yml: scaffold container

Empty directories contain .gitkeep files; Python packages contain __init__.py.

## Setup (PowerShell)

Use Python 3.11 or later, from the repository root:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
python -m src.pipeline.run_pipeline
```

Configure .env before implementing database connections. SQL Server requires an appropriate system ODBC driver. Launch notebooks with `jupyter lab`.

After creating .env, run `docker compose up --build` to execute the scaffold entry point. It prints a status message and exits. Database and Airflow services are not configured. Install Airflow separately using constraints for your chosen Python and Airflow versions.

## Next steps

Define data contracts and SQL schemas, implement ingestion and cleaning, build forecasting baselines with chronological validation, implement replenishment, then connect pipeline stages and add tests and scheduling.

Local secrets, datasets, model outputs, and generated figures are ignored by Git.

## Day 2: data collection

Generate and validate the development datasets from the repository root:

```powershell
py -m src.data.generate_synthetic --output-dir data/synthetic --seed 42
```

This creates `products.csv`, `suppliers.csv`, `inventory.csv`, `orders.csv`, `sales.csv`, and `shipments.csv`. The fixed seed makes output reproducible. See `config/data_dictionary.md` for grain and relationships. Place unchanged external sources in `data/raw`; local dataset contents remain ignored to avoid committing sensitive or large files.

Run tests with `py -m unittest discover -s tests -v`.
## Day 3: database setup

Copy `.env.example` to `.env`, replace both example passwords, and start the databases:

```powershell
Copy-Item .env.example .env
docker compose up -d postgres sqlserver sqlserver-init
docker compose ps
```

PostgreSQL initializes `sql/schema/postgres.sql` on its first empty data volume. The one-shot `sqlserver-init` service waits for SQL Server and applies `sql/schema/sqlserver.sql`. Both schemas contain suppliers, products, warehouses, inventory snapshots, customer orders, sales, and shipments with primary keys, foreign keys, checks, and query indexes.

Python connections are provided by `src.database.postgres.create_postgres_engine` and `src.database.sqlserver.create_sqlserver_engine`. SQL Server also requires Microsoft ODBC Driver 18 when Python runs directly on the host. Use each module's `check_connection` helper for a live connectivity check.

```powershell
py -m src.database.check_connections --database both
```

To recreate databases from scratch, stop the services and explicitly remove their named volumes before starting them again. This deletes database contents, so only do it when the stored data is disposable.

## Day 4: data cleaning and ETL

Run extraction, cleaning, and processed CSV output with:

```powershell
py -m src.pipeline.run_etl --input-dir data/synthetic --output-dir data/processed
```

The pipeline standardizes column names, IDs, dates, statuses, integers, and monetary fields. It fills optional inventory reservations, removes records with invalid required values, keeps the latest duplicate primary key, removes orphaned foreign-key rows, and writes `data/processed/etl_report.json` with quality counts.

After the PostgreSQL schema is initialized and `.env` contains valid credentials, load the cleaned data with idempotent upserts:

```powershell
py -m src.pipeline.run_etl --input-dir data/synthetic --output-dir data/processed --load-postgres
```

Tables are loaded in dependency order inside a transaction. Existing primary keys are updated, allowing safe reruns without duplicate records.

## Day 5: SQL analysis

Reporting views are defined for both databases:

- `vw_product_sales`: sales, demand, returns, and last sale by product
- `vw_inventory_availability`: latest stock, availability, status, and recommended reorder quantity
- `vw_monthly_sales`: monthly sales and unit trend
- `vw_product_performance`: combined sales and inventory ranking
- `vw_supplier_performance`: delivery counts, on-time rate, and schedule variance

PostgreSQL queries are in `sql/queries/postgres_analysis.sql`; SQL Server queries are in `sql/queries/sqlserver_analysis.sql`. They cover total sales and demand, stock availability, top-selling and slow-moving products, monthly trends, and inventory valuation.

Fresh Docker database volumes create the views automatically. For an existing PostgreSQL database, apply `sql/views/postgres_views.sql` with `psql`. For an existing SQL Server database, run `sql/views/sqlserver_views.sql` with SQLCMD mode enabled and supply the `DatabaseName` variable.

## Day 6: exploratory data analysis

Generate analysis tables, four PNG figures, and the business-insights report with:

```powershell
py -m src.analysis.eda --data-dir data/synthetic --figure-dir reports/figures --report reports/day6_eda.md
```

The workflow analyzes monthly sales and demand, complete-month seasonality, product performance, latest inventory availability, and sales and inventory distributions. It excludes the final partial month from seasonal comparisons and documents the limited history available for seasonal conclusions.

## Day 7: inventory analysis

Calculate stock availability, turnover, low stock, excess and slow-moving inventory, and stockout risk with:

```powershell
py -m src.inventory.analysis --data-dir data/synthetic --report reports/day7_inventory_analysis.md
```

The workflow writes product-level results to `reports/inventory_tables/inventory_analysis.csv` and documents definitions and actions in the Markdown report. Thresholds can be changed with `--trailing-days`, `--excess-cover-days`, and `--slow-turnover-threshold`.

Because the current data contains one inventory snapshot, turnover is explicitly reported as annualized unit demand divided by current on-hand stock. Add periodic snapshots before using the standard average-inventory turnover formula.

## Day 8: demand forecasting preparation

Create complete daily demand history and chronological model datasets with:

```powershell
py -m src.forecasting.prepare --data-dir data/synthetic --output-dir data/processed/forecasting --report reports/day8_forecasting_preparation.md
```

The workflow aggregates non-cancelled order quantities by product and date, inserts missing product/date combinations with zero demand, and adds past-only calendar, lag, and rolling features. It writes `daily_demand.csv`, `model_data.csv`, `train.csv`, `test.csv`, and `metadata.json` under the output directory.

The default test set contains the final 30 calendar days for every product. Change the holdout with `--test-days`; chronological boundaries remain shared across products to prevent leakage.

## Day 9: feature engineering

Generate leakage-safe model features and final training data with:

```powershell
py -m src.forecasting.prepare --data-dir data/synthetic --output-dir data/processed/forecasting --report reports/day9_feature_engineering.md
```

The workflow creates previous-day demand, 7-day and 30-day demand lags, 7-day and 30-day trailing averages and standard deviations, calendar fields, cyclical date encodings, and seasonal indicators. Rolling calculations are shifted by one day, so each row uses only information available before its target date.

`final_training_data.csv` and `final_testing_data.csv` contain the numeric model features and `target_demand`, while retaining `product_id` and `date` for traceability. Fit preprocessing and forecasting models only on the training file.

## Day 10: baseline forecasting

Generate moving-average and last-observation forecasts with:

```powershell
py -m src.forecasting.baseline --data-dir data/synthetic --output-dir data/processed/forecasting/baseline --report reports/day10_baseline_forecasting.md
```

The workflow backtests both baselines from one shared forecast origin over 7-day, 14-day, and 30-day horizons. Moving-average predictions use a 7-day window by default and are generated recursively without reading holdout actuals. Change the window with `--moving-average-window`.

Outputs include a combined prediction file, one file per forecast horizon, comparison metrics, metadata, and a Markdown report. MAE, RMSE, mean error, and WAPE provide consistent benchmarks for later models.

## Day 11: machine learning models

Train and compare tuned Random Forest and Gradient Boosting models with:

```powershell
py -m src.forecasting.ml_models --data-dir data/synthetic --output-dir data/processed/forecasting/ml --model-dir models/day11 --report reports/day11_ml_models.md
```

The workflow uses a chronological validation window to tune tree count, depth, leaf size, and learning rate where applicable. It refits each selected configuration on the full training period, generates nonnegative holdout predictions, and compares MAE, RMSE, WAPE, mean error, and R².

Outputs include model predictions, performance metrics, all tuning candidates, feature importances, metadata, and serialized fitted models. The default validation window is 30 days and can be changed with `--validation-days`.

## Day 12: forecast evaluation

Evaluate the trained model candidates and save the best model with:

```powershell
py -m src.forecasting.forecast_evaluation --data-dir data/synthetic --output-dir data/processed/forecasting/evaluation --model-path models/day12/best_forecasting_model.joblib --report reports/day12_forecast_evaluation.md
```

The workflow compares Random Forest and Gradient Boosting predictions against the same chronological holdout using MAE, RMSE, WAPE, average forecast bias, and percentage bias. It selects the lowest-MAE model, with RMSE, WAPE, absolute bias, and model name used as deterministic tie-breakers.

The selected model is saved as a bundle containing the fitted estimator, ordered feature contract, target definition, nonnegative prediction floor, evaluation metrics, and training metadata for future prediction workflows.

## Day 13: inventory optimization

Generate safety stock, reorder points, and automated replenishment recommendations with:

```powershell
py -m src.inventory.replenishment --data-dir data/synthetic --output-dir data/processed/inventory_optimization --report reports/day13_inventory_optimization.md
```

The workflow calculates zero-filled daily demand variability, service-level safety stock, supplier lead-time demand, reorder points, inventory position, and order-up-to quantities. Available stock excludes reservations, while inventory position adds undelivered inbound shipments to avoid duplicate purchasing.

Outputs include recommendations for every product, an action-only queue, summary metadata, and a Markdown report. Defaults use a 95% service level, 90 demand-history days, and a 30-day review period; all three assumptions are configurable through command-line options.

## Day 14: supplier and order analysis

Analyze supplier delivery and inbound purchase-order performance with:

```powershell
py -m src.analysis.supplier_analysis --data-dir data/synthetic --output-dir data/processed/supplier_analysis --report reports/day14_supplier_analysis.md
```

The workflow calculates promised and actual lead times, on-time and late-delivery rates, delivery schedule variance, open overdue shipments, and inbound order status by supplier. Since the source data has no separate purchase-order header, each shipment record is treated as an inbound purchase-order line.

Suppliers are classified with transparent reliability checks covering on-time performance, configured reliability, actual-versus-configured lead time, and open overdue shipments. Outputs include supplier performance, delayed-shipment details, purchase-order status, summary metadata, and a Markdown report.

## Day 15: Airflow setup

Airflow runs in Linux containers using the pinned official Airflow 3.4.0 Python 3.11 image, `LocalExecutor`, and a dedicated PostgreSQL metadata database. Copy `.env.example` to `.env`, replace every example password, then initialize and start Airflow:

```powershell
docker compose --profile airflow up airflow-init
docker compose --profile airflow up -d airflow-api-server airflow-scheduler airflow-dag-processor
docker compose ps
```

Open `http://localhost:8080` and sign in with `AIRFLOW_ADMIN_USERNAME` and `AIRFLOW_ADMIN_PASSWORD`. The `supply_chain_inventory_pipeline` DAG runs daily at 02:00 UTC with this dependency chain: `ingest_source_data` → `run_etl_pipeline` → `validate_etl_output` → `generate_forecasts_and_replenishment`.

The ingestion task validates all six source datasets and copies them to a staging directory. ETL cleans the staged files and optionally loads PostgreSQL when `AIRFLOW_LOAD_POSTGRES=true`. Validation confirms every processed dataset exists and contains rows.

Run the same pipeline locally without Airflow:

```powershell
py -m src.pipeline.run_pipeline --input-dir data/synthetic --staging-dir data/processed/airflow/staging --output-dir data/processed/airflow/etl
```

Test DAG parsing and one complete task run inside the Airflow container:

```powershell
docker compose --profile airflow run --rm airflow-api-server airflow dags list
docker compose --profile airflow run --rm airflow-api-server airflow dags test supply_chain_inventory_pipeline 2025-01-01
```

The Compose configuration is intended for local development. Use a managed Airflow service or the official Helm chart with external secrets and production-grade monitoring for deployment.

## Day 16: forecasting automation

Generate recursive 7-day, 14-day, and 30-day forecasts and forecast-driven replenishment recommendations with:

```powershell
py -m src.forecasting.automation --data-dir data/synthetic --model-path models/day12/best_forecasting_model.joblib --output-dir data/processed/forecasting/automation --report reports/day16_forecasting_automation.md
```

Add `--store-postgres` after PostgreSQL is running and the core product tables have been loaded. Forecast and replenishment writes are idempotent PostgreSQL upserts, so retrying the same run updates matching records rather than duplicating them.

The Airflow DAG runs the same automation after successful ETL validation. It reads the saved Day 12 model through `SUPPLY_CHAIN_MODEL_PATH`, writes CSV outputs to `SUPPLY_CHAIN_FORECAST_OUTPUT_DIR`, and stores database results when `AIRFLOW_STORE_FORECASTS_POSTGRES=true`. Run Day 12 once before enabling the scheduled forecast task so the configured model artifact exists.

## Day 17: Docker setup

The default Compose stack contains PostgreSQL and the Python application. The application waits for PostgreSQL to pass its health check, runs the ingestion and ETL pipeline, loads cleaned data with idempotent upserts, writes processed files to the host, and exits successfully.

Create the local environment file and replace every placeholder password:

```powershell
Copy-Item .env.example .env
docker compose config --quiet
```

Build and test the core environment:

```powershell
docker compose build app
docker compose up -d --build
docker compose wait app
docker compose ps --all
docker compose exec postgres pg_isready -U supply_chain -d supply_chain
docker compose exec postgres psql -U supply_chain -d supply_chain -c "SELECT COUNT(*) FROM supply_chain.products;"
```

Processed files persist in `data/processed`, while PostgreSQL data persists in the named `postgres_data` volume. Source files and model artifacts are mounted read-only. Stop containers with `docker compose down`; add `--volumes` only when you intentionally want to erase database data.

SQL Server and Airflow remain optional profiles:

```powershell
docker compose --profile sqlserver up -d sqlserver sqlserver-init
docker compose --profile airflow up airflow-init
docker compose --profile airflow up -d airflow-api-server airflow-scheduler airflow-dag-processor
```

## Day 18: SQL Server integration

The integration transfers three current analytical datasets from PostgreSQL reporting views into SQL Server tables under the `analytics` schema:

- `analytics.product_performance`
- `analytics.monthly_sales`
- `analytics.supplier_performance`

Start the databases and initialize their schemas:

```powershell
docker compose up -d postgres
docker compose --profile sqlserver up -d sqlserver
docker compose --profile sqlserver up sqlserver-init
```

Ensure the PostgreSQL core tables contain data, install Microsoft ODBC Driver 18 on the Python host, and run:

```powershell
py -m src.database.check_connections --database both
py -m src.database.sqlserver_integration --report reports/day18_sqlserver_integration.md
```

The transfer checks both connections, reads the PostgreSQL analytical views, creates missing SQL Server analytical tables, and replaces all three snapshots in one transaction. It then reads every target row back and verifies identifiers and dates exactly and numeric values within one cent. Any mismatch exits with an error. The table definitions are also included in `sql/schema/sqlserver.sql` for new SQL Server volumes.

## Day 19: Power BI data modeling

The Power BI semantic-model specification is in `powerbi/model.json`. It defines PostgreSQL dimensions and facts for demand, sales, inventory, forecasts, and replenishment plus the SQL Server supplier-performance snapshot. Power Query definitions are stored in `powerbi/power_query`, and DAX calculated objects and measures are documented in `powerbi/calculated_objects.dax` and `powerbi/dax_measures.md`.

In Power BI Desktop:

1. Create text parameters for the PostgreSQL server/database and SQL Server host/database.
2. Add the shared Power Query definitions and authenticate each data source through Data source settings.
3. Load the ten model tables in Import mode.
4. Create the relationships from `powerbi/model.json` with single-direction dimension-to-fact filtering.
5. Add the date table and calculated columns, mark `DimDate[Date]` as the date table, then add the supplied measures to a dedicated `_Measures` table.
6. Disable automatic date/time and automatic relationship detection, refresh the model, and verify that each dimension key is unique.

Forecast rows overlap across the 7-day, 14-day, and 30-day horizons. The supplied forecast measures always select one horizon and default to 30 days, preventing double counting when no horizon slicer is active.

Before refreshing Power BI, load the PostgreSQL core tables, run Day 16 with `--store-postgres`, and complete the Day 18 SQL Server transfer so forecast, replenishment, and supplier-performance tables are populated.

## Day 20: inventory dashboard

Build the `Inventory Overview` Power BI page from `powerbi/inventory_dashboard.json`, then import `powerbi/inventory_theme.json`. The dashboard includes KPI cards for available stock, reserved stock, low-stock products, excess-stock products, and inventory turnover; category-level stock and attention charts; an inventory trend; and a conditionally formatted product matrix.

Use the product, category, and inventory-date slicers specified in the dashboard contract. All slicers filter every visual, while chart selections cross-filter the other charts and detail matrix. The required measures are in `powerbi/dax_measures.md`, and `powerbi/inventory_dashboard_preview.svg` provides the approved page layout.

Low stock uses the latest snapshot within the current date context. Excess stock follows the Day 7 definition: available stock must exceed both reorder point plus safety stock and 180 days of average demand cover. This keeps dashboard flags consistent with the Python inventory analysis.

## Day 21: forecasting dashboard

Build the `Forecasting Overview` Power BI page from `powerbi/forecasting_dashboard.json` and use the existing inventory theme. The page overlays actual and forecast demand, displays separate 7-day, 14-day, and 30-day prediction charts, reports MAE, RMSE, WAPE, bias, and accuracy, and supports product, category, model, and forecast-date filtering.

The measures in `powerbi/dax_measures.md` default to the latest forecast run and exactly one horizon. Accuracy calculations stop at the latest date with actual demand, so future forecasts are not incorrectly scored as zero demand. Use `powerbi/forecasting_dashboard_preview.svg` as the approved page layout.

## Day 22: supplier dashboard

Build the `Supplier Overview` page from `powerbi/supplier_dashboard.json` and reuse `powerbi/inventory_theme.json`. The page reports purchase-order volume, on-time delivery, average actual lead time, delayed shipments, open orders, status distribution, supplier performance, and shipment-level delay details.

Supplier, country, order-status, and order-date slicers filter every visual. The date slicer uses shipment order date; expected-date and arrival-date relationships remain inactive. Each shipment represents an inbound purchase-order line because no separate PO header exists. Delay rules match Day 14. Use `powerbi/supplier_dashboard_preview.svg` as the approved layout.

## Day 23: testing and integration

Run the complete deterministic validation suite and write machine-readable and Markdown results with:

```powershell
py -m src.validation.integration
```

The five gates cover Python/ETL, SQL and database contracts, forecasting and inventory calculations, Airflow and Docker definitions, and all Power BI pages. To validate running infrastructure as well, start the required services and add `--live-databases`, `--live-docker`, or both. Live checks are reported separately and fail the command when requested but unavailable; skipped live checks do not hide deterministic failures.
