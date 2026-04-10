# Databricks notebook source
# MAGIC %md
# MAGIC # Bronze Layer — Raw INE Data Ingestion
# MAGIC
# MAGIC Ingests raw data from the INE (Instituto Nacional de Estadística) API
# MAGIC and persists it as Parquet in the ADLS Gen2 **bronze** container.
# MAGIC
# MAGIC **Sources:**
# MAGIC - EPA (Encuesta de Población Activa) — quarterly unemployment by region
# MAGIC - Afiliados a la Seguridad Social — workers by sector and region

# COMMAND ----------

import logging
import sys
from datetime import datetime

from pyspark.sql import functions as F

# Add scripts folder so we can import the INE client
sys.path.append("/Workspace/Repos/data-spain/scripts")
from ine_api_client import IneApiClient  # noqa: E402

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("bronze_ingestion")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Configuration

# COMMAND ----------

# Storage credentials via Databricks secrets
storage_account = dbutils.secrets.get(scope="data-spain", key="storage-account-name")  # noqa: F821
storage_key = dbutils.secrets.get(scope="data-spain", key="storage-account-key")  # noqa: F821

spark.conf.set(
    f"fs.azure.account.key.{storage_account}.dfs.core.windows.net",
    storage_key,
)

BRONZE_BASE = f"abfss://bronze@{storage_account}.dfs.core.windows.net/ine"
INGESTION_TS = datetime.utcnow().isoformat()

# COMMAND ----------

# MAGIC %md
# MAGIC ## Ingest EPA (Encuesta de Población Activa)

# COMMAND ----------

client = IneApiClient()

logger.info("Fetching EPA data from INE API")
epa_pdf = client.get_epa_data()
epa_sdf = spark.createDataFrame(epa_pdf)  # noqa: F821

# Add ingestion metadata
epa_sdf = (
    epa_sdf
    .withColumn("ingestion_timestamp", F.lit(INGESTION_TS))
    .withColumn("source_system", F.lit("INE"))
    .withColumn("ingestion_year", F.year(F.current_date()))
    .withColumn("ingestion_quarter", F.quarter(F.current_date()))
)

epa_path = f"{BRONZE_BASE}/epa/"
epa_sdf.write.mode("append").partitionBy(
    "ingestion_year", "ingestion_quarter"
).parquet(epa_path)

record_count = epa_sdf.count()
logger.info("EPA ingestion complete — %d records written to %s", record_count, epa_path)

# COMMAND ----------

# MAGIC %md
# MAGIC ## Ingest Afiliados a la Seguridad Social

# COMMAND ----------

logger.info("Fetching Afiliados data from INE API")
afiliados_pdf = client.get_afiliados_data()
afiliados_sdf = spark.createDataFrame(afiliados_pdf)  # noqa: F821

afiliados_sdf = (
    afiliados_sdf
    .withColumn("ingestion_timestamp", F.lit(INGESTION_TS))
    .withColumn("source_system", F.lit("INE"))
    .withColumn("ingestion_year", F.year(F.current_date()))
    .withColumn("ingestion_quarter", F.quarter(F.current_date()))
)

afiliados_path = f"{BRONZE_BASE}/afiliados/"
afiliados_sdf.write.mode("append").partitionBy(
    "ingestion_year", "ingestion_quarter"
).parquet(afiliados_path)

afiliados_count = afiliados_sdf.count()
logger.info(
    "Afiliados ingestion complete — %d records written to %s",
    afiliados_count,
    afiliados_path,
)

# COMMAND ----------

# MAGIC %md
# MAGIC ## Summary

# COMMAND ----------

print(f"""
Bronze Ingestion Summary
========================
Timestamp:         {INGESTION_TS}
EPA records:       {record_count}
Afiliados records: {afiliados_count}
Bronze path:       {BRONZE_BASE}
""")

dbutils.notebook.exit(  # noqa: F821
    f"SUCCESS: EPA={record_count}, Afiliados={afiliados_count}"
)
