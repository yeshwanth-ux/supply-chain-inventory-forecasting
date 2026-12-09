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

On-Hand Stock =
VAR LatestDate = [Latest Inventory Date]
RETURN
CALCULATE (
    SUM ( FactInventory[quantity_on_hand] ),
    FactInventory[snapshot_date] = LatestDate
)

Reserved Stock =
VAR LatestDate = [Latest Inventory Date]
RETURN
CALCULATE (
    SUM ( FactInventory[quantity_reserved] ),
    FactInventory[snapshot_date] = LatestDate
)

Available Stock =
VAR LatestDate = [Latest Inventory Date]
RETURN
CALCULATE (
    SUM ( FactInventory[Available Quantity] ),
    FactInventory[snapshot_date] = LatestDate
)

Reorder Point =
VAR LatestDate = [Latest Inventory Date]
RETURN
CALCULATE (
    SUM ( FactInventory[reorder_point] ),
    FactInventory[snapshot_date] = LatestDate
)

Safety Stock =
VAR LatestDate = [Latest Inventory Date]
RETURN
CALCULATE (
    SUM ( FactInventory[safety_stock] ),
    FactInventory[snapshot_date] = LatestDate
)

Stockout Products =
COUNTROWS (
    FILTER ( VALUES ( DimProduct[product_id] ), [Available Stock] <= 0 )
)

Low Stock Products =
COUNTROWS (
    FILTER (
        VALUES ( DimProduct[product_id] ),
        [Available Stock] > 0 && [Available Stock] <= [Reorder Point]
    )
)

Observed Demand Days =
VAR FirstSaleDate = CALCULATE ( MIN ( FactSales[sale_date] ), REMOVEFILTERS ( DimDate ) )
VAR LastInventoryDate = [Latest Inventory Date]
RETURN
IF (
    NOT ISBLANK ( FirstSaleDate ) && NOT ISBLANK ( LastInventoryDate ),
    DATEDIFF ( FirstSaleDate, LastInventoryDate, DAY ) + 1
)

Annualized Unit Demand =
DIVIDE (
    MAX ( [Net Units Sold], 0 ) * 365,
    [Observed Demand Days]
)

Average Daily Demand = DIVIDE ( [Annualized Unit Demand], 365 )

Excess Target Stock =
MAX (
    [Reorder Point] + [Safety Stock],
    [Average Daily Demand] * 180
)

Excess Units =
SUMX (
    VALUES ( DimProduct[product_id] ),
    MAX ( [Available Stock] - [Excess Target Stock], 0 )
)

Excess Stock Products =
COUNTROWS (
    FILTER ( VALUES ( DimProduct[product_id] ), [Excess Units] > 0 )
)

Excess Inventory Value =
SUMX (
    VALUES ( DimProduct[product_id] ),
    [Excess Units] * CALCULATE ( MAX ( DimProduct[unit_cost] ) )
)

