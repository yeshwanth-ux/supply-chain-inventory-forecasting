"""Automate recursive demand forecasts and forecast-driven replenishment."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from statistics import NormalDist
from typing import Any, Iterable

import numpy as np
import pandas as pd

from src.analysis.common import load_clean_datasets
from src.features.feature_engineering import MODEL_FEATURES, add_demand_features
from src.forecasting.prepare import build_daily_demand
from src.inventory.replenishment import calculate_replenishment_recommendations


FORECAST_HORIZONS = (7, 14, 30)


def load_model_bundle(model_path: Path | str) -> dict[str, Any]:
    """Load and validate the production model bundle saved by Day 12."""
    path = Path(model_path)
    if not path.is_file():
        raise FileNotFoundError(
            f"Forecast model not found: {path}. Run src.forecasting.forecast_evaluation first."
        )
    import joblib

    bundle = joblib.load(path)
    required = {"model_name", "estimator", "feature_columns", "prediction_floor"}
    if not isinstance(bundle, dict) or (missing := required - set(bundle)):
        raise ValueError(f"Model bundle is missing fields: {sorted(missing)}")
    if tuple(bundle["feature_columns"]) != tuple(MODEL_FEATURES):
        raise ValueError("Saved model features do not match the current feature contract")
    if not hasattr(bundle["estimator"], "predict"):
        raise ValueError("Saved estimator does not provide predict()")
    return bundle


def generate_recursive_forecast(
    daily_demand: pd.DataFrame,
    model_bundle: dict[str, Any],
    forecast_days: int = 30,
) -> pd.DataFrame:
    """Generate a multi-product forecast using prior predictions as future lags."""
    if forecast_days <= 0:
        raise ValueError("forecast_days must be positive")
    if tuple(model_bundle.get("feature_columns", ())) != tuple(MODEL_FEATURES):
        raise ValueError("Model bundle feature order does not match MODEL_FEATURES")
    history = daily_demand[["product_id", "date", "demand"]].copy()
    history["date"] = pd.to_datetime(history["date"], errors="raise")
    if history.duplicated(["product_id", "date"]).any():
        raise ValueError("Daily demand contains duplicate product/date rows")
    product_ids = sorted(history["product_id"].unique())
    if not product_ids:
        raise ValueError("Daily demand is empty")
    counts = history.groupby("product_id")["date"].nunique()
    if counts.min() < 30:
        raise ValueError("At least 30 historical days are required for every product")

    origin = pd.Timestamp(history["date"].max()).normalize()
    estimator = model_bundle["estimator"]
    prediction_floor = float(model_bundle.get("prediction_floor", 0.0))
    rows: list[pd.DataFrame] = []
    for step in range(1, forecast_days + 1):
        forecast_date = origin + pd.Timedelta(days=step)
        placeholders = pd.DataFrame(
            {"product_id": product_ids, "date": forecast_date, "demand": 0.0}
        )
        candidate = pd.concat([history, placeholders], ignore_index=True)
        featured = add_demand_features(candidate)
        scoring = featured.loc[featured["date"] == forecast_date].sort_values("product_id")
        if scoring[list(MODEL_FEATURES)].isna().any().any():
            raise ValueError("Insufficient history to calculate all model features")
        predicted = np.asarray(
            estimator.predict(scoring.loc[:, list(MODEL_FEATURES)]), dtype=float
        )
        predicted = np.maximum(predicted, prediction_floor)
        if not np.isfinite(predicted).all():
            raise ValueError("Model produced non-finite predictions")
        current = scoring[["product_id", "date"]].copy()
        current["demand"] = predicted
        history = pd.concat([history, current], ignore_index=True)
        output = current.rename(columns={"date": "forecast_date", "demand": "predicted_demand"})
        output["forecast_day"] = step
        rows.append(output)

    forecast = pd.concat(rows, ignore_index=True)
    forecast.insert(0, "forecast_run_date", origin)
    forecast.insert(1, "model_name", str(model_bundle["model_name"]))
    return forecast[
        [
            "forecast_run_date",
            "model_name",
            "product_id",
            "forecast_date",
            "forecast_day",
            "predicted_demand",
        ]
    ]


def expand_forecast_horizons(
    forecast: pd.DataFrame, horizons: Iterable[int] = FORECAST_HORIZONS
) -> pd.DataFrame:
    """Tag the same recursive forecast path for each requested planning horizon."""
    requested = tuple(sorted(set(int(value) for value in horizons)))
    if not requested or requested[0] <= 0:
        raise ValueError("Forecast horizons must be positive")
    maximum_day = int(forecast["forecast_day"].max())
    if requested[-1] > maximum_day:
        raise ValueError("Forecast does not cover every requested horizon")
    pieces = []
    for horizon in requested:
        frame = forecast.loc[forecast["forecast_day"] <= horizon].copy()
        frame.insert(2, "horizon_days", horizon)
        pieces.append(frame)
    return pd.concat(pieces, ignore_index=True)


def build_forecast_replenishment(
    frames: dict[str, pd.DataFrame],
    forecast: pd.DataFrame,
    service_level: float = 0.95,
    review_period_days: int = 30,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Recalculate replenishment actions with forecast demand as the demand rate."""
    recommendations, _ = calculate_replenishment_recommendations(
        frames,
        service_level=service_level,
        review_period_days=review_period_days,
    )
    demand = forecast.groupby("product_id", as_index=False).agg(
        forecast_average_daily_demand=("predicted_demand", "mean"),
        forecast_period_demand=("predicted_demand", "sum"),
        forecast_daily_std=("predicted_demand", lambda values: values.std(ddof=0)),
    )
    recommendations = recommendations.merge(
        demand, on="product_id", how="left", validate="one_to_one"
    )
    if recommendations[
        ["forecast_average_daily_demand", "forecast_period_demand"]
    ].isna().any().any():
        raise ValueError("Forecast is missing one or more inventory products")

    z_score = NormalDist().inv_cdf(service_level)
    variability = recommendations[["daily_demand_std", "forecast_daily_std"]].max(axis=1)
    recommendations["safety_stock"] = np.ceil(
        z_score * variability * np.sqrt(recommendations["lead_time_days"])
    ).astype("int64")
    recommendations["lead_time_demand"] = (
        recommendations["forecast_average_daily_demand"]
        * recommendations["lead_time_days"]
    )
    recommendations["reorder_point"] = np.ceil(
        recommendations["lead_time_demand"] + recommendations["safety_stock"]
    ).astype("int64")
    recommendations["target_stock"] = np.ceil(
        recommendations["forecast_average_daily_demand"]
        * (recommendations["lead_time_days"] + review_period_days)
        + recommendations["safety_stock"]
    ).astype("int64")
    trigger = recommendations["inventory_position"] <= recommendations["reorder_point"]
    recommendations["recommended_reorder_quantity"] = np.where(
        trigger,
        np.ceil((recommendations["target_stock"] - recommendations["inventory_position"]).clip(lower=0)),
        0,
    ).astype("int64")
    recommendations["recommended_order_value"] = (
        recommendations["recommended_reorder_quantity"] * recommendations["unit_cost"]
    ).round(2)
    recommendations["replenishment_action"] = "NO_ORDER"
    overdue = recommendations["overdue_incoming_quantity"] > 0
    recommendations.loc[overdue, "replenishment_action"] = "REVIEW_OVERDUE_INCOMING"
    expedite = (
        (recommendations["available_stock"] <= recommendations["reorder_point"])
        & (recommendations["incoming_quantity"] > 0)
        & ~trigger
    )
    recommendations.loc[expedite, "replenishment_action"] = "EXPEDITE_INCOMING"
    recommendations.loc[
        trigger & (recommendations["recommended_reorder_quantity"] > 0),
        "replenishment_action",
    ] = "ORDER_NOW"
    recommendations["priority"] = "LOW"
    recommendations.loc[overdue | expedite, "priority"] = "MEDIUM"
    recommendations.loc[
        recommendations["replenishment_action"] == "ORDER_NOW", "priority"
    ] = "HIGH"
    recommendations.loc[
        (recommendations["replenishment_action"] == "ORDER_NOW")
        & (
            (recommendations["available_stock"] <= 0)
            | (recommendations["inventory_position"] < recommendations["lead_time_demand"])
        ),
        "priority",
    ] = "CRITICAL"
    recommendation_date = pd.Timestamp(forecast["forecast_run_date"].max())
    recommendations["recommendation_date"] = recommendation_date
    recommendations["recommended_order_date"] = pd.NaT
    needs_action = recommendations["replenishment_action"].isin(
        ["ORDER_NOW", "EXPEDITE_INCOMING", "REVIEW_OVERDUE_INCOMING"]
    )
    recommendations.loc[needs_action, "recommended_order_date"] = recommendation_date
    recommendations["expected_replenishment_date"] = pd.NaT
    replenishment_action = recommendations["replenishment_action"].isin(
        ["ORDER_NOW", "EXPEDITE_INCOMING"]
    )
    recommendations.loc[replenishment_action, "expected_replenishment_date"] = (
        recommendation_date
        + pd.to_timedelta(
            recommendations.loc[replenishment_action, "lead_time_days"], unit="D"
        )
    )
    priority_order = pd.CategoricalDtype(["CRITICAL", "HIGH", "MEDIUM", "LOW"], ordered=True)
    recommendations["priority"] = recommendations["priority"].astype(priority_order)
    recommendations = recommendations.sort_values(
        ["priority", "recommended_reorder_quantity", "product_id"],
        ascending=[True, False, True],
    ).reset_index(drop=True)
    summary = {
        "recommendation_date": recommendation_date.strftime("%Y-%m-%d"),
        "forecast_days": int(forecast["forecast_day"].max()),
        "product_count": int(len(recommendations)),
        "order_now_products": int((recommendations["replenishment_action"] == "ORDER_NOW").sum()),
        "recommended_order_units": int(recommendations["recommended_reorder_quantity"].sum()),
        "recommended_order_value": round(float(recommendations["recommended_order_value"].sum()), 2),
    }
    return recommendations, summary


