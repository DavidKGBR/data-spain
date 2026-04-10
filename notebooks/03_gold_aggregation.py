# Databricks notebook source
# MAGIC %md
# MAGIC # Gold Layer — Analytical Aggregations
# MAGIC
# MAGIC Reads Delta Lake tables from the **silver** layer and produces
# MAGIC three gold-level tables ready for consumption in Power BI.
# MAGIC
# MAGIC **Gold tables:**
# MAGIC 1. `gold_aragon_quarterly_employment` — Aragón quarterly employment evolution (2015–present)
# MAGIC 2. `gold_spain_regional_comparison` — All 17 autonomous communities, latest quarter
# MAGIC 3. `gold_aragon_sector_breakdown` — Sector distribution of Social Security affiliates in Aragón

# COMMAND ----------

import logging

from pyspark.sql import Window
from pyspark.sql import functions as F

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("gold_aggregation")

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

SILVER_BASE = f"abfss://silver@{storage_account}.dfs.core.windows.net/ine"
GOLD_BASE = f"abfss://gold@{storage_account}.dfs.core.windows.net/ine"

# COMMAND ----------

# MAGIC %md
# MAGIC ## Read Silver Data

# COMMAND ----------

epa_silver = spark.read.format("delta").load(f"{SILVER_BASE}/epa/")  # noqa: F821
afiliados_silver = spark.read.format("delta").load(f"{SILVER_BASE}/afiliados/")  # noqa: F821

logger.info("Silver EPA rows: %d", epa_silver.count())
logger.info("Silver Afiliados rows: %d", afiliados_silver.count())

# COMMAND ----------

# MAGIC %md
# MAGIC ## Gold Table 1: Aragón Quarterly Employment
# MAGIC
# MAGIC Quarterly evolution of employment indicators in Aragón from 2015 onward.
# MAGIC Includes year-over-year (YoY) change for trend analysis.

# COMMAND ----------

# Filter Aragón and periods from 2015 onward
aragon_epa = (
    epa_silver
    .filter(F.col("is_aragon") == True)  # noqa: E712
    .filter(F.col("anio") >= 2015)
)

# Window for YoY calculation (same quarter, previous year = 4 quarters back)
w_yoy = Window.orderBy("periodo").rowsBetween(-4, -4)

gold_aragon_quarterly = (
    aragon_epa
    .groupBy("anio", "trimestre", "periodo")
    .agg(
        # Average unemployment rate for the quarter
        F.avg("tasa_desempleo").alias("tasa_desempleo"),
        # Average employment rate for the quarter
        F.avg("tasa_empleo").alias("tasa_empleo"),
        # Total active population
        F.sum("poblacion_activa").alias("poblacion_activa"),
    )
    .withColumn(
        # YoY change: (current - previous year) / previous year * 100
        "yoy_desempleo",
        F.round(
            (F.col("tasa_desempleo") - F.lag("tasa_desempleo", 4).over(w_yoy))
            / F.lag("tasa_desempleo", 4).over(w_yoy)
            * 100,
            2,
        ),
    )
    .orderBy("periodo")
)

gold_aragon_quarterly.write.format("delta").mode("overwrite").save(
    f"{GOLD_BASE}/aragon_quarterly_employment/"
)

logger.info(
    "gold_aragon_quarterly_employment: %d rows", gold_aragon_quarterly.count()
)

# COMMAND ----------

# MAGIC %md
# MAGIC ## Gold Table 2: Spain Regional Comparison
# MAGIC
# MAGIC Compares all 17 autonomous communities on key employment metrics
# MAGIC for the most recent quarter available. Useful for contextualising
# MAGIC Aragón against the national average.

# COMMAND ----------

# Determine the latest available period
latest_periodo = (
    epa_silver
    .select(F.max("periodo").alias("max_periodo"))
    .collect()[0]["max_periodo"]
)

gold_regional_comparison = (
    epa_silver
    .filter(F.col("periodo") == latest_periodo)
    .groupBy("comunidad_autonoma", "codigo_comunidad_autonoma")
    .agg(
        F.avg("tasa_desempleo").alias("tasa_desempleo"),
        F.avg("tasa_empleo").alias("tasa_empleo"),
        F.sum("poblacion_activa").alias("poblacion_activa"),
    )
    # Rank communities by unemployment rate
    .withColumn(
        "ranking_desempleo",
        F.rank().over(Window.orderBy("tasa_desempleo")),
    )
    .withColumn("periodo", F.lit(latest_periodo))
    .withColumn("is_aragon", F.col("codigo_comunidad_autonoma") == "04")
    .orderBy("ranking_desempleo")
)

gold_regional_comparison.write.format("delta").mode("overwrite").save(
    f"{GOLD_BASE}/spain_regional_comparison/"
)

logger.info(
    "gold_spain_regional_comparison: %d rows", gold_regional_comparison.count()
)

# COMMAND ----------

# MAGIC %md
# MAGIC ## Gold Table 3: Aragón Sector Breakdown
# MAGIC
# MAGIC Distribution of Social Security affiliates by economic sector in Aragón.
# MAGIC Shows which sectors drive employment in the region.

# COMMAND ----------

gold_aragon_sectors = (
    afiliados_silver
    .filter(F.col("is_aragon") == True)  # noqa: E712
    .groupBy("sector", "periodo")
    .agg(
        # Total affiliates per sector
        F.sum("numero_afiliados").alias("total_afiliados"),
    )
    .withColumn(
        # Percentage of total within each period
        "pct_sector",
        F.round(
            F.col("total_afiliados")
            / F.sum("total_afiliados").over(Window.partitionBy("periodo"))
            * 100,
            2,
        ),
    )
    .orderBy("periodo", F.desc("total_afiliados"))
)

gold_aragon_sectors.write.format("delta").mode("overwrite").save(
    f"{GOLD_BASE}/aragon_sector_breakdown/"
)

logger.info(
    "gold_aragon_sector_breakdown: %d rows", gold_aragon_sectors.count()
)

# COMMAND ----------

# MAGIC %md
# MAGIC ## Register Tables in Catalog

# COMMAND ----------

# Register in Hive metastore (or Unity Catalog if available)
catalog_tables = [
    ("gold_aragon_quarterly_employment", f"{GOLD_BASE}/aragon_quarterly_employment/"),
    ("gold_spain_regional_comparison", f"{GOLD_BASE}/spain_regional_comparison/"),
    ("gold_aragon_sector_breakdown", f"{GOLD_BASE}/aragon_sector_breakdown/"),
]

for table_name, path in catalog_tables:
    spark.sql(f"CREATE TABLE IF NOT EXISTS {table_name} USING DELTA LOCATION '{path}'")  # noqa: F821
    logger.info("Registered table: %s", table_name)

# COMMAND ----------

# MAGIC %md
# MAGIC ## Summary

# COMMAND ----------

print(f"""
Gold Aggregation Summary
========================
Tables created:
  - gold_aragon_quarterly_employment  ({gold_aragon_quarterly.count()} rows)
  - gold_spain_regional_comparison    ({gold_regional_comparison.count()} rows)
  - gold_aragon_sector_breakdown      ({gold_aragon_sectors.count()} rows)
Gold path: {GOLD_BASE}
""")

dbutils.notebook.exit("SUCCESS: 3 gold tables created")  # noqa: F821
