# Inventory Overview Dashboard

## Page setup

Create a 1280 × 720 page named `Inventory Overview` and import `inventory_theme.json`. Use `inventory_dashboard.json` as the authoritative layout and field-binding contract.

The top row contains dropdown slicers for product and category and a between-style date slicer. Configure all three slicers to filter every data visual. Chart selections should cross-filter other charts and the detail matrix, while chart selections must not filter the slicers.

## Visuals

1. Five KPI cards show available stock, reserved stock, low-stock products, excess-stock products, and inventory turnover.
2. A stacked column chart compares on-hand and reserved stock by product category.
3. A clustered bar chart highlights low-stock and excess-stock product counts by category.
4. A line chart displays available and reserved stock across inventory snapshot dates.
5. A product matrix lists on-hand, reserved, available, reorder point, safety stock, turnover, excess units, and status. Apply status colors from the dashboard contract.

## Definitions

All stock cards and product flags use the latest inventory date in the current date-filter context. Low stock means aggregated available stock is positive and at or below the aggregated reorder point. Out of stock means available stock is zero or negative.

Excess inventory follows the Day 7 business definition. A product is excess only when available stock is greater than both reorder point plus safety stock and 180 days of average demand cover. Turnover equals cost of goods sold divided by average inventory value across the selected snapshot dates.

## Build checks

- Confirm product and category slicers reduce all KPI, chart, and matrix values.
- Confirm the date slicer changes the latest snapshot used by stock measures.
- Confirm `On-Hand Stock - Reserved Stock = Available Stock` for the total and sampled products.
- Confirm low-stock and excess-stock colors match the matrix status.
- Confirm products are not double counted across warehouses because product flags iterate distinct product IDs.
