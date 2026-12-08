# Forecasting Overview Dashboard

## Page setup

Create a 1280 × 720 page named `Forecasting Overview` and use `inventory_theme.json` for consistent report styling. The authoritative positions, field bindings, visual filters, and interactions are in `forecasting_dashboard.json`.

Add dropdown slicers for product, category, and model plus a between-style forecast-date slicer. Enable search on the product slicer. All slicers filter every visual; selecting a row in the product-accuracy matrix cross-filters the forecast charts.

## Visuals

1. KPI cards show the latest forecast run, MAE, RMSE, WAPE, and forecast accuracy.
2. The main line chart overlays actual demand and forecast demand by date.
3. A product matrix compares MAE, RMSE, WAPE, bias, and accuracy with conditional formatting.
4. Three line charts display the 7-day, 14-day, and 30-day demand predictions independently.

## Forecast safeguards

The database retains multiple daily forecast runs and repeats initial forecast dates across the 7-day, 14-day, and 30-day horizons. Dashboard measures therefore default to the latest forecast run and exactly one horizon. The three horizon charts use explicit horizon measures and visual filters.

Accuracy calculations include only dates on or before the latest actual-demand date. Future predictions do not count as zero actual demand. Historical dates with no order lines are treated as zero demand, matching the forecasting data-preparation logic.

## Build checks

- Confirm the main chart shows actual demand historically and forecast demand for the selected horizon.
- Confirm the three horizon charts contain at most 7, 14, and 30 dates per product and run.
- Confirm changing the product slicer updates every chart and accuracy metric.
- Confirm WAPE and accuracy are blank when no forecast dates have observed actuals.
- Confirm selecting a model never combines predictions from another model.
- Confirm the latest-run card matches the run used in all forecast totals.
