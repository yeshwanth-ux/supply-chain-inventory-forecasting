# Architecture

## System context

```mermaid
flowchart TB
    Users[Analysts and planners] --> BI[Power BI dashboards]
    Operators[Data engineers] --> Airflow[Apache Airflow]
    Sources[Sales, orders, products, inventory, suppliers, shipments] --> Pipeline[Python data platform]
    Airflow --> Pipeline
    Pipeline --> PG[(PostgreSQL operational and forecast data)]
    PG --> MSSQL[(SQL Server analytical snapshots)]
    PG --> BI
    MSSQL --> BI
    Pipeline --> Artifacts[Models, reports, and processed files]
```

## Component flow

```mermaid
flowchart LR
    subgraph Input
      CSV[CSV datasets]
    end
    subgraph Python
      ING[Ingestion validation]
      ETL[Cleaning and ETL]
      FE[Feature engineering]
      ML[Forecast training and evaluation]
      INV[Inventory optimization]
      SUP[Supplier analysis]
    end
    subgraph Storage
      PG[(PostgreSQL)]
      SS[(SQL Server)]
      FS[Files and model bundles]
    end
    subgraph Consumption
      PBI[Power BI]
      RPT[Reports]
    end
    CSV --> ING --> ETL
    ETL --> PG
    ETL --> FE --> ML --> FS
    ML --> INV
    ETL --> SUP
    INV --> PG
    PG --> SS
    PG --> PBI
    SS --> PBI
    FS --> RPT
    SUP --> RPT
```

## Scheduled pipeline

```mermaid
sequenceDiagram
    participant A as Airflow Scheduler
    participant I as Ingestion
    participant E as ETL
    participant P as PostgreSQL
    participant F as Forecasting
    participant R as Replenishment
    A->>I: Validate and stage six datasets
    I->>E: Staged CSV files
    E->>P: Idempotent upserts
    E-->>A: Quality report
    A->>F: Load approved model and history
    F->>P: 7, 14, and 30-day forecasts
    F->>R: Forecast demand
    R->>P: Replenishment recommendations
```

## Power BI model

```mermaid
erDiagram
    DimDate ||--o{ FactDemand : order_date
    DimDate ||--o{ FactSales : sale_date
    DimDate ||--o{ FactInventory : snapshot_date
    DimDate ||--o{ FactForecast : forecast_date
    DimDate ||--o{ FactShipment : order_date
    DimProduct ||--o{ FactDemand : product_id
    DimProduct ||--o{ FactSales : product_id
    DimProduct ||--o{ FactInventory : product_id
    DimProduct ||--o{ FactForecast : product_id
    DimProduct ||--o{ FactShipment : product_id
    DimSupplier ||--o{ DimProduct : supplier_id
    DimSupplier ||--o{ FactShipment : supplier_id
    DimWarehouse ||--o{ FactInventory : warehouse_id
```

Inactive forecast-run, expected-date, and arrival-date relationships are retained for explicit DAX use without ambiguous filter paths. Active relationships filter from dimensions to facts in one direction.

## Deployment topology

```mermaid
flowchart TB
    subgraph Docker Compose
      APP[Python application]
      PG[(PostgreSQL 16)]
      SQL[(SQL Server 2022)]
      ADB[(Airflow metadata PostgreSQL)]
      API[Airflow API server]
      SCH[Airflow scheduler]
      DAG[Airflow DAG processor]
    end
    APP --> PG
    API --> ADB
    SCH --> ADB
    DAG --> ADB
    SCH --> PG
    SQL -. optional profile .-> PG
    Volumes[(Named database volumes)] --- PG
    Volumes --- SQL
    Volumes --- ADB
```

Compose is intended for development and demonstrations. Production should use managed databases, external secrets, durable artifact storage, centralized observability, backups, and managed Airflow or the official Helm deployment.
