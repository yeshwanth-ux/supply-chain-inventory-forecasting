section SupplyChainPostgreSQL;

shared PostgreSQLServer = "localhost" meta [IsParameterQuery=true, Type="Text", IsParameterQueryRequired=true];
shared PostgreSQLDatabase = "supply_chain" meta [IsParameterQuery=true, Type="Text", IsParameterQueryRequired=true];

shared DimProduct = let
    Source = PostgreSQL.Database(PostgreSQLServer, PostgreSQLDatabase, [CreateNavigationProperties=false]),
    Data = Value.NativeQuery(Source, "SELECT product_id, sku, product_name, category, supplier_id, unit_cost, unit_price FROM supply_chain.products", null, [EnableFolding=true]),
    Types = Table.TransformColumnTypes(Data, {{"product_id", type text}, {"sku", type text}, {"product_name", type text}, {"category", type text}, {"supplier_id", type text}, {"unit_cost", Currency.Type}, {"unit_price", Currency.Type}})
in Types;

shared DimSupplier = let
    Source = PostgreSQL.Database(PostgreSQLServer, PostgreSQLDatabase, [CreateNavigationProperties=false]),
    Data = Value.NativeQuery(Source, "SELECT supplier_id, supplier_name, country, lead_time_days, reliability_score FROM supply_chain.suppliers", null, [EnableFolding=true]),
    Types = Table.TransformColumnTypes(Data, {{"supplier_id", type text}, {"supplier_name", type text}, {"country", type text}, {"lead_time_days", Int64.Type}, {"reliability_score", Percentage.Type}})
in Types;

shared DimWarehouse = let
    Source = PostgreSQL.Database(PostgreSQLServer, PostgreSQLDatabase, [CreateNavigationProperties=false]),
    Data = Value.NativeQuery(Source, "SELECT warehouse_id, warehouse_name, location FROM supply_chain.warehouses", null, [EnableFolding=true]),
    Types = Table.TransformColumnTypes(Data, {{"warehouse_id", type text}, {"warehouse_name", type text}, {"location", type text}})
in Types;

shared FactDemand = let
    Source = PostgreSQL.Database(PostgreSQLServer, PostgreSQLDatabase, [CreateNavigationProperties=false]),
    Data = Value.NativeQuery(Source, "SELECT order_id, order_date, customer_id, product_id, quantity, unit_price, status FROM supply_chain.customer_orders WHERE status <> 'cancelled'", null, [EnableFolding=true]),
    Types = Table.TransformColumnTypes(Data, {{"order_id", type text}, {"order_date", type date}, {"customer_id", type text}, {"product_id", type text}, {"quantity", Int64.Type}, {"unit_price", Currency.Type}, {"status", type text}})
in Types;

shared FactSales = let
    Source = PostgreSQL.Database(PostgreSQLServer, PostgreSQLDatabase, [CreateNavigationProperties=false]),
    Data = Value.NativeQuery(Source, "SELECT sale_id, order_id, sale_date, product_id, quantity, revenue FROM supply_chain.sales", null, [EnableFolding=true]),
    Types = Table.TransformColumnTypes(Data, {{"sale_id", type text}, {"order_id", type text}, {"sale_date", type date}, {"product_id", type text}, {"quantity", Int64.Type}, {"revenue", Currency.Type}})
in Types;

shared FactInventory = let
    Source = PostgreSQL.Database(PostgreSQLServer, PostgreSQLDatabase, [CreateNavigationProperties=false]),
    Data = Value.NativeQuery(Source, "SELECT snapshot_date, product_id, warehouse_id, quantity_on_hand, quantity_reserved, reorder_point, safety_stock FROM supply_chain.inventory_snapshots", null, [EnableFolding=true]),
    Types = Table.TransformColumnTypes(Data, {{"snapshot_date", type date}, {"product_id", type text}, {"warehouse_id", type text}, {"quantity_on_hand", Int64.Type}, {"quantity_reserved", Int64.Type}, {"reorder_point", Int64.Type}, {"safety_stock", Int64.Type}})
in Types;

shared FactForecast = let
    Source = PostgreSQL.Database(PostgreSQLServer, PostgreSQLDatabase, [CreateNavigationProperties=false]),
    Data = Value.NativeQuery(Source, "SELECT forecast_run_date, model_name, horizon_days, product_id, forecast_date, forecast_day, predicted_demand FROM supply_chain.demand_forecasts", null, [EnableFolding=true]),
    Types = Table.TransformColumnTypes(Data, {{"forecast_run_date", type date}, {"model_name", type text}, {"horizon_days", Int64.Type}, {"product_id", type text}, {"forecast_date", type date}, {"forecast_day", Int64.Type}, {"predicted_demand", type number}})
in Types;

shared FactReplenishment = let
    Source = PostgreSQL.Database(PostgreSQLServer, PostgreSQLDatabase, [CreateNavigationProperties=false]),
    Data = Value.NativeQuery(Source, "SELECT recommendation_date, product_id, forecast_average_daily_demand, safety_stock, reorder_point, inventory_position, recommended_reorder_quantity, recommended_order_value, replenishment_action, priority FROM supply_chain.replenishment_recommendations", null, [EnableFolding=true]),
    Types = Table.TransformColumnTypes(Data, {{"recommendation_date", type date}, {"product_id", type text}, {"forecast_average_daily_demand", type number}, {"safety_stock", Int64.Type}, {"reorder_point", Int64.Type}, {"inventory_position", Int64.Type}, {"recommended_reorder_quantity", Int64.Type}, {"recommended_order_value", Currency.Type}, {"replenishment_action", type text}, {"priority", type text}})
in Types;

shared FactShipment = let
    Source = PostgreSQL.Database(PostgreSQLServer, PostgreSQLDatabase, [CreateNavigationProperties=false]),
    Data = Value.NativeQuery(Source, "SELECT shipment_id, supplier_id, product_id, order_date, expected_date, arrival_date, quantity, status FROM supply_chain.shipments", null, [EnableFolding=true]),
    Types = Table.TransformColumnTypes(Data, {{"shipment_id", type text}, {"supplier_id", type text}, {"product_id", type text}, {"order_date", type date}, {"expected_date", type date}, {"arrival_date", type date}, {"quantity", Int64.Type}, {"status", type text}})
in Types;