FORECAST_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS supply_chain.demand_forecasts (
    forecast_run_date DATE NOT NULL,
    model_name VARCHAR(100) NOT NULL,
    horizon_days INTEGER NOT NULL CHECK (horizon_days > 0),
    product_id VARCHAR(20) NOT NULL REFERENCES supply_chain.products(product_id),
    forecast_date DATE NOT NULL,
    forecast_day INTEGER NOT NULL CHECK (forecast_day > 0),
    predicted_demand NUMERIC(14,4) NOT NULL CHECK (predicted_demand >= 0),
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (forecast_run_date, model_name, horizon_days, product_id, forecast_date)
)
"""

FORECAST_UPSERT_SQL = """
INSERT INTO supply_chain.demand_forecasts
    (forecast_run_date, model_name, horizon_days, product_id, forecast_date, forecast_day, predicted_demand)
VALUES
    (:forecast_run_date, :model_name, :horizon_days, :product_id, :forecast_date, :forecast_day, :predicted_demand)
ON CONFLICT (forecast_run_date, model_name, horizon_days, product_id, forecast_date)
DO UPDATE SET forecast_day = EXCLUDED.forecast_day,
              predicted_demand = EXCLUDED.predicted_demand,
              created_at = CURRENT_TIMESTAMP
"""

REPLENISHMENT_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS supply_chain.replenishment_recommendations (
    recommendation_date DATE NOT NULL,
    product_id VARCHAR(20) NOT NULL REFERENCES supply_chain.products(product_id),
    forecast_average_daily_demand NUMERIC(14,4) NOT NULL,
    safety_stock INTEGER NOT NULL,
    reorder_point INTEGER NOT NULL,
    inventory_position INTEGER NOT NULL,
    recommended_reorder_quantity INTEGER NOT NULL,
    recommended_order_value NUMERIC(14,2) NOT NULL,
    replenishment_action VARCHAR(40) NOT NULL,
    priority VARCHAR(20) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (recommendation_date, product_id)
)
"""

