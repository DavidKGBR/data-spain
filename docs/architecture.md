# Architecture — data-spain

## Pipeline Diagram

```mermaid
flowchart LR
    INE[INE API<br/>servicios.ine.es] -->|REST/JSON| ADF[Azure Data Factory<br/>Orquestración]
    ADF -->|Raw Parquet| BRONZE[ADLS Gen2<br/>Bronze Layer]
    BRONZE -->|Spark| DBR[Azure Databricks<br/>PySpark + Delta Lake]
    DBR -->|Delta Tables| SILVER[ADLS Gen2<br/>Silver Layer]
    DBR -->|Aggregations| GOLD[ADLS Gen2<br/>Gold Layer]
    GOLD -->|SQL| SYN[Azure Synapse<br/>Analytics]
    SYN -->|DirectQuery| DBT[dbt<br/>Data Modeling]
    DBT -->|Marts| PBI[Power BI Service<br/>Dashboard Público]
```

## Design Decisions

### 1. Why Medallion Architecture (Bronze / Silver / Gold)

The medallion pattern provides clear separation of concerns:

- **Bronze** stores raw data exactly as received from the INE API, enabling full reproducibility and reprocessing without hitting the source again.
- **Silver** applies cleaning, deduplication, type casting, and quality checks — a single source of truth that multiple consumers can share.
- **Gold** contains pre-aggregated, business-ready tables optimised for Power BI DirectQuery performance.

This layered approach is a core concept in the DP-203 exam and is the standard pattern in Azure Databricks and Synapse implementations.

### 2. Why Delta Lake in the Silver and Gold Layers

Delta Lake provides:

- **ACID transactions** — safe concurrent reads and writes on a data lake.
- **MERGE (upsert)** — the silver layer uses merge-on-key to handle late-arriving or corrected INE data without creating duplicates.
- **Time travel** — ability to query previous versions of the data for debugging or audits.
- **Schema evolution** — columns can be added to INE datasets without breaking existing pipelines.

Parquet alone (used in bronze) lacks these guarantees, which is why we upgrade to Delta in silver and gold.

### 3. Why dbt on Synapse Instead of Pure Notebooks

Notebooks are excellent for ELT processing, but dbt adds:

- **Version-controlled SQL models** with dependency resolution via `ref()`.
- **Built-in testing** (not-null, unique, custom assertions) that run in CI.
- **Documentation** auto-generated from YAML schema files.
- **Separation of transformation logic** from infrastructure code — SQL analysts can contribute to marts without learning PySpark.

Using dbt on Synapse also demonstrates the "modern data stack" pattern expected in senior data-engineering portfolios.

### 4. Why Partitioning by Year/Quarter in Bronze

INE labour data is published quarterly (EPA) or monthly (Afiliados). Partitioning by `year/quarter`:

- Aligns with the natural granularity of the source data.
- Enables efficient pruning — queries for a specific period only scan the relevant partitions.
- Keeps partition sizes manageable (thousands of rows, not millions) for the dev environment.

## Cloud Mapping: GCP → Azure

For reference, mapping equivalent services between clouds:

| GCP Service      | Azure Equivalent          | Role in This Project                |
|------------------|---------------------------|-------------------------------------|
| BigQuery         | Azure Synapse Analytics   | SQL warehouse for gold-layer tables |
| Cloud Storage    | ADLS Gen2                 | Medallion-layer storage             |
| Dataflow         | Azure Data Factory        | Pipeline orchestration              |
| Dataproc         | Azure Databricks          | Spark-based data processing         |
| Pub/Sub          | Azure Event Hubs          | Event streaming (future extension)  |
