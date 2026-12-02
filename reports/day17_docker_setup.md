# Day 17 Docker Setup

## Container design

The default Compose environment contains a PostgreSQL 16 database and a Python 3.11 application container. PostgreSQL initializes the supply-chain schema and reporting views from version-controlled SQL files. The application starts only after the database health check succeeds, cleans the six source datasets, writes processed files, and upserts the cleaned rows into PostgreSQL.

The application image installs runtime-only dependencies, runs as an unprivileged user, disables bytecode and pip caches, and uses a small build context. The entrypoint validates the input mount and prepares writable output directories before starting the requested command.

## Environment and persistence

Credentials are supplied through an ignored `.env` file created from `.env.example`. PostgreSQL data persists in the `postgres_data` named volume. Source data and trained models are read-only mounts; processed data and reports are writable host mounts.

SQL Server and Airflow use explicit Compose profiles so the default core stack does not allocate their databases or require their credentials. Enable them with `--profile sqlserver` or `--profile airflow`.

## Validation commands

Run `docker compose config --quiet`, build and start the core environment with `docker compose up -d --build`, then use `docker compose wait app` to receive the application exit code. A zero exit code confirms that ingestion, cleaning, file output, and PostgreSQL loading completed. Verify database readiness with `pg_isready` and query `supply_chain.products` with `psql`.

Docker was not installed on the development workstation used for this implementation, so image build and live container execution could not be performed there. Automated tests validate the Dockerfile, entrypoint, Compose dependency and health-check configuration, profiles, environment mapping, and volume policy.
