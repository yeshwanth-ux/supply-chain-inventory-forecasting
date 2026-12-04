# Day 19 Power BI Data Modeling

## Model design

The semantic model uses Import mode and single-direction relationships. PostgreSQL provides product, supplier, warehouse, demand, sales, inventory, forecast, and replenishment data. SQL Server provides the supplier-performance analytical snapshot validated by the Day 18 integration.

The model contains four dimensions, five operational facts, and one supplier-performance snapshot. A calculated date dimension covers the complete operational and forecast date range. The forecast-run date relationship is inactive so forecast-date analysis remains the default.

## Calculations

Calculated columns cover product margin, unit revenue, available stock, and inventory status. Measures cover sales, demand, gross profit, stock availability, stockout and low-stock counts, inventory value and turnover, forecast MAE, WAPE and bias, replenishment quantities and value, and supplier delivery performance.

Forecast measures filter exactly one horizon. This is required because the stored 7-day, 14-day, and 30-day outputs repeat the initial forecast dates under each horizon.

## Implementation artifacts

- `powerbi/model.json`: table grains, keys, and relationships.
- `powerbi/power_query/PostgreSQL.pq`: PostgreSQL parameters and import queries.
- `powerbi/power_query/SQLServer.pq`: SQL Server parameters and supplier-performance query.
- `powerbi/calculated_objects.dax`: calculated date table and columns.
- `powerbi/dax_measures.md`: report measures and formatting guidance.

Automated tests validate table coverage, relationship references, filter direction, absence of active directed cycles, dual-database query coverage, credential safety, required calculated objects, and horizon-safe forecast measures. Power BI Desktop is not available on the development workstation, so a `.pbix` file and live model refresh could not be executed there.
