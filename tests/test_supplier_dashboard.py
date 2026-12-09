"""Static validation for the Power BI supplier dashboard contract."""
import json
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
POWERBI = ROOT / "powerbi"

class SupplierDashboardTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dashboard = json.loads((POWERBI / "supplier_dashboard.json").read_text(encoding="utf-8"))["page"]
        cls.measures = (POWERBI / "dax_measures.md").read_text(encoding="utf-8")
        cls.calculated = (POWERBI / "calculated_objects.dax").read_text(encoding="utf-8")

    def test_page_filters_and_visuals_fit_canvas(self):
        self.assertEqual(self.dashboard["name"], "Supplier Overview")
        self.assertEqual((self.dashboard["width"], self.dashboard["height"]), (1280, 720))
        self.assertEqual({x["field"] for x in self.dashboard["filters"]}, {"DimSupplier[supplier_name]", "DimSupplier[country]", "FactShipment[status]", "DimDate[Date]"})
        self.assertTrue(next(x for x in self.dashboard["filters"] if x["label"] == "Supplier")["search"])
        for item in [*self.dashboard["filters"], *self.dashboard["visuals"]]:
            self.assertGreaterEqual(item["x"], 0); self.assertGreaterEqual(item["y"], 0)
            self.assertLessEqual(item["x"] + item["width"], 1280); self.assertLessEqual(item["y"] + item["height"], 720)

    def test_required_visuals_exist(self):
        visuals = {x["id"]: x for x in self.dashboard["visuals"]}
        self.assertEqual(set(visuals), {"total_purchase_orders", "on_time_delivery_rate", "average_lead_time", "delayed_shipments", "open_purchase_orders", "lead_time_by_supplier", "purchase_order_status", "supplier_performance", "delayed_shipment_detail"})
        self.assertEqual(visuals["purchase_order_status"]["legend"], "FactShipment[status]")
        self.assertIn("Supplier On-Time Rate", visuals["supplier_performance"]["values"])
        self.assertIn("FactShipment[Delivery Variance Days]", visuals["delayed_shipment_detail"]["columns"])

    def test_measures_match_supplier_analysis_rules(self):
        for name in ("Total Purchase Orders", "Delivered Purchase Orders", "Open Purchase Orders", "Supplier On-Time Rate", "Delayed Shipments", "Open Overdue Purchase Orders", "Average Supplier Lead Time Days"):
            self.assertIn(f"{name} =", self.measures)
        self.assertIn("FactShipment[arrival_date] > FactShipment[expected_date]", self.measures)
        self.assertIn("FactShipment[expected_date] < AsOfDate", self.measures)
        self.assertIn('FactShipment[status] = "delayed"', self.measures)
        self.assertIn("FactShipment[Actual Lead Time Days]", self.calculated)

    def test_preview_is_valid_svg(self):
        root = ET.parse(POWERBI / "supplier_dashboard_preview.svg").getroot()
        self.assertTrue(root.tag.endswith("svg")); self.assertEqual(root.attrib["viewBox"], "0 0 1280 720")

if __name__ == "__main__":
    unittest.main()
