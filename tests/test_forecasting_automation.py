"""Tests for recursive forecasts, storage, and automated replenishment."""

import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np
import pandas as pd

from src.analysis.common import load_clean_datasets
from src.data.generate_synthetic import generate_datasets
from src.features.feature_engineering import MODEL_FEATURES
from src.forecasting.automation import (
    build_forecast_replenishment,
    expand_forecast_horizons,
    generate_recursive_forecast,
    run_forecasting_automation,
    store_forecasts_postgres,
)
from src.forecasting.prepare import build_daily_demand


class ConstantEstimator:
    def __init__(self, value: float = 4.0) -> None:
        self.value = value

    def predict(self, features: pd.DataFrame) -> np.ndarray:
        return np.full(len(features), self.value, dtype=float)


def model_bundle(value: float = 4.0) -> dict:
    return {
        "model_name": "test_model",
        "estimator": ConstantEstimator(value),
        "feature_columns": list(MODEL_FEATURES),
        "prediction_floor": 0.0,
    }


class FakeConnection:
    def __init__(self) -> None:
        self.calls = []

    def execute(self, statement, records=None):
        self.calls.append((str(statement), records))


class FakeTransaction:
    def __init__(self, connection: FakeConnection) -> None:
        self.connection = connection

    def __enter__(self) -> FakeConnection:
        return self.connection

    def __exit__(self, *_args) -> None:
        return None


class FakeEngine:
    def __init__(self) -> None:
        self.connection = FakeConnection()

    def begin(self) -> FakeTransaction:
        return FakeTransaction(self.connection)


class ForecastingAutomationTests(unittest.TestCase):
    def setUp(self) -> None:
        dates = pd.date_range("2025-01-01", periods=45, freq="D")
        self.daily = pd.DataFrame(
            [
                {"product_id": product, "date": date, "demand": day % 7 + 1}
                for product in ("P001", "P002")
                for day, date in enumerate(dates)
            ]
        )

    def test_recursive_forecast_generates_complete_nonnegative_path(self) -> None:
        forecast = generate_recursive_forecast(self.daily, model_bundle(3.5), 30)
        self.assertEqual(len(forecast), 60)
        self.assertEqual(forecast["forecast_date"].nunique(), 30)
        self.assertEqual(set(forecast["product_id"]), {"P001", "P002"})
        self.assertTrue((forecast["predicted_demand"] == 3.5).all())
        self.assertEqual(forecast["forecast_day"].min(), 1)
        self.assertEqual(forecast["forecast_day"].max(), 30)

    def test_horizon_expansion_uses_one_consistent_forecast_path(self) -> None:
        forecast = generate_recursive_forecast(self.daily, model_bundle(), 30)
        expanded = expand_forecast_horizons(forecast)
        self.assertEqual(len(expanded), 2 * (7 + 14 + 30))
        self.assertEqual(set(expanded["horizon_days"]), {7, 14, 30})
        day_one = expanded.loc[expanded["forecast_day"] == 1]
        self.assertEqual(day_one.groupby("product_id")["predicted_demand"].nunique().max(), 1)

    def test_postgres_storage_executes_create_and_upsert(self) -> None:
        forecast = expand_forecast_horizons(
            generate_recursive_forecast(self.daily, model_bundle(), 7), horizons=(7,)
        )
        engine = FakeEngine()
        fake_sqlalchemy = types.SimpleNamespace(text=lambda value: value)
        with patch.dict(sys.modules, {"sqlalchemy": fake_sqlalchemy}):
            rows = store_forecasts_postgres(forecast, engine)
        self.assertEqual(rows, len(forecast))
        self.assertEqual(len(engine.connection.calls), 2)
        self.assertIn("CREATE TABLE IF NOT EXISTS", engine.connection.calls[0][0])
        self.assertIn("ON CONFLICT", engine.connection.calls[1][0])
        self.assertEqual(len(engine.connection.calls[1][1]), len(forecast))

    def test_forecast_drives_replenishment_for_every_product(self) -> None:
        with tempfile.TemporaryDirectory() as source:
            generate_datasets(source, seed=21)
            frames = load_clean_datasets(source)
            daily = build_daily_demand(frames)
            forecast = generate_recursive_forecast(daily, model_bundle(8.0), 30)
            recommendations, summary = build_forecast_replenishment(frames, forecast)
        self.assertEqual(len(recommendations), len(frames["products"]))
        self.assertTrue((recommendations["forecast_average_daily_demand"] == 8.0).all())
        self.assertTrue((recommendations["reorder_point"] >= recommendations["safety_stock"]).all())
        needs_action = recommendations["replenishment_action"] != "NO_ORDER"
        self.assertTrue(recommendations.loc[needs_action, "recommended_order_date"].notna().all())
        self.assertTrue(recommendations.loc[~needs_action, "recommended_order_date"].isna().all())
        self.assertEqual(summary["forecast_days"], 30)

    def test_complete_workflow_writes_all_horizon_outputs(self) -> None:
        with tempfile.TemporaryDirectory() as source, tempfile.TemporaryDirectory() as target:
            generate_datasets(source, seed=9)
            root = Path(target)
            with patch(
                "src.forecasting.automation.load_model_bundle",
                return_value=model_bundle(5.0),
            ):
                summary = run_forecasting_automation(
                    source,
                    root / "unused.joblib",
                    root / "outputs",
                    root / "day16.md",
                )
            self.assertEqual(summary["product_count"], 30)
            self.assertEqual(summary["forecast_rows"], 900)
            self.assertEqual(summary["forecast_horizon_rows"], 1530)
            for filename in (
                "forecast_7_day.csv",
                "forecast_14_day.csv",
                "forecast_30_day.csv",
                "forecast_horizons.csv",
                "forecast_replenishment_recommendations.csv",
                "automation_summary.json",
            ):
                self.assertTrue((root / "outputs" / filename).is_file())
            self.assertTrue((root / "day16.md").is_file())


if __name__ == "__main__":
    unittest.main()