Inventory Status =
SWITCH (
    TRUE (),
    [Available Stock] <= 0, "OUT_OF_STOCK",
    [Available Stock] <= [Reorder Point], "LOW_STOCK",
    [Excess Units] > 0, "EXCESS_STOCK",
    "IN_STOCK"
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

Latest Actual Demand Date =
CALCULATE ( MAX ( FactDemand[order_date] ), REMOVEFILTERS ( DimDate ) )

Latest Forecast Run =
CALCULATE (
    MAX ( FactForecast[forecast_run_date] ),
    REMOVEFILTERS ( DimDate ),
    REMOVEFILTERS ( FactForecast[forecast_run_date] )
)

Selected Forecast Horizon = SELECTEDVALUE ( FactForecast[horizon_days], 30 )

Forecast Demand =
VAR Horizon = [Selected Forecast Horizon]
VAR ForecastRun = [Latest Forecast Run]
RETURN
CALCULATE (
    SUM ( FactForecast[predicted_demand] ),
    REMOVEFILTERS ( FactForecast[horizon_days], FactForecast[forecast_run_date] ),
    FactForecast[horizon_days] = Horizon,
    FactForecast[forecast_run_date] = ForecastRun
)

7-Day Forecast Demand =
CALCULATE (
    [Forecast Demand],
    REMOVEFILTERS ( FactForecast[horizon_days] ),
    FactForecast[horizon_days] = 7
)

14-Day Forecast Demand =
CALCULATE (
    [Forecast Demand],
    REMOVEFILTERS ( FactForecast[horizon_days] ),
    FactForecast[horizon_days] = 14
)

30-Day Forecast Demand =
CALCULATE (
    [Forecast Demand],
    REMOVEFILTERS ( FactForecast[horizon_days] ),
    FactForecast[horizon_days] = 30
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
VAR ForecastRun = [Latest Forecast Run]
VAR ActualThroughDate = [Latest Actual Demand Date]
VAR ForecastGrain =
    FILTER (
        CALCULATETABLE (
            SUMMARIZE ( FactForecast, FactForecast[product_id], FactForecast[forecast_date] ),
            REMOVEFILTERS ( FactForecast[horizon_days], FactForecast[forecast_run_date] ),
            FactForecast[horizon_days] = Horizon,
            FactForecast[forecast_run_date] = ForecastRun
        ),
        FactForecast[forecast_date] <= ActualThroughDate
    )
RETURN
AVERAGEX (
    ForecastGrain,
    ABS ( [Forecast Demand] - COALESCE ( [Actual Demand for Forecast], 0 ) )
)

Forecast RMSE =
VAR Horizon = [Selected Forecast Horizon]
VAR ForecastRun = [Latest Forecast Run]
VAR ActualThroughDate = [Latest Actual Demand Date]
VAR ForecastGrain =
    FILTER (
        CALCULATETABLE (
            SUMMARIZE ( FactForecast, FactForecast[product_id], FactForecast[forecast_date] ),
            REMOVEFILTERS ( FactForecast[horizon_days], FactForecast[forecast_run_date] ),
            FactForecast[horizon_days] = Horizon,
            FactForecast[forecast_run_date] = ForecastRun
        ),
        FactForecast[forecast_date] <= ActualThroughDate
    )
RETURN
SQRT (
    AVERAGEX (
        ForecastGrain,
        VAR ErrorValue = [Forecast Demand] - COALESCE ( [Actual Demand for Forecast], 0 )
        RETURN ErrorValue * ErrorValue
    )
)

Forecast WAPE =
VAR Horizon = [Selected Forecast Horizon]
VAR ForecastRun = [Latest Forecast Run]
VAR ActualThroughDate = [Latest Actual Demand Date]
VAR ForecastGrain =
    FILTER (
        CALCULATETABLE (
            SUMMARIZE ( FactForecast, FactForecast[product_id], FactForecast[forecast_date] ),
            REMOVEFILTERS ( FactForecast[horizon_days], FactForecast[forecast_run_date] ),
            FactForecast[horizon_days] = Horizon,
            FactForecast[forecast_run_date] = ForecastRun
        ),
        FactForecast[forecast_date] <= ActualThroughDate
    )
RETURN
DIVIDE (
    SUMX (
        ForecastGrain,
        ABS ( [Forecast Demand] - COALESCE ( [Actual Demand for Forecast], 0 ) )
    ),
    SUMX ( ForecastGrain, COALESCE ( [Actual Demand for Forecast], 0 ) )
)

Forecast Bias Percent =
VAR Horizon = [Selected Forecast Horizon]
VAR ForecastRun = [Latest Forecast Run]
VAR ActualThroughDate = [Latest Actual Demand Date]
VAR ForecastGrain =
    FILTER (
        CALCULATETABLE (
            SUMMARIZE ( FactForecast, FactForecast[product_id], FactForecast[forecast_date] ),
            REMOVEFILTERS ( FactForecast[horizon_days], FactForecast[forecast_run_date] ),
            FactForecast[horizon_days] = Horizon,
            FactForecast[forecast_run_date] = ForecastRun
        ),
        FactForecast[forecast_date] <= ActualThroughDate
    )
RETURN
DIVIDE (
    SUMX (
        ForecastGrain,
        [Forecast Demand] - COALESCE ( [Actual Demand for Forecast], 0 )
    ),
    SUMX ( ForecastGrain, COALESCE ( [Actual Demand for Forecast], 0 ) )
)

Forecast Accuracy = MAX ( 1 - [Forecast WAPE], 0 )

Recommended Reorder Units = SUM ( FactReplenishment[recommended_reorder_quantity] )

Recommended Order Value = SUM ( FactReplenishment[recommended_order_value] )

Products Requiring Order =
CALCULATE (
    DISTINCTCOUNT ( FactReplenishment[product_id] ),
    FactReplenishment[replenishment_action] = "ORDER_NOW"
)

Total Purchase Orders = DISTINCTCOUNT ( FactShipment[shipment_id] )

Purchase Order Units = SUM ( FactShipment[quantity] )

Delivered Purchase Orders =
CALCULATE ( [Total Purchase Orders], NOT ISBLANK ( FactShipment[arrival_date] ) )

Open Purchase Orders =
CALCULATE ( [Total Purchase Orders], ISBLANK ( FactShipment[arrival_date] ) )

Latest Shipment As-Of Date =
CALCULATE ( MAX ( FactInventory[snapshot_date] ), REMOVEFILTERS ( DimDate ) )

On-Time Deliveries =
CALCULATE (
    [Total Purchase Orders],
    FILTER (
        FactShipment,
        NOT ISBLANK ( FactShipment[arrival_date] )
            && FactShipment[arrival_date] <= FactShipment[expected_date]
    )
)

Supplier On-Time Rate = DIVIDE ( [On-Time Deliveries], [Delivered Purchase Orders] )

Delayed Shipments =
VAR AsOfDate = [Latest Shipment As-Of Date]
RETURN
CALCULATE (
    [Total Purchase Orders],
    FILTER (
        FactShipment,
        ( NOT ISBLANK ( FactShipment[arrival_date] )
            && FactShipment[arrival_date] > FactShipment[expected_date] )
            || ( ISBLANK ( FactShipment[arrival_date] )
                && FactShipment[expected_date] < AsOfDate )
            || FactShipment[status] = "delayed"
    )
)

Open Overdue Purchase Orders =
VAR AsOfDate = [Latest Shipment As-Of Date]
RETURN
CALCULATE (
    [Total Purchase Orders],
    FILTER (
        FactShipment,
        ISBLANK ( FactShipment[arrival_date] )
            && FactShipment[expected_date] < AsOfDate
    )
)

Average Supplier Lead Time Days = AVERAGE ( FactShipment[Actual Lead Time Days] )

Average Delivery Variance Days = AVERAGE ( FactShipment[Delivery Variance Days] )

Average Delay Days =
VAR AsOfDate = [Latest Shipment As-Of Date]
RETURN
AVERAGEX (
    FILTER (
        FactShipment,
        ( NOT ISBLANK ( FactShipment[arrival_date] )
            && FactShipment[arrival_date] > FactShipment[expected_date] )
            || ( ISBLANK ( FactShipment[arrival_date] )
                && FactShipment[expected_date] < AsOfDate )
            || FactShipment[status] = "delayed"
    ),
    MAX (
        DATEDIFF (
            FactShipment[expected_date],
            COALESCE ( FactShipment[arrival_date], AsOfDate ),
            DAY
        ),
        0
    )
)
```

Format sales, profit, inventory value, and order value as currency. Format margin, WAPE, bias, accuracy, reliability, and on-time delivery as percentages. Use whole numbers for unit and product counts and one decimal place for delivery variance and turnover.