REPLENISHMENT_UPSERT_SQL = """
INSERT INTO supply_chain.replenishment_recommendations
    (recommendation_date, product_id, forecast_average_daily_demand, safety_stock,
     reorder_point, inventory_position, recommended_reorder_quantity,
     recommended_order_value, replenishment_action, priority)
VALUES
    (:recommendation_date, :product_id, :forecast_average_daily_demand, :safety_stock,
     :reorder_point, :inventory_position, :recommended_reorder_quantity,
     :recommended_order_value, :replenishment_action, :priority)
ON CONFLICT (recommendation_date, product_id)
DO UPDATE SET forecast_average_daily_demand = EXCLUDED.forecast_average_daily_demand,
              safety_stock = EXCLUDED.safety_stock,
              reorder_point = EXCLUDED.reorder_point,
              inventory_position = EXCLUDED.inventory_position,
              recommended_reorder_quantity = EXCLUDED.recommended_reorder_quantity,
              recommended_order_value = EXCLUDED.recommended_order_value,
              replenishment_action = EXCLUDED.replenishment_action,
              priority = EXCLUDED.priority,
              created_at = CURRENT_TIMESTAMP
"""


def _records(frame: pd.DataFrame, columns: list[str]) -> list[dict[str, Any]]:
    prepared = frame.loc[:, columns].copy()
    for column in prepared.columns:
        if pd.api.types.is_datetime64_any_dtype(prepared[column]):
            prepared[column] = prepared[column].dt.date
    return prepared.to_dict(orient="records")


