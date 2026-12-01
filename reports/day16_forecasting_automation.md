# Day 16 Forecasting Automation

## Automated workflow

The daily workflow loads the saved `gradient_boosting` production model, creates one recursive 30-day demand path for every product, and publishes consistent 7-day, 14-day, and 30-day planning horizons. Each future prediction becomes demand history for the next forecast date, so lag and rolling features never use unknown actual demand.

Forecast and replenishment writes use PostgreSQL upserts. Re-running the same model and forecast origin updates existing rows instead of creating duplicates.

## Run summary

- Forecast origin: 2025-12-31.
- Products forecast: 30.
- Unique 30-day predictions: 900.
- Horizon-tagged database rows: 1530.
- Products recommended for immediate ordering: 0.
- Recommended reorder quantity: 0 units.
- Recommended order value: $0.00.

## Operations

The Airflow DAG runs this workflow daily after ETL validation. The Day 12 model file must exist at the configured model path. PostgreSQL credentials come from environment variables and are never written to output files.
