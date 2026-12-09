"""Static validation for the Power BI semantic model artifacts."""

import json
import re
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
POWERBI = ROOT / "powerbi"


class PowerBIModelTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.model = json.loads((POWERBI / "model.json").read_text(encoding="utf-8"))
        cls.table_names = {table["name"] for table in cls.model["tables"]}

    def test_required_dimensions_and_facts_exist(self) -> None:
        required = {
            "DimDate", "DimProduct", "DimSupplier", "DimWarehouse", "FactDemand",
            "FactSales", "FactInventory", "FactForecast", "FactReplenishment",
            "FactShipment", "SupplierPerformance",
        }
        self.assertEqual(self.table_names, required)
        self.assertEqual(self.model["storageMode"], "Import")
        for table in self.model["tables"]:
            self.assertTrue(table["key"])
            self.assertTrue(table["grain"])

    def test_relationships_reference_known_tables_and_use_single_direction(self) -> None:
        for relationship in self.model["relationships"]:
            self.assertIn(relationship["fromTable"], self.table_names)
            self.assertIn(relationship["toTable"], self.table_names)
            self.assertEqual(relationship["crossFilter"], "single")
            self.assertIn(relationship["cardinality"], {"one-to-many", "one-to-one"})
        run_date = [
            item for item in self.model["relationships"]
            if item["toTable"] == "FactForecast"
            and item["toColumn"] == "forecast_run_date"
        ]
        self.assertEqual(len(run_date), 1)
        self.assertFalse(run_date[0]["active"])

    def test_active_relationship_graph_has_no_directed_cycle(self) -> None:
        graph = {name: [] for name in self.table_names}
        for relationship in self.model["relationships"]:
            if relationship["active"]:
                graph[relationship["fromTable"]].append(relationship["toTable"])
        visiting, visited = set(), set()

        def visit(table: str) -> None:
            if table in visiting:
                self.fail(f"Active relationship cycle found at {table}")
            if table in visited:
                return
            visiting.add(table)
            for child in graph[table]:
                visit(child)
            visiting.remove(table)
            visited.add(table)

        for table in graph:
            visit(table)

    def test_power_queries_cover_both_databases_without_credentials(self) -> None:
        postgres = (POWERBI / "power_query" / "PostgreSQL.pq").read_text(encoding="utf-8")
        sqlserver = (POWERBI / "power_query" / "SQLServer.pq").read_text(encoding="utf-8")
        for query in (
            "DimProduct", "DimSupplier", "DimWarehouse", "FactDemand", "FactSales",
            "FactInventory", "FactForecast", "FactReplenishment",
            "FactShipment",
        ):
            self.assertIn(f"shared {query} =", postgres)
        self.assertIn("PostgreSQL.Database", postgres)
        self.assertIn("shared SupplierPerformance =", sqlserver)
        self.assertIn("Sql.Database", sqlserver)
        self.assertIn("analytics.supplier_performance", sqlserver)
        combined = (postgres + sqlserver).lower()
        self.assertNotRegex(combined, r"password\s*=")
        self.assertNotIn("replace_me", combined)

    def test_calculated_columns_and_forecast_safe_measures_exist(self) -> None:
        calculated = (POWERBI / "calculated_objects.dax").read_text(encoding="utf-8")
        measures = (POWERBI / "dax_measures.md").read_text(encoding="utf-8")
        for expression in (
            "DimDate =", "DimProduct[Unit Margin]", "FactSales[Unit Revenue]",
            "FactInventory[Available Quantity]", "FactInventory[Inventory Status]",
            "FactShipment[Actual Lead Time Days]",
        ):
            self.assertIn(expression, calculated)
        for measure in (
            "Total Sales", "Total Demand", "Available Stock", "Inventory Turnover",
            "Forecast MAE", "Forecast WAPE", "Forecast Bias Percent",
            "Recommended Reorder Units", "Supplier On-Time Rate",
            "Total Purchase Orders", "Average Supplier Lead Time Days",
        ):
            self.assertRegex(measures, rf"(?m)^\s*{re.escape(measure)}\s*=")
        self.assertIn("SELECTEDVALUE ( FactForecast[horizon_days], 30 )", measures)
        self.assertIn("FactForecast[horizon_days] = Horizon", measures)
        self.assertIn("FactForecast[forecast_run_date] = ForecastRun", measures)


if __name__ == "__main__":
    unittest.main()
