"""Run the Day 23 supply-chain integration validation gates."""

from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Sequence


ROOT = Path(__file__).resolve().parents[2]

TEST_GROUPS: dict[str, tuple[str, ...]] = {
    "python_etl": (
        "tests.test_data_collection", "tests.test_cleaning", "tests.test_etl",
        "tests.test_eda", "tests.test_supplier_analysis",
        "tests.test_project_finalization",
    ),
    "sql_database": (
        "tests.test_database_config", "tests.test_sql_analysis",
        "tests.test_sqlserver_integration",
    ),
    "forecasting_inventory": (
        "tests.test_forecasting_preparation", "tests.test_feature_engineering",
        "tests.test_baseline_forecasting", "tests.test_ml_models",
        "tests.test_forecast_evaluation", "tests.test_forecasting_automation",
        "tests.test_inventory_analysis", "tests.test_replenishment",
    ),
    "airflow_docker": (
        "tests.test_airflow_pipeline", "tests.test_docker_setup",
    ),
    "powerbi": (
        "tests.test_powerbi_model", "tests.test_inventory_dashboard",
        "tests.test_forecasting_dashboard", "tests.test_supplier_dashboard",
    ),
}


def _run_command(command: Sequence[str], cwd: Path = ROOT) -> dict[str, Any]:
    """Execute one validation command and return a serializable result."""
    started = time.perf_counter()
    completed = subprocess.run(
        list(command), cwd=cwd, text=True, capture_output=True, check=False
    )
    output = "\n".join(part for part in (completed.stdout, completed.stderr) if part).strip()
    test_match = re.search(r"Ran (\d+) tests?", output)
    return {
        "status": "passed" if completed.returncode == 0 else "failed",
        "return_code": completed.returncode,
        "duration_seconds": round(time.perf_counter() - started, 3),
        "command": list(command),
        "output": output,
        "test_count": int(test_match.group(1)) if test_match else None,
    }


def _skipped(reason: str) -> dict[str, Any]:
    return {"status": "skipped", "reason": reason, "duration_seconds": 0.0}


def run_validation(
    output_path: Path | str,
    report_path: Path | str,
    *,
    python_executable: str = sys.executable,
    live_databases: bool = False,
    live_docker: bool = False,
) -> dict[str, Any]:
    """Run all deterministic gates and optional live infrastructure checks."""
    checks: dict[str, dict[str, Any]] = {}
    for group, modules in TEST_GROUPS.items():
        checks[group] = _run_command(
            (python_executable, "-m", "unittest", *modules, "-v")
        )

    checks["database_connections"] = (
        _run_command(
            (python_executable, "-m", "src.database.check_connections", "--database", "both")
        )
        if live_databases
        else _skipped("Use --live-databases when PostgreSQL and SQL Server are running.")
    )

    docker = shutil.which("docker")
    if live_docker and docker:
        checks["docker_compose_config"] = _run_command(
            (docker, "compose", "--env-file", ".env.example", "config", "--quiet")
        )
        checks["docker_services"] = _run_command(
            (docker, "compose", "--env-file", ".env.example", "ps", "--all")
        )
    elif live_docker:
        checks["docker_compose_config"] = {
            "status": "failed", "reason": "Docker CLI is not installed or not on PATH.",
            "duration_seconds": 0.0,
        }
        checks["docker_services"] = _skipped("Docker CLI unavailable.")
    else:
        checks["docker_compose_config"] = _skipped(
            "Docker and Airflow definitions are covered by airflow_docker tests; use --live-docker for runtime state."
        )
        checks["docker_services"] = _skipped("Use --live-docker when the Compose environment is available.")

    failed = [name for name, result in checks.items() if result["status"] == "failed"]
    passed = [name for name, result in checks.items() if result["status"] == "passed"]
    skipped = [name for name, result in checks.items() if result["status"] == "skipped"]
    summary = {
        "status": "failed" if failed else "passed",
        "validated_at_utc": datetime.now(UTC).isoformat(),
        "passed_checks": passed,
        "failed_checks": failed,
        "skipped_checks": skipped,
        "checks": checks,
    }

    destination = Path(output_path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    _write_report(summary, report_path)
    return summary


def _write_report(summary: dict[str, Any], report_path: Path | str) -> None:
    """Write a concise audit report without embedding noisy command output."""
    labels = {
        "python_etl": "Python scripts and ETL pipelines",
        "sql_database": "SQL queries and database configuration",
        "forecasting_inventory": "Forecasting accuracy and inventory calculations",
        "airflow_docker": "Airflow scheduling and Docker definitions",
        "powerbi": "Power BI model, dashboards, and data bindings",
        "database_connections": "Live PostgreSQL and SQL Server connections",
        "docker_compose_config": "Live Docker Compose configuration",
        "docker_services": "Live Docker service state",
    }
    lines = [
        "# Day 23 Testing and Integration", "", f"Overall status: **{summary['status'].upper()}**", "",
        "## Validation results", "", "| Area | Status | Duration | Notes |", "| --- | --- | ---: | --- |",
    ]
    for name, result in summary["checks"].items():
        count = result.get("test_count")
        note = result.get("reason", f"{count} automated tests completed." if count is not None else "Automated validation completed.")
        lines.append(
            f"| {labels[name]} | {result['status'].upper()} | {result['duration_seconds']:.3f}s | {note} |"
        )
    lines.extend([
        "", "## Interpretation", "",
        "Deterministic gates validate executable Python and ETL behavior, SQL definitions and transfer contracts, forecasting metrics, inventory calculations, the Airflow dependency graph, Docker configuration contracts, and all Power BI model/dashboard bindings.",
        "",
        "Live database and container checks are intentionally separate because they require local services and credentials. A skipped live check does not hide a failure and does not reduce deterministic test coverage. Run with `--live-databases` and/or `--live-docker` in the deployed environment.",
        "",
    ])
    path = Path(report_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines), encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("data/processed/validation/day23_validation.json"))
    parser.add_argument("--report", type=Path, default=Path("reports/day23_testing_and_integration.md"))
    parser.add_argument("--live-databases", action="store_true")
    parser.add_argument("--live-docker", action="store_true")
    args = parser.parse_args()
    result = run_validation(
        args.output, args.report, live_databases=args.live_databases, live_docker=args.live_docker
    )
    print(json.dumps({key: result[key] for key in ("status", "passed_checks", "failed_checks", "skipped_checks")}, indent=2))
    raise SystemExit(0 if result["status"] == "passed" else 1)


if __name__ == "__main__":
    main()
