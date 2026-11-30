"""Run ingestion, ETL, and validation sequentially outside Airflow."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from src.pipeline.airflow_tasks import (
    run_etl_task,
    run_ingestion_task,
    validate_etl_task,
)


def run_pipeline(
    input_dir: Path | str,
    staging_dir: Path | str,
    output_dir: Path | str,
    load_postgres: bool = False,
) -> dict[str, object]:
    """Execute the same dependency chain used by the Airflow DAG."""
    manifest_path = Path(output_dir).parent / "ingestion_manifest.json"
    ingestion = run_ingestion_task(input_dir, staging_dir, manifest_path)
    etl = run_etl_task(staging_dir, output_dir, load_postgres)
    validation = validate_etl_task(output_dir)
    return {"ingestion": ingestion, "etl": etl, "validation": validation}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-dir", type=Path, default=Path("data/synthetic"))
    parser.add_argument(
        "--staging-dir", type=Path, default=Path("data/processed/airflow/staging")
    )
    parser.add_argument(
        "--output-dir", type=Path, default=Path("data/processed/airflow/etl")
    )
    parser.add_argument("--load-postgres", action="store_true")
    args = parser.parse_args()
    print(
        json.dumps(
            run_pipeline(
                args.input_dir,
                args.staging_dir,
                args.output_dir,
                args.load_postgres,
            ),
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
