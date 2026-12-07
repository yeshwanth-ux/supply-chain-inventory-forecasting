"""Static validation for the Power BI inventory dashboard contract."""

import json
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
POWERBI = ROOT / "powerbi"


class InventoryDashboardTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.dashboard = json.loads(
            (POWERBI / "inventory_dashboard.json").read_text(encoding="utf-8")
        )["page"]
        cls.measures = (POWERBI / "dax_measures.md").read_text(encoding="utf-8")

    def test_page_has_required_filters_and_fits_canvas(self) -> None:
        self.assertEqual(self.dashboard["name"], "Inventory Overview")
        self.assertEqual((self.dashboard["width"], self.dashboard["height"]), (1280, 720))
        fields = {item["field"] for item in self.dashboard["filters"]}
        self.assertEqual(
            fields,
            {"DimProduct[product_name]", "DimProduct[category]", "DimDate[Date]"},
        )
        for item in [*self.dashboard["filters"], *self.dashboard["visuals"]]:
            self.assertGreaterEqual(item["x"], 0)
            self.assertGreaterEqual(item["y"], 0)
            self.assertLessEqual(item["x"] + item["width"], self.dashboard["width"])
            self.assertLessEqual(item["y"] + item["height"], self.dashboard["height"])

    def test_dashboard_contains_required_inventory_visuals(self) -> None:
        visuals = {visual["id"]: visual for visual in self.dashboard["visuals"]}
        required = {
            "available_stock", "reserved_stock", "low_stock", "excess_stock",
            "inventory_turnover", "stock_by_category", "attention_by_category",
            "stock_trend", "product_inventory_detail",
        }
        self.assertEqual(set(visuals), required)
        self.assertEqual(visuals["available_stock"]["measure"], "Available Stock")
        self.assertEqual(visuals["reserved_stock"]["measure"], "Reserved Stock")
        self.assertIn("Low Stock Products", visuals["attention_by_category"]["values"])
        self.assertIn("Excess Stock Products", visuals["attention_by_category"]["values"])
        self.assertIn("Inventory Status", visuals["product_inventory_detail"]["values"])

    def test_stock_and_turnover_measures_use_latest_snapshot_and_excess_definition(self) -> None:
        for measure in (
            "On-Hand Stock", "Reserved Stock", "Available Stock", "Reorder Point",
            "Safety Stock", "Low Stock Products", "Excess Stock Products",
            "Excess Units", "Inventory Turnover", "Inventory Status",
        ):
            self.assertIn(f"{measure} =", self.measures)
        self.assertGreaterEqual(self.measures.count("VAR LatestDate = [Latest Inventory Date]"), 5)
        self.assertIn("[Average Daily Demand] * 180", self.measures)
        self.assertIn("[Reorder Point] + [Safety Stock]", self.measures)
        self.assertIn("[Cost of Goods Sold], [Average Inventory Value]", self.measures)

    def test_theme_and_preview_are_valid_files(self) -> None:
        theme = json.loads((POWERBI / "inventory_theme.json").read_text(encoding="utf-8"))
        self.assertEqual(theme["name"], "Supply Chain Inventory")
        self.assertIn("#F59E0B", theme["dataColors"])
        self.assertIn("#8B5CF6", theme["dataColors"])
        preview = ET.parse(POWERBI / "inventory_dashboard_preview.svg").getroot()
        self.assertTrue(preview.tag.endswith("svg"))
        self.assertEqual(preview.attrib["viewBox"], "0 0 1280 720")

    def test_status_conditional_formatting_covers_all_states(self) -> None:
        matrix = next(
            visual for visual in self.dashboard["visuals"]
            if visual["id"] == "product_inventory_detail"
        )
        states = matrix["conditionalFormatting"]["Inventory Status"]
        self.assertEqual(
            set(states), {"OUT_OF_STOCK", "LOW_STOCK", "EXCESS_STOCK", "IN_STOCK"}
        )
        self.assertIn("All slicers filter every visual", self.dashboard["interactions"])


if __name__ == "__main__":
    unittest.main()
