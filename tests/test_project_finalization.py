"""Static release-readiness checks for final project documentation."""

import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class ProjectFinalizationTests(unittest.TestCase):
    def test_readme_describes_current_platform_and_setup(self) -> None:
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        for heading in (
            "## Capabilities", "## Architecture", "## Repository structure",
            "## Quick start", "## Containerized environment", "## Power BI",
            "## Testing and release validation", "## Configuration and security",
        ):
            self.assertIn(heading, readme)
        self.assertIn("python -m src.validation.integration", readme)
        self.assertIn("docs/deployment.md", readme)
        self.assertNotIn("Starter scaffold", readme)
        self.assertNotIn("remain placeholders", readme)

    def test_architecture_contains_required_diagrams(self) -> None:
        architecture = (ROOT / "docs" / "architecture.md").read_text(encoding="utf-8")
        self.assertGreaterEqual(architecture.count("```mermaid"), 5)
        for component in (
            "PostgreSQL", "SQL Server", "Airflow", "Power BI",
            "FactForecast", "FactShipment",
        ):
            self.assertIn(component, architecture)

    def test_deployment_and_operations_cover_release_safety(self) -> None:
        deployment = (ROOT / "docs" / "deployment.md").read_text(encoding="utf-8")
        operations = (ROOT / "docs" / "operations.md").read_text(encoding="utf-8")
        for phrase in (
            "Release checklist", "Rollback", "--live-databases",
            "docker compose config --quiet",
        ):
            self.assertIn(phrase, deployment)
        for phrase in ("Daily checks", "Common incidents", "Backup and recovery", "--volumes"):
            self.assertIn(phrase, operations)

    def test_repository_has_expected_final_components(self) -> None:
        for path in (
            "src/data", "src/database", "src/forecasting", "src/inventory",
            "src/pipeline", "src/validation", "airflow/dags", "powerbi",
            "sql/schema", "sql/views", "docker", "tests", "docs",
        ):
            self.assertTrue((ROOT / path).is_dir(), path)
        ignored = (ROOT / ".gitignore").read_text(encoding="utf-8")
        self.assertIn(".env", ignored)
        self.assertIn("/models/*", ignored)


if __name__ == "__main__":
    unittest.main()
