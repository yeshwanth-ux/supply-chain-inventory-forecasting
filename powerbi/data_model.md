# Power BI Data Model

## Connections

Use Import storage mode. Create the `PostgreSQLServer`, `PostgreSQLDatabase`, `SQLServerHost`, and `SQLServerDatabase` parameters in Power Query, then use the shared query definitions in `power_query/PostgreSQL.pq` and `power_query/SQLServer.pq`. Configure credentials through Power BI data-source settings; do not place passwords in M code.

PostgreSQL supplies dimensions and operational facts. SQL Server supplies the validated supplier-performance snapshot from Day 18. This connects both project databases without importing duplicate product or sales aggregates.

Before the first refresh, load the PostgreSQL core tables, run Day 16 with `--store-postgres` so forecast and replenishment tables contain rows, and complete the Day 18 SQL Server transfer. Empty forecast or supplier tables do not invalidate relationships, but their report measures will remain blank.

## Table grain

| Table | Grain | Source |
| --- | --- | --- |
| DimDate | One row per date | DAX calculated table |
| DimProduct | One row per product | PostgreSQL `products` |
| DimSupplier | One row per supplier | PostgreSQL `suppliers` |
| DimWarehouse | One row per warehouse | PostgreSQL `warehouses` |
| FactDemand | One non-cancelled customer order line | PostgreSQL `customer_orders` |
| FactSales | One sale or return transaction | PostgreSQL `sales` |
| FactInventory | One date, product, and warehouse snapshot | PostgreSQL `inventory_snapshots` |
| FactForecast | One run, model, horizon, product, and forecast date | PostgreSQL `demand_forecasts` |
| FactReplenishment | One recommendation date and product | PostgreSQL `replenishment_recommendations` |
| SupplierPerformance | One current snapshot per supplier | SQL Server `analytics.supplier_performance` |

## Relationships

Create all relationships with single-direction filtering from dimension to fact. Disable automatic relationship detection.

- `DimProduct[product_id]` one-to-many to the product key in demand, sales, inventory, forecast, and replenishment.
- `DimSupplier[supplier_id]` one-to-many to `DimProduct[supplier_id]`.
- `DimSupplier[supplier_id]` one-to-one to `SupplierPerformance[supplier_id]`.
- `DimWarehouse[warehouse_id]` one-to-many to `FactInventory[warehouse_id]`.
- `DimDate[Date]` one-to-many to the active business date in demand, sales, inventory, forecast, and replenishment.
- Add an inactive relationship from `DimDate[Date]` to `FactForecast[forecast_run_date]`. Measures can activate it with `USERELATIONSHIP` for analysis by model run.

The complete machine-readable table and relationship contract is in `model.json`.

## Model settings

Mark `DimDate` as the date table using `DimDate[Date]`. Sort `Month` by `Month Number`, `Year Month` by `Year Month Sort`, and `Weekday` by `Weekday Number`. Hide technical identifiers from report view except where drill-through needs them. Format currency, percentages, whole units, and dates with their semantic types.

`FactForecast` stores the same initial forecast days under multiple horizons. Every forecast measure must filter one horizon. The supplied measures default to 30 days when no horizon is selected, preventing duplicate forecasts from being summed.
