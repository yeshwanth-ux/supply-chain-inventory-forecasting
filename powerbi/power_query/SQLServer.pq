section SupplyChainSQLServer;

shared SQLServerHost = "localhost" meta [IsParameterQuery=true, Type="Text", IsParameterQueryRequired=true];
shared SQLServerDatabase = "supply_chain" meta [IsParameterQuery=true, Type="Text", IsParameterQueryRequired=true];

shared SupplierPerformance = let
    Source = Sql.Database(SQLServerHost, SQLServerDatabase, [CreateNavigationProperties=false]),
    Data = Value.NativeQuery(Source, "SELECT supplier_id, supplier_name, shipment_count, delivered_shipments, delayed_shipments, on_time_delivery_rate, average_delivery_variance_days, transferred_at FROM analytics.supplier_performance", null, [EnableFolding=true]),
    Types = Table.TransformColumnTypes(Data, {{"supplier_id", type text}, {"supplier_name", type text}, {"shipment_count", Int64.Type}, {"delivered_shipments", Int64.Type}, {"delayed_shipments", Int64.Type}, {"on_time_delivery_rate", type number}, {"average_delivery_variance_days", type number}, {"transferred_at", type datetime}}),
    RateScale = Table.TransformColumns(Types, {{"on_time_delivery_rate", each if _ = null then null else _ / 100, Percentage.Type}})
in RateScale;
