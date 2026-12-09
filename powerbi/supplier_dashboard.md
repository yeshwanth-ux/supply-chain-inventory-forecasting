# Supplier Overview Dashboard

Create a 1280 × 720 page named `Supplier Overview`, import `inventory_theme.json`, and use `supplier_dashboard.json` as the authoritative visual contract.

Add dropdown slicers for supplier, country, and purchase-order status plus a between-style order-date slicer. The date slicer filters shipments through the active `order_date` relationship; expected- and arrival-date relationships stay inactive.

The page contains five KPI cards, a supplier lead-time ranking, purchase-order status breakdown, supplier performance matrix, and delayed-shipment detail table. Each `shipment_id` counts as one inbound purchase-order line because the source has no PO header. Actual lead time is arrival minus order date. A delay is a late delivery, an open overdue line as of the latest inventory snapshot, or an explicitly delayed status—matching Day 14.

Validate that all slicers update every visual, open shipments are excluded from the on-time denominator, open overdue rows remain visible with blank arrival dates, and totals reconcile to unique shipment IDs.
