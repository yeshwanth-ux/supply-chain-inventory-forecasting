"""Tests for Airflow task execution and DAG dependency configuration."""

import ast
import json
import tempfile
import unittest
from pathlib import Path

from src.data.generate_synthetic import generate_datasets
from src.pipeline.airflow_tasks import (
    run_etl_task,
    run_ingestion_task,
    validate_etl_task,
)
from src.pipeline.run_pipeline import run_pipeline


REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
DAG_PATH = REPOSITORY_ROOT / "airflow" / "dags" / "supply_chain_pipeline.py"


class AirflowPipelineTests(unittest.TestCase):
    def test_task_functions_execute_in_dependency_order(self) -> None:
        with tempfile.TemporaryDirectory() as source, tempfile.TemporaryDirectory() as target:
            generate_datasets(source, seed=42)
            root = Path(target)
            ingestion = run_ingestion_task(
                source, root / "staging", root / "ingestion_manifest.json"
            )
            self.assertEqual(ingestion["file_count"], 6)
            self.assertEqual(ingestion["row_counts"]["orders"], 1000)
            etl = run_etl_task(root / "staging", root / "etl")
            self.assertTrue(Path(etl["etl_report_path"]).is_file())
            validation = validate_etl_task(root / "etl")
            self.assertEqual(validation["status"], "success")
            self.assertEqual(validation["dataset_count"], 6)

    def test_local_pipeline_matches_airflow_task_chain(self) -> None:
        with tempfile.TemporaryDirectory() as source, tempfile.TemporaryDirectory() as target:
            generate_datasets(source, seed=7)
            root = Path(target)
            result = run_pipeline(source, root / "staging", root / "etl")
            self.assertEqual(result["validation"]["status"], "success")
            report = json.loads((root / "etl" / "etl_report.json").read_text())
            self.assertEqual(report["quality"]["products"]["output_rows"], 30)

    def test_dag_schedule_tasks_and_dependencies_are_declared(self) -> None:
        source = DAG_PATH.read_text(encoding="utf-8")
        tree = ast.parse(source)
        assignments = {
            node.targets[0].id: ast.literal_eval(node.value)
            for node in tree.body
            if isinstance(node, ast.Assign)
            and len(node.targets) == 1
            and isinstance(node.targets[0], ast.Name)
            and node.targets[0].id in {"DAG_ID", "SCHEDULE", "TASK_DEPENDENCIES"}
        }
        self.assertEqual(assignments["DAG_ID"], "supply_chain_inventory_pipeline")
        self.assertEqual(assignments["SCHEDULE"], "0 2 * * *")
        self.assertEqual(
            assignments["TASK_DEPENDENCIES"],
            (
                ("ingest_source_data", "run_etl_pipeline"),
                ("run_etl_pipeline", "validate_etl_output"),
                ("validate_etl_output", "generate_forecasts_and_replenishment"),
            ),
        )
        self.assertIn('task_id="ingest_source_data"', source)
        self.assertIn('task_id="run_etl_pipeline"', source)
        self.assertIn('task_id="validate_etl_output"', source)
        self.assertIn('task_id="generate_forecasts_and_replenishment"', source)

    def test_airflow_compose_services_and_configuration_exist(self) -> None:
        compose = (REPOSITORY_ROOT / "docker-compose.yml").read_text(encoding="utf-8")
        for service in (
            "airflow-db:",
            "airflow-init:",
            "airflow-api-server:",
            "airflow-scheduler:",
            "airflow-dag-processor:",
        ):
            self.assertIn(service, compose)
        self.assertIn("LocalExecutor", compose)
        self.assertIn("service_completed_successfully", compose)
        self.assertIn("AIRFLOW_STORE_FORECASTS_POSTGRES", compose)
        self.assertIn("./models:/opt/airflow/models:ro", compose)


if __name__ == "__main__":
    unittest.main()
