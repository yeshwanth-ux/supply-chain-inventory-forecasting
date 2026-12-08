# Day 21 Forecasting Dashboard

## Dashboard scope

The `Forecasting Overview` page compares actual and forecast demand, separates the 7-day, 14-day, and 30-day prediction horizons, presents model-accuracy metrics, and supports product-level analysis. Product, category, model, and date slicers filter every visual.

## Visual design

- KPI cards: latest forecast run, MAE, RMSE, WAPE, and forecast accuracy.
- Main line chart: actual demand and selected-horizon forecast demand by date.
- Product matrix: MAE, RMSE, WAPE, forecast bias, and accuracy with conditional formatting.
- Horizon charts: independent 7-day, 14-day, and 30-day demand predictions.

## Calculation controls

All forecast totals select the latest forecast run and one horizon, preventing duplication across retained runs and overlapping horizon records. The model slicer prevents predictions from different estimators from being combined.

Accuracy measures include only forecast dates on or before the latest actual-demand date. Dates without historical order lines are evaluated as zero demand, while future dates are excluded until actual observations become available. Forecast accuracy equals one minus WAPE and is floored at zero.

## Deliverables and validation

The repository contains a machine-readable dashboard contract, detailed build instructions, updated DAX measures, an SVG and PNG preview, and automated tests. Tests validate page bounds, product filtering, required visuals, explicit horizon filters, latest-run protection, future-date exclusion, accuracy fields, interactions, and preview structure.

Power BI Desktop is not installed on the development workstation, so a `.pbix` file and live Power BI interactions could not be generated or executed there.
