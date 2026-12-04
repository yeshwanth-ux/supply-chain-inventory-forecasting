# DAX Measures

Create a dedicated `_Measures` table and add the following measures. Use `calculated_objects.dax` for the date table and calculated columns.

```DAX
Total Sales = SUM ( FactSales[revenue] )

Net Units Sold = SUM ( FactSales[quantity] )

Total Demand = SUM ( FactDemand[quantity] )

Average Selling Price = DIVIDE ( [Total Sales], [Net Units Sold] )

Gross Profit =
SUMX (
    FactSales,
    FactSales[revenue] - FactSales[quantity] * RELATED ( DimProduct[unit_cost] )
)

Gross Margin Percent = DIVIDE ( [Gross Profit], [Total Sales] )

Latest Inventory Date = MAX ( FactInventory[snapshot_date] )

Available Stock =
VAR LatestDate = [Latest Inventory Date]
RETURN
CALCULATE (
    SUM ( FactInventory[Available Quantity] ),
    FactInventory[snapshot_date] = LatestDate
)

Stockout Products =
VAR LatestDate = [Latest Inventory Date]
RETURN
CALCULATE (
    DISTINCTCOUNT ( FactInventory[product_id] ),
    FactInventory[snapshot_date] = LatestDate,
    FactInventory[Available Quantity] <= 0
)

Low Stock Products =
VAR LatestDate = [Latest Inventory Date]
RETURN
CALCULATE (
    DISTINCTCOUNT ( FactInventory[product_id] ),
    FactInventory[snapshot_date] = LatestDate,
    FactInventory[Available Quantity] > 0,
    FactInventory[Available Quantity] <= FactInventory[reorder_point]
)

Average Inventory Value =
AVERAGEX (
    VALUES ( FactInventory[snapshot_date] ),
    CALCULATE (
        SUMX (
            FactInventory,
            FactInventory[Available Quantity] * RELATED ( DimProduct[unit_cost] )
        )
    )
)

Cost of Goods Sold =
SUMX ( FactSales, FactSales[quantity] * RELATED ( DimProduct[unit_cost] ) )

Inventory Turnover = DIVIDE ( [Cost of Goods Sold], [Average Inventory Value] )

Selected Forecast Horizon = SELECTEDVALUE ( FactForecast[horizon_days], 30 )

Forecast Demand =
VAR Horizon = [Selected Forecast Horizon]
RETURN
CALCULATE (
    SUM ( FactForecast[predicted_demand] ),
    KEEPFILTERS ( FactForecast[horizon_days] = Horizon )
)

Actual Demand for Forecast =
CALCULATE (
    [Total Demand],
    TREATAS ( VALUES ( FactForecast[product_id] ), FactDemand[product_id] ),
    TREATAS ( VALUES ( FactForecast[forecast_date] ), FactDemand[order_date] )
)

Forecast Error = [Forecast Demand] - [Actual Demand for Forecast]

Forecast MAE =
VAR Horizon = [Selected Forecast Horizon]
VAR ForecastGrain =
    CALCULATETABLE (
        SUMMARIZE ( FactForecast, FactForecast[product_id], FactForecast[forecast_date] ),
        FactForecast[horizon_days] = Horizon
    )
RETURN
AVERAGEX ( ForecastGrain, ABS ( [Forecast Error] ) )

Forecast WAPE =
VAR Horizon = [Selected Forecast Horizon]
VAR ForecastGrain =
    CALCULATETABLE (
        SUMMARIZE ( FactForecast, FactForecast[product_id], FactForecast[forecast_date] ),
        FactForecast[horizon_days] = Horizon
    )
RETURN
DIVIDE (
    SUMX ( ForecastGrain, ABS ( [Forecast Error] ) ),
    SUMX ( ForecastGrain, [Actual Demand for Forecast] )
)

Forecast Bias Percent =
VAR Horizon = [Selected Forecast Horizon]
VAR ForecastGrain =
    CALCULATETABLE (
        SUMMARIZE ( FactForecast, FactForecast[product_id], FactForecast[forecast_date] ),
        FactForecast[horizon_days] = Horizon
    )
RETURN
DIVIDE (
    SUMX ( ForecastGrain, [Forecast Error] ),
    SUMX ( ForecastGrain, [Actual Demand for Forecast] )
)

Forecast Accuracy = 1 - [Forecast WAPE]

Recommended Reorder Units = SUM ( FactReplenishment[recommended_reorder_quantity] )

Recommended Order Value = SUM ( FactReplenishment[recommended_order_value] )

Products Requiring Order =
CALCULATE (
    DISTINCTCOUNT ( FactReplenishment[product_id] ),
    FactReplenishment[replenishment_action] = "ORDER_NOW"
)

Supplier On-Time Rate = AVERAGE ( SupplierPerformance[on_time_delivery_rate] )

Delayed Shipments = SUM ( SupplierPerformance[delayed_shipments] )

Average Delivery Variance Days =
AVERAGE ( SupplierPerformance[average_delivery_variance_days] )
```

Format sales, profit, inventory value, and order value as currency. Format margin, WAPE, bias, accuracy, reliability, and on-time delivery as percentages. Use whole numbers for unit and product counts and one decimal place for delivery variance and turnover.
