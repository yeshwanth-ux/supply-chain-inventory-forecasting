"""Transfer PostgreSQL analytical views into validated SQL Server tables."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

import pandas as pd
from sqlalchemy import text
from sqlalchemy.engine import Engine


DATASETS = {
    "product_performance": {
        "source": "SELECT * FROM supply_chain.vw_product_performance",
        "target": "analytics.product_performance",
        "key": ["product_id"],
        "columns": [
            "product_id", "sku", "product_name", "category", "sales_order_count",
            "net_units_sold", "total_sales", "last_sale_date", "available_quantity",
            "recommended_reorder_quantity", "stock_status", "sales_rank",
        ],
        "numeric": [
            "sales_order_count", "net_units_sold", "total_sales", "available_quantity",
            "recommended_reorder_quantity", "sales_rank",
        ],
        "dates": ["last_sale_date"],
    },
    "monthly_sales": {
        "source": "SELECT * FROM supply_chain.vw_monthly_sales",
        "target": "analytics.monthly_sales",
        "key": ["sales_month"],
        "columns": ["sales_month", "sales_order_count", "net_units_sold", "total_sales"],
        "numeric": ["sales_order_count", "net_units_sold", "total_sales"],
        "dates": ["sales_month"],
    },
    "supplier_performance": {
        "source": "SELECT * FROM supply_chain.vw_supplier_performance",
        "target": "analytics.supplier_performance",
        "key": ["supplier_id"],
        "columns": [
            "supplier_id", "supplier_name", "shipment_count", "delivered_shipments",
            "delayed_shipments", "on_time_delivery_rate", "average_delivery_variance_days",
        ],
        "numeric": [
            "shipment_count", "delivered_shipments", "delayed_shipments",
            "on_time_delivery_rate", "average_delivery_variance_days",
        ],
        "dates": [],
    },
}


SQLSERVER_ANALYTICS_DDL = """
IF SCHEMA_ID(N'analytics') IS NULL EXEC(N'CREATE SCHEMA analytics');

IF OBJECT_ID(N'analytics.product_performance', N'U') IS NULL
CREATE TABLE analytics.product_performance (
    product_id VARCHAR(20) NOT NULL PRIMARY KEY,
    sku VARCHAR(50) NOT NULL,
    product_name VARCHAR(150) NOT NULL,
    category VARCHAR(100) NOT NULL,
    sales_order_count INT NOT NULL,
    net_units_sold INT NOT NULL,
    total_sales DECIMAL(14,2) NOT NULL,
    last_sale_date DATE NULL,
    available_quantity INT NOT NULL,
    recommended_reorder_quantity INT NOT NULL,
    stock_status VARCHAR(20) NOT NULL,
    sales_rank INT NOT NULL,
    transferred_at DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME()
);

IF OBJECT_ID(N'analytics.monthly_sales', N'U') IS NULL
CREATE TABLE analytics.monthly_sales (
    sales_month DATE NOT NULL PRIMARY KEY,
    sales_order_count INT NOT NULL,
    net_units_sold INT NOT NULL,
    total_sales DECIMAL(14,2) NOT NULL,
    transferred_at DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME()
);

