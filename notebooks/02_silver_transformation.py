# Databricks notebook source
# MAGIC %md
# MAGIC # Silver Layer — Data Cleaning & Normalisation
# MAGIC
# MAGIC Reads raw Parquet from the **bronze** layer, applies cleaning rules,
# MAGIC type casting, and normalisation, then writes Delta Lake tables to
# MAGIC the **silver** layer with MERGE (upsert) semantics.

# COMMAND ----------

import logging
from datetime import datetime

from delta.tables import DeltaTable
from pyspark.sql import functions as F
from pyspark.sql.types import DateType, DoubleType

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("silver_transformation")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Configuration

# COMMAND ----------

storage_account = dbutils.secrets.get(scope="data-spain", key="storage-account-name")  # noqa: F821
storage_key = dbutils.secrets.get(scope="data-spain", key="storage-account-key")  # noqa: F821

spark.conf.set(  # noqa: F821
    f"fs.azure.account.key.{storage_account}.dfs.core.windows.net",
    storage_key,
)

BRONZE_BASE = f"abfss://bronze@{storage_account}.dfs.core.windows.net/ine"
SILVER_BASE = f"abfss://silver@{storage_account}.dfs.core.windows.net/ine"
INGESTION_TS = datetime.utcnow().isoformat()

# COMMAND ----------

# MAGIC %md
# MAGIC ## Read Bronze EPA Data

# COMMAND ----------

epa_bronze = spark.read.parquet(f"{BRONZE_BASE}/epa/")  # noqa: F821
logger.info("Bronze EPA rows read: %d", epa_bronze.count())

# COMMAND ----------

# MAGIC %md
# MAGIC ## Clean & Normalise

# COMMAND ----------

# Standardise column names to snake_case (Spanish)
def to_snake_case(name: str) -> str:
    """Convert CamelCase or spaces to snake_case."""
    import re
    name = re.sub(r"[\s\-]+", "_", name)
    name = re.sub(r"([A-Z])", r"_\1", name).lower()
    return re.sub(r"_+", "_", name).strip("_")


for col in epa_bronze.columns:
    epa_bronze = epa_bronze.withColumnRenamed(col, to_snake_case(col))

# Type conversions
epa_silver = (
    epa_bronze
    # Null handling: unemployment rate null → 0.0
    .withColumn(
        "tasa_desempleo",
        F.coalesce(F.col("tasa_desempleo").cast(DoubleType()), F.lit(0.0)),
    )
    # Drop rows without region code
    .filter(F.col("codigo_comunidad_autonoma").isNotNull())
    # Date conversion
    .withColumn("fecha_periodo", F.col("fecha_periodo").cast(DateType()))
    # Metadata
    .withColumn("ingestion_timestamp", F.lit(INGESTION_TS))
    .withColumn("source_system", F.lit("INE"))
    # Boolean flag for Aragón (community code 04)
    .withColumn(
        "is_aragon",
        F.col("codigo_comunidad_autonoma") == "04",
    )
)

logger.info("Silver EPA rows after cleaning: %d", epa_silver.count())

# COMMAND ----------

# MAGIC %md
# MAGIC ## Data Quality Checks

# COMMAND ----------

# Check 1: No negative unemployment rates
negative_count = epa_silver.filter(F.col("tasa_desempleo") < 0).count()
if negative_count > 0:
    dbutils.notebook.exit(  # noqa: F821
        f"QUALITY FAILURE: {negative_count} rows with negative tasa_desempleo"
    )

# Check 2: No duplicate (periodo, comunidad_autonoma) pairs
duplicate_count = (
    epa_silver.groupBy("periodo", "comunidad_autonoma")
    .count()
    .filter(F.col("count") > 1)
    .count()
)
if duplicate_count > 0:
    dbutils.notebook.exit(  # noqa: F821
        f"QUALITY FAILURE: {duplicate_count} duplicate (periodo, comunidad_autonoma) pairs"
    )

logger.info("Data quality checks passed")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Write Silver (Delta Lake — MERGE/Upsert)

# COMMAND ----------

silver_epa_path = f"{SILVER_BASE}/epa/"

if DeltaTable.isDeltaTable(spark, silver_epa_path):  # noqa: F821
    # MERGE (upsert) on composite key
    delta_table = DeltaTable.forPath(spark, silver_epa_path)  # noqa: F821
    (
        delta_table.alias("target")
        .merge(
            epa_silver.alias("source"),
            "target.periodo = source.periodo "
            "AND target.comunidad_autonoma = source.comunidad_autonoma",
        )
        .whenMatchedUpdateAll()
        .whenNotMatchedInsertAll()
        .execute()
    )
    logger.info("MERGE completed on silver EPA table")
else:
    # First write — create Delta table
    epa_silver.write.format("delta").mode("overwrite").save(silver_epa_path)
    logger.info("Initial silver EPA Delta table created at %s", silver_epa_path)

# COMMAND ----------

# MAGIC %md
# MAGIC ## Summary

# COMMAND ----------

final_count = spark.read.format("delta").load(silver_epa_path).count()  # noqa: F821
print(f"""
Silver Transformation Summary
==============================
Timestamp:        {INGESTION_TS}
Silver EPA rows:  {final_count}
Silver path:      {silver_epa_path}
Quality checks:   PASSED
""")

dbutils.notebook.exit(f"SUCCESS: {final_count} rows in silver EPA")  # noqa: F821
