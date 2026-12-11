# Operations Runbook

## Daily checks

1. Confirm the Airflow scheduler, DAG processor, and API server are healthy.
2. Confirm the latest DAG run completed all four tasks.
3. Review ETL row counts and rejected-row totals.
4. Verify forecast and replenishment tables contain the latest run date.
5. Review overdue shipments, stockout risk, and high-priority recommendations.
6. Confirm Power BI refresh completion.

## Health commands

```powershell
docker compose ps --all
docker compose exec postgres pg_isready -U supply_chain -d supply_chain
python -m src.database.check_connections --database both
python -m src.validation.integration --live-databases --live-docker
```

## Common incidents

### ETL validation failure

Inspect the ingestion manifest and `etl_report.json`, confirm all six files exist, and compare columns with the data dictionary. Correct the source or mapping and rerun; do not bypass validation.

### Database connection failure

Check container health, host names, ports, credentials, TLS settings, and the SQL Server ODBC driver. Test each database separately.

### Missing forecasts

Confirm the model bundle exists, features match its saved contract, sufficient history is present, and forecasting follows successful ETL validation.

### Unexpected replenishment quantities

Reconcile available stock, reservations, incoming shipments, forecast demand, lead time, safety stock, and review period. Record a business reason for manual overrides.

### Dashboard mismatch

Confirm refresh completion, parameter targets, relationship direction, active date relationship, latest forecast run, selected horizon, and filter context.

## Backup and recovery

Back up PostgreSQL, SQL Server, Airflow metadata, model bundles, and Power BI assets according to recovery objectives. Test restoration periodically outside production.

## Shutdown

```powershell
docker compose --profile airflow --profile sqlserver down
```

This preserves named volumes. Use `--volumes` only for an explicitly approved destructive reset after confirming backups and the target environment.
