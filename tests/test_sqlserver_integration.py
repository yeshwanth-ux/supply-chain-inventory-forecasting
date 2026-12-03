"""Tests for PostgreSQL-to-SQL Server analytical integration."""

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import pandas as pd

from src.database.sqlserver_integration import (
    DATASETS,
    compare_dataset,
    run_sqlserver_integration,
)


class FakeResult:
    def scalar_one(self) -> int:
        return 1


class FakeConnection:
    def __init__(self, engine) -> None:
        self.engine = engine

    def execute(self, statement, records=None):
        self.engine.calls.append((str(statement), records))
        return FakeResult()

    def __enter__(self):
        return self

    def __exit__(self, *_args) -> None:
        return None


class FakeEngine:
    def __init__(self, name: str) -> None:
        self.name = name
        self.calls = []

    def connect(self) -> FakeConnection:
        return FakeConnection(self)

    def begin(self) -> FakeConnection:
        return FakeConnection(self)


def sample_frames() -> dict[str, pd.DataFrame]:
    return {
        "product_performance": pd.DataFrame(
            [{
                "product_id": "P001", "sku": "SKU-1", "product_name": "Widget",
                "category": "Parts", "sales_order_count": 2, "net_units_sold": 8,
                "total_sales": 96.0, "last_sale_date": pd.Timestamp("2025-12-31"),
                "available_quantity": 25, "recommended_reorder_quantity": 0,
                "stock_status": "IN_STOCK", "sales_rank": 1,
            }]
        ),
        "monthly_sales": pd.DataFrame(
            [{
                "sales_month": pd.Timestamp("2025-12-01"), "sales_order_count": 2,
                "net_units_sold": 8, "total_sales": 96.0,
            }]
        ),
        "supplier_performance": pd.DataFrame(
            [{
                "supplier_id": "S001", "supplier_name": "Supplier One",
                "shipment_count": 3, "delivered_shipments": 2, "delayed_shipments": 1,
                "on_time_delivery_rate": 50.0, "average_delivery_variance_days": 1.5,
            }]
        ),
    }


class SqlServerIntegrationTests(unittest.TestCase):
    def test_dataset_contracts_define_keys_and_required_columns(self) -> None:
        self.assertEqual(
            set(DATASETS), {"product_performance", "monthly_sales", "supplier_performance"}
        )
        for contract in DATASETS.values():
            self.assertTrue(set(contract["key"]).issubset(contract["columns"]))
            self.assertTrue(contract["target"].startswith("analytics."))

    def test_frame_comparison_accepts_database_type_differences(self) -> None:
        frames = sample_frames()
        target = frames["monthly_sales"].copy()
        target["sales_month"] = target["sales_month"].dt.date
        target["total_sales"] = target["total_sales"].map(lambda value: f"{value:.2f}")
        compare_dataset(frames["monthly_sales"], target, DATASETS["monthly_sales"])

    def test_frame_comparison_rejects_changed_values(self) -> None:
        frames = sample_frames()
        target = frames["product_performance"].copy()
        target.loc[0, "total_sales"] = 99.0
        with self.assertRaisesRegex(ValueError, "Validation failed"):
            compare_dataset(
                frames["product_performance"], target, DATASETS["product_performance"]
            )

    def test_complete_transfer_checks_connections_loads_and_validates(self) -> None:
        frames = sample_frames()
        postgres = FakeEngine("postgres")
        sqlserver = FakeEngine("sqlserver")

        def read_sql(statement, connection):
            sql = str(statement)
            for name, contract in DATASETS.items():
                if contract["source"].split()[-1] in sql or contract["target"] in sql:
                    return frames[name].copy()
            raise AssertionError(f"Unexpected query: {sql}")

        with tempfile.TemporaryDirectory() as target, patch(
            "src.database.sqlserver_integration.pd.read_sql_query", side_effect=read_sql
        ):
            report = Path(target) / "day18.md"
            result = run_sqlserver_integration(report, postgres, sqlserver)
            report_written = report.is_file()

        self.assertEqual(result["connections"]["postgres"], "successful")
        self.assertEqual(result["connections"]["sqlserver"], "successful")
        self.assertTrue(all(value == 1 for value in result["loaded_rows"].values()))
        self.assertTrue(all(
            item["status"] == "matched" for item in result["validation"].values()
        ))
        self.assertTrue(report_written)
        statements = "\n".join(call[0] for call in sqlserver.calls)
        self.assertIn("CREATE TABLE analytics.product_performance", statements)
        self.assertIn("DELETE FROM analytics.monthly_sales", statements)
        self.assertIn("INSERT INTO analytics.supplier_performance", statements)

    def test_sqlserver_schema_defines_analytical_tables(self) -> None:
        schema = (
            Path(__file__).resolve().parents[1] / "sql" / "schema" / "sqlserver.sql"
        ).read_text(encoding="utf-8")
        self.assertIn("CREATE SCHEMA analytics", schema)
        for table in DATASETS:
            self.assertIn(f"analytics.{table}", schema)


if __name__ == "__main__":
    unittest.main()
