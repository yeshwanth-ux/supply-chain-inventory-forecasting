# Day 20 Inventory Dashboard

## Dashboard scope

The `Inventory Overview` page provides a current inventory position, category comparisons, inventory-risk highlights, turnover, historical stock movement, and product-level detail. Product, category, and date slicers filter every data visual.

## Visual design

- KPI cards: available stock, reserved stock, low-stock products, excess-stock products, and inventory turnover.
- Stacked column chart: on-hand and reserved stock by category.
- Clustered bar chart: low-stock and excess-stock product counts by category.
- Line chart: available and reserved stock by inventory date.
- Detail matrix: product and category with on-hand, reserved, available, reorder point, safety stock, turnover, excess units, and inventory status.

Status formatting uses red for out of stock, amber for low stock, purple for excess stock, and green for in stock. All totals use the latest snapshot in the current date-filter context.

## Business rules

Available stock equals on-hand stock less reserved stock. Low stock means product-level available inventory is positive and at or below its reorder point. Excess stock follows the Day 7 rule: available inventory exceeds both reorder point plus safety stock and 180 days of average demand cover. Inventory turnover equals cost of goods sold divided by average inventory value across selected snapshot dates.

## Deliverables and validation

The repository contains a machine-readable dashboard contract, a Power BI theme, the DAX measures, detailed build instructions, and an SVG layout preview. Automated tests validate canvas bounds, required slicers and visuals, visual-to-measure bindings, latest-snapshot logic, excess-stock rules, status formatting, theme JSON, and preview XML.

Power BI Desktop is not installed on the development workstation, so a `.pbix` file and live visual interactions could not be created or executed there.