def store_forecasts_postgres(forecasts: pd.DataFrame, engine: Any | None = None) -> int:
    """Create the forecast table and idempotently upsert forecast rows."""
    from sqlalchemy import text
    if engine is None:
        from src.database.postgres import create_postgres_engine
        engine = create_postgres_engine()
    columns = [
        "forecast_run_date", "model_name", "horizon_days", "product_id",
        "forecast_date", "forecast_day", "predicted_demand",
    ]
    records = _records(forecasts, columns)
    with engine.begin() as connection:
        connection.execute(text(FORECAST_TABLE_SQL))
        if records:
            connection.execute(text(FORECAST_UPSERT_SQL), records)
    return len(records)


def store_replenishment_postgres(
    recommendations: pd.DataFrame, engine: Any | None = None
) -> int:
    """Create the replenishment table and idempotently upsert recommendations."""
    from sqlalchemy import text
    if engine is None:
        from src.database.postgres import create_postgres_engine
        engine = create_postgres_engine()
    columns = [
        "recommendation_date", "product_id", "forecast_average_daily_demand",
        "safety_stock", "reorder_point", "inventory_position",
        "recommended_reorder_quantity", "recommended_order_value",
        "replenishment_action", "priority",
    ]
    records = _records(recommendations, columns)
    for record in records:
        record["priority"] = str(record["priority"])
    with engine.begin() as connection:
        connection.execute(text(REPLENISHMENT_TABLE_SQL))
        if records:
            connection.execute(text(REPLENISHMENT_UPSERT_SQL), records)
    return len(records)


