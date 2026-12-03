# Day 18 SQL Server Integration

## Implementation

The integration uses PostgreSQL reporting views as the source for three SQL Server analytical snapshots: product performance, monthly sales, and supplier performance. Python connects through SQLAlchemy using the existing PostgreSQL and SQL Server environment configuration.

SQL Server tables use primary keys at the analytical grain. The transfer creates missing tables for existing database volumes, replaces all snapshots inside one transaction, and reads the target records back after commit. Validation compares row counts, identifiers, dates, statuses, and numeric values. Numeric comparisons allow a maximum difference of one cent.

## Execution

Start PostgreSQL and the SQL Server profile, load the PostgreSQL core tables, and run:

```powershell
py -m src.database.check_connections --database both
py -m src.database.sqlserver_integration --report reports/day18_sqlserver_integration.md
```

The live run replaces this report with its connection status and reconciled row counts.

## Development validation

Automated tests cover both connection checks, table creation, transactional deletion and insertion, DBAPI-safe record conversion, complete read-back validation, tolerated database type differences, mismatch rejection, and the version-controlled SQL Server schema.

Docker and live PostgreSQL and SQL Server instances were not available on the development workstation, so live cross-database transfer could not be executed there. The integration fails immediately when either database is unavailable or any transferred record does not reconcile.
