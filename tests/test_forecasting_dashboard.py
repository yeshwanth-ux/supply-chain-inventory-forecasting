"""Static validation for the Power BI forecasting dashboard contract."""

import json
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
POWERBI = ROOT / "powerbi"


class ForecastingDashboardTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.dashboard = json.loads(
            (POWERBI / "forecasting_dashboard.json").read_text(encoding="utf-8")
        )["page"]
        cls.measures = (POWERBI / "dax_measures.md").read_text(encoding="utf-8")

    def test_page_filters_and_visuals_fit_the_canvas(self) -> None:
        self.assertEqual(self.dashboard["name"], "Forecasting Overview")
        self.assertEqual((self.dashboard["width"], self.dashboard["height"]), (1280, 720))
        fields = {item["field"] for item in self.dashboard["filters"]}
        self.assertEqual(
            fields,
            {
                "DimProduct[product_name]", "DimProduct[category]",
                "FactForecast[model_name]", "DimDate[Date]",
            },
        )
        product_filter = next(
            item for item in self.dashboard["filters"]
            if item["field"] == "DimProduct[product_name]"
        )
        self.assertTrue(product_filter["search"])
        for item in [*self.dashboard["filters"], *self.dashboard["visuals"]]:
            self.assertGreaterEqual(item["x"], 0)
            self.assertGreaterEqual(item["y"], 0)
            self.assertLessEqual(item["x"] + item["width"], self.dashboard["width"])
            self.assertLessEqual(item["y"] + item["height"], self.dashboard["height"])

    def test_actual_forecast_accuracy_and_horizon_visuals_exist(self) -> None:
        visuals = {visual["id"]: visual for visual in self.dashboard["visuals"]}
        self.assertEqual(
            set(visuals),
            {
                "latest_forecast_run", "forecast_mae", "forecast_rmse",
                "forecast_wape", "forecast_accuracy", "actual_vs_forecast",
                "product_accuracy", "forecast_7_day", "forecast_14_day",
                "forecast_30_day",
            },
        )
        self.assertEqual(
            visuals["actual_vs_forecast"]["values"], ["Total Demand", "Forecast Demand"]
        )
        for days in (7, 14, 30):
            visual = visuals[f"forecast_{days}_day"]
            self.assertEqual(visual["values"], [f"{days}-Day Forecast Demand"])
            self.assertEqual(visual["visualFilter"], f"FactForecast[horizon_days] = {days}")

    def test_measures_select_latest_run_and_exclude_future_accuracy(self) -> None:
        for measure in (
            "Latest Actual Demand Date", "Latest Forecast Run", "Forecast Demand",
            "7-Day Forecast Demand", "14-Day Forecast Demand", "30-Day Forecast Demand",
            "Forecast MAE", "Forecast RMSE", "Forecast WAPE",
            "Forecast Bias Percent", "Forecast Accuracy",
        ):
            self.assertIn(f"{measure} =", self.measures)
        self.assertGreaterEqual(
            self.measures.count("FactForecast[forecast_run_date] = ForecastRun"), 4
        )
        self.assertGreaterEqual(
            self.measures.count("FactForecast[forecast_date] <= ActualThroughDate"), 4
        )
        self.assertIn("COALESCE ( [Actual Demand for Forecast], 0 )", self.measures)
        self.assertIn("MAX ( 1 - [Forecast WAPE], 0 )", self.measures)

    def test_product_accuracy_matrix_has_required_metrics(self) -> None:
        matrix = next(
            visual for visual in self.dashboard["visuals"]
            if visual["id"] == "product_accuracy"
        )
        self.assertEqual(matrix["rows"], ["DimProduct[product_name]"])
        self.assertEqual(
            matrix["values"],
            [
                "Forecast MAE", "Forecast RMSE", "Forecast WAPE",
                "Forecast Bias Percent", "Forecast Accuracy",
            ],
        )
        self.assertIn("Forecast Accuracy", matrix["conditionalFormatting"])
        self.assertIn("Product, category, model, and date slicers", self.dashboard["interactions"])

    def test_preview_is_valid_svg(self) -> None:
        preview = ET.parse(POWERBI / "forecasting_dashboard_preview.svg").getroot()
        self.assertTrue(preview.tag.endswith("svg"))
        self.assertEqual(preview.attrib["viewBox"], "0 0 1280 720")


if __name__ == "__main__":
    unittest.main()