def write_automation_outputs(
    forecast: pd.DataFrame,
    forecasts_by_horizon: pd.DataFrame,
    recommendations: pd.DataFrame,
    summary: dict[str, Any],
    output_dir: Path | str,
    report_path: Path | str,
) -> dict[str, str]:
    """Write forecast, replenishment, metadata, and business report outputs."""
    output = Path(output_dir)
    output.mkdir(parents=True, exist_ok=True)
    forecast.to_csv(output / "daily_forecast_30_day.csv", index=False, date_format="%Y-%m-%d")
    forecasts_by_horizon.to_csv(output / "forecast_horizons.csv", index=False, date_format="%Y-%m-%d")
    for horizon in FORECAST_HORIZONS:
        forecasts_by_horizon.loc[
            forecasts_by_horizon["horizon_days"] == horizon
        ].to_csv(output / f"forecast_{horizon}_day.csv", index=False, date_format="%Y-%m-%d")
    recommendations.to_csv(
        output / "forecast_replenishment_recommendations.csv",
        index=False,
        date_format="%Y-%m-%d",
    )
    (output / "automation_summary.json").write_text(
        json.dumps(summary, indent=2), encoding="utf-8"
    )
    report = Path(report_path)
    report.parent.mkdir(parents=True, exist_ok=True)
    report.write_text(
        "\n".join(
            [
                "# Day 16 Forecasting Automation",
                "",
                "## Automated workflow",
                "",
                f"The daily workflow loads the saved `{summary['model_name']}` production model, creates one recursive 30-day demand path for every product, and publishes consistent 7-day, 14-day, and 30-day planning horizons. Each future prediction becomes demand history for the next forecast date, so lag and rolling features never use unknown actual demand.",
                "",
                "Forecast and replenishment writes use PostgreSQL upserts. Re-running the same model and forecast origin updates existing rows instead of creating duplicates.",
                "",
                "## Run summary",
                "",
                f"- Forecast origin: {summary['forecast_run_date']}.",
                f"- Products forecast: {summary['product_count']}.",
                f"- Unique 30-day predictions: {summary['forecast_rows']}.",
                f"- Horizon-tagged database rows: {summary['forecast_horizon_rows']}.",
                f"- Products recommended for immediate ordering: {summary['order_now_products']}.",
                f"- Recommended reorder quantity: {summary['recommended_order_units']:,} units.",
                f"- Recommended order value: ${summary['recommended_order_value']:,.2f}.",
                "",
                "## Operations",
                "",
                "The Airflow DAG runs this workflow daily after ETL validation. The Day 12 model file must exist at the configured model path. PostgreSQL credentials come from environment variables and are never written to output files.",
                "",
            ]
        ),
        encoding="utf-8",
    )
    return {
        "forecast_path": str((output / "forecast_horizons.csv").resolve()),
        "replenishment_path": str((output / "forecast_replenishment_recommendations.csv").resolve()),
        "summary_path": str((output / "automation_summary.json").resolve()),
        "report_path": str(report.resolve()),
    }


def run_forecasting_automation(
    data_dir: Path | str,
    model_path: Path | str,
    output_dir: Path | str,
    report_path: Path | str,
    store_postgres: bool = False,
) -> dict[str, Any]:
    """Run the complete daily forecasting and replenishment workflow."""
    frames = load_clean_datasets(data_dir)
    bundle = load_model_bundle(model_path)
    forecast = generate_recursive_forecast(build_daily_demand(frames), bundle, 30)
    by_horizon = expand_forecast_horizons(forecast)
    recommendations, replenishment_summary = build_forecast_replenishment(frames, forecast)
    summary = {
        "forecast_run_date": pd.Timestamp(forecast["forecast_run_date"].max()).strftime("%Y-%m-%d"),
        "model_name": bundle["model_name"],
        "product_count": int(forecast["product_id"].nunique()),
        "forecast_rows": int(len(forecast)),
        "forecast_horizon_rows": int(len(by_horizon)),
        "horizons": list(FORECAST_HORIZONS),
        **{key: replenishment_summary[key] for key in (
            "order_now_products", "recommended_order_units", "recommended_order_value"
        )},
        "postgres_enabled": bool(store_postgres),
        "postgres_forecast_rows": 0,
        "postgres_replenishment_rows": 0,
    }
    paths = write_automation_outputs(
        forecast, by_horizon, recommendations, summary, output_dir, report_path
    )
    if store_postgres:
        summary["postgres_forecast_rows"] = store_forecasts_postgres(by_horizon)
        summary["postgres_replenishment_rows"] = store_replenishment_postgres(recommendations)
        Path(paths["summary_path"]).write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return {**summary, **paths}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, default=Path("data/processed/airflow/etl"))
    parser.add_argument("--model-path", type=Path, default=Path("models/day12/best_forecasting_model.joblib"))
    parser.add_argument("--output-dir", type=Path, default=Path("data/processed/forecasting/automation"))
    parser.add_argument("--report", type=Path, default=Path("reports/day16_forecasting_automation.md"))
    parser.add_argument("--store-postgres", action="store_true")
    args = parser.parse_args()
    print(json.dumps(run_forecasting_automation(
        args.data_dir, args.model_path, args.output_dir, args.report, args.store_postgres
    ), indent=2))


if __name__ == "__main__":
    main()
