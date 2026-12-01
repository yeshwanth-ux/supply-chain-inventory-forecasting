"""Reusable task functions for Airflow and local pipeline execution."""

from __future__ import annotations

import json
import shutil
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from src.data.ingestion import DATASET_FILES, load_datasets
from src.pipeline.run_etl import run_etl


def run_ingestion_task(
    input_dir: Path | str,
    staging_dir: Path | str,
    manifest_path: Path | str,
) -> dict[str, Any]:
    """Validate source datasets, copy them to staging, and write a manifest."""
    source = Path(input_dir)
    staging = Path(staging_dir)
    manifest = Path(manifest_path)
    datasets = load_datasets(source)
    staging.mkdir(parents=True, exist_ok=True)
    for filename in DATASET_FILES.values():
        shutil.copy2(source / filename, staging / filename)
    result = {
        "source_dir": str(source.resolve()),
        "staging_dir": str(staging.resolve()),
        "ingested_at_utc": datetime.now(UTC).isoformat(),
        "row_counts": {name: len(rows) for name, rows in datasets.items()},
        "file_count": len(DATASET_FILES),
    }
    manifest.parent.mkdir(parents=True, exist_ok=True)
    manifest.write_text(json.dumps(result, indent=2), encoding="utf-8")
    result["manifest_path"] = str(manifest.resolve())
    return result


def run_etl_task(
    staging_dir: Path | str,
    output_dir: Path | str,
    load_postgres: bool = False,
) -> dict[str, Any]:
    """Run cleaning and optional PostgreSQL loading from staged datasets."""
    result = run_etl(staging_dir, output_dir, load_database=load_postgres)
    return {
        "output_dir": str(Path(output_dir).resolve()),
        "etl_report_path": str((Path(output_dir) / "etl_report.json").resolve()),
        "quality": result["quality"],
        "database_rows": result["database_rows"],
    }


def validate_etl_task(output_dir: Path | str) -> dict[str, Any]:
    """Verify all processed datasets and reconcile them to the ETL report."""
    output = Path(output_dir)
    report_path = output / "etl_report.json"
    if not report_path.is_file():
        raise FileNotFoundError(f"ETL report not found: {report_path}")
    report = json.loads(report_path.read_text(encoding="utf-8"))
    missing_files = [
        filename
        for filename in DATASET_FILES.values()
        if not (output / filename).is_file()
    ]
    if missing_files:
        raise FileNotFoundError(f"Processed datasets are missing: {missing_files}")
    empty_datasets = [
        name
        for name, quality in report.get("quality", {}).items()
        if int(quality.get("output_rows", 0)) <= 0
    ]
    if empty_datasets:
        raise ValueError(f"Processed datasets are empty: {empty_datasets}")
    validated = {
        "validated_at_utc": datetime.now(UTC).isoformat(),
        "dataset_count": len(DATASET_FILES),
        "output_rows": {
            name: int(report["quality"][name]["output_rows"])
            for name in DATASET_FILES
        },
        "database_rows": report.get("database_rows", {}),
        "status": "success",
    }
    validation_path = output / "pipeline_validation.json"
    validation_path.write_text(json.dumps(validated, indent=2), encoding="utf-8")
    validated["validation_path"] = str(validation_path.resolve())
    return validated


def run_forecasting_task(
    data_dir: Path | str,
    model_path: Path | str,
    output_dir: Path | str,
    report_path: Path | str,
    store_postgres: bool = True,
) -> dict[str, Any]:
    """Generate daily forecasts and replenishment actions after validated ETL."""
    from src.forecasting.automation import run_forecasting_automation

    return run_forecasting_automation(
        data_dir=data_dir,
        model_path=model_path,
        output_dir=output_dir,
        report_path=report_path,
        store_postgres=store_postgres,
    )
