"""Tests for the Day 23 integration validation runner."""

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from src.validation.integration import TEST_GROUPS, run_validation
from src.validation.integration import _run_command


class IntegrationValidationTests(unittest.TestCase):
    @patch("src.validation.integration.subprocess.run")
    def test_command_result_extracts_unittest_count(self, run) -> None:
        run.return_value.returncode = 0
        run.return_value.stdout = ""
        run.return_value.stderr = "Ran 12 tests in 1.000s\n\nOK"
        result = _run_command(("python", "-m", "unittest"))
        self.assertEqual(result["status"], "passed")
        self.assertEqual(result["test_count"], 12)

    def test_groups_cover_every_required_day23_area(self) -> None:
        self.assertEqual(
            set(TEST_GROUPS),
            {"python_etl", "sql_database", "forecasting_inventory", "airflow_docker", "powerbi"},
        )
        combined = {module for modules in TEST_GROUPS.values() for module in modules}
        for required in (
            "tests.test_etl", "tests.test_sql_analysis", "tests.test_forecast_evaluation",
            "tests.test_inventory_analysis", "tests.test_airflow_pipeline",
            "tests.test_docker_setup", "tests.test_powerbi_model",
            "tests.test_supplier_dashboard",
        ):
            self.assertIn(required, combined)

    @patch("src.validation.integration._run_command")
    def test_success_writes_json_and_markdown_with_live_checks_skipped(self, command) -> None:
        command.return_value = {"status": "passed", "return_code": 0, "duration_seconds": 0.1, "command": [], "output": "OK"}
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            result = run_validation(root / "result.json", root / "report.md")
            self.assertEqual(result["status"], "passed")
            self.assertEqual(len(result["passed_checks"]), 5)
            self.assertIn("database_connections", result["skipped_checks"])
            self.assertEqual(json.loads((root / "result.json").read_text())["status"], "passed")
            self.assertIn("Overall status: **PASSED**", (root / "report.md").read_text())

    @patch("src.validation.integration._run_command")
    def test_failed_gate_fails_overall_validation(self, command) -> None:
        command.side_effect = [
            {"status": "failed" if index == 2 else "passed", "return_code": 1 if index == 2 else 0, "duration_seconds": 0.1, "command": [], "output": "failure" if index == 2 else "OK"}
            for index in range(5)
        ]
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            result = run_validation(root / "result.json", root / "report.md")
        self.assertEqual(result["status"], "failed")
        self.assertEqual(result["failed_checks"], ["forecasting_inventory"])


if __name__ == "__main__":
    unittest.main()