IF OBJECT_ID(N'analytics.supplier_performance', N'U') IS NULL
CREATE TABLE analytics.supplier_performance (
    supplier_id VARCHAR(20) NOT NULL PRIMARY KEY,
    supplier_name VARCHAR(150) NOT NULL,
    shipment_count INT NOT NULL,
    delivered_shipments INT NOT NULL,
    delayed_shipments INT NOT NULL,
    on_time_delivery_rate DECIMAL(6,2) NULL,
    average_delivery_variance_days DECIMAL(8,2) NULL,
    transferred_at DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME()
);
"""


def _check_database(engine: Engine, name: str) -> None:
    with engine.connect() as connection:
        value = connection.execute(text("SELECT 1")).scalar_one()
    if value != 1:
        raise ConnectionError(f"{name} connection check returned {value!r}")


def extract_analytical_datasets(postgres_engine: Engine) -> dict[str, pd.DataFrame]:
    """Read the selected PostgreSQL reporting views into validated data frames."""
    frames: dict[str, pd.DataFrame] = {}
    with postgres_engine.connect() as connection:
        for name, contract in DATASETS.items():
            frame = pd.read_sql_query(text(contract["source"]), connection)
            missing = set(contract["columns"]) - set(frame.columns)
            if missing:
                raise ValueError(f"{name} source view is missing columns: {sorted(missing)}")
            frame = frame.loc[:, contract["columns"]].copy()
            if frame.duplicated(contract["key"]).any():
                raise ValueError(f"{name} source view contains duplicate keys")
            frames[name] = frame
    return frames


def _records(frame: pd.DataFrame) -> list[dict[str, Any]]:
    """Convert Pandas and NumPy values to DBAPI-compatible Python records."""
    normalized = frame.astype(object).where(pd.notna(frame), None)
    records = normalized.to_dict(orient="records")
    for record in records:
        for key, value in record.items():
            if hasattr(value, "item") and not isinstance(value, (str, bytes)):
                record[key] = value.item()
            if isinstance(record[key], pd.Timestamp):
                record[key] = record[key].date()
    return records


def load_sqlserver_datasets(
    frames: dict[str, pd.DataFrame], sqlserver_engine: Engine
) -> dict[str, int]:
    """Replace all analytical snapshots in one SQL Server transaction."""
    missing = set(DATASETS) - set(frames)
    if missing:
        raise ValueError(f"Analytical datasets are missing: {sorted(missing)}")
    loaded: dict[str, int] = {}
    with sqlserver_engine.begin() as connection:
        connection.execute(text(SQLSERVER_ANALYTICS_DDL))
        for name, contract in DATASETS.items():
            connection.execute(text(f"DELETE FROM {contract['target']}"))
            records = _records(frames[name].loc[:, contract["columns"]])
            if records:
                column_sql = ", ".join(contract["columns"])
                value_sql = ", ".join(f":{column}" for column in contract["columns"])
                connection.execute(
                    text(f"INSERT INTO {contract['target']} ({column_sql}) VALUES ({value_sql})"),
                    records,
                )
            loaded[name] = len(records)
    return loaded


def _canonical_frame(frame: pd.DataFrame, contract: dict[str, Any]) -> pd.DataFrame:
    canonical = frame.loc[:, contract["columns"]].copy()
    for column in contract["numeric"]:
        canonical[column] = pd.to_numeric(canonical[column], errors="coerce")
    for column in contract["dates"]:
        canonical[column] = pd.to_datetime(canonical[column], errors="coerce").dt.date
    return canonical.sort_values(contract["key"]).reset_index(drop=True)


def compare_dataset(
    source: pd.DataFrame, target: pd.DataFrame, contract: dict[str, Any]
) -> None:
    """Raise when a SQL Server analytical table differs from PostgreSQL."""
    expected = _canonical_frame(source, contract)
    actual = _canonical_frame(target, contract)
    try:
        pd.testing.assert_frame_equal(
            expected,
            actual,
            check_dtype=False,
            check_exact=False,
            rtol=0,
            atol=0.01,
        )
    except AssertionError as error:
        raise ValueError(f"Validation failed for {contract['target']}: {error}") from error


def validate_sqlserver_transfer(
    source_frames: dict[str, pd.DataFrame], sqlserver_engine: Engine
) -> dict[str, dict[str, Any]]:
    """Read every target row back and reconcile it to the PostgreSQL source."""
    validation: dict[str, dict[str, Any]] = {}
    with sqlserver_engine.connect() as connection:
        for name, contract in DATASETS.items():
            columns = ", ".join(contract["columns"])
            target = pd.read_sql_query(
                text(f"SELECT {columns} FROM {contract['target']}"), connection
            )
            compare_dataset(source_frames[name], target, contract)
            validation[name] = {
                "source_rows": int(len(source_frames[name])),
                "target_rows": int(len(target)),
                "status": "matched",
            }
    return validation


def write_transfer_report(result: dict[str, Any], report_path: Path | str) -> None:
    """Write an operational record of connectivity and reconciliation results."""
    lines = [
        "# Day 18 SQL Server Integration",
        "",
        "## Transfer result",
        "",
        "PostgreSQL reporting views are the source for current analytical snapshots in SQL Server. All tables are replaced inside one SQL Server transaction and then read back for row-level reconciliation.",
        "",
        f"- PostgreSQL connection: {result['connections']['postgres']}.",
        f"- SQL Server connection: {result['connections']['sqlserver']}.",
    ]
    for name, details in result["validation"].items():
        lines.append(
            f"- `{name}`: {details['target_rows']:,} rows transferred and {details['status']}."
        )
    lines.extend(
        [
            "",
            "## Data handling",
            "",
            "The transfer includes product sales and inventory performance, monthly sales, and supplier delivery performance. Primary keys prevent duplicate analytical records. Numeric values are compared with a one-cent tolerance and dates and identifiers must match exactly.",
            "",
        ]
    )
    path = Path(report_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines), encoding="utf-8")


def run_sqlserver_integration(
    report_path: Path | str = "reports/day18_sqlserver_integration.md",
    postgres_engine: Engine | None = None,
    sqlserver_engine: Engine | None = None,
) -> dict[str, Any]:
    """Check both databases, transfer analytical data, and validate every row."""
    if postgres_engine is None:
        from src.database.postgres import create_postgres_engine
        postgres_engine = create_postgres_engine()
    if sqlserver_engine is None:
        from src.database.sqlserver import create_sqlserver_engine
        sqlserver_engine = create_sqlserver_engine()
    _check_database(postgres_engine, "PostgreSQL")
    _check_database(sqlserver_engine, "SQL Server")
    frames = extract_analytical_datasets(postgres_engine)
    loaded = load_sqlserver_datasets(frames, sqlserver_engine)
    validation = validate_sqlserver_transfer(frames, sqlserver_engine)
    result = {
        "connections": {"postgres": "successful", "sqlserver": "successful"},
        "loaded_rows": loaded,
        "validation": validation,
    }
    write_transfer_report(result, report_path)
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--report", type=Path, default=Path("reports/day18_sqlserver_integration.md")
    )
    args = parser.parse_args()
    from dotenv import load_dotenv
    load_dotenv()
    print(json.dumps(run_sqlserver_integration(args.report), indent=2))


if __name__ == "__main__":
    main()
