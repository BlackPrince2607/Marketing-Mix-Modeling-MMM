# EXPORT GOLD TABLE TO ADLS GEN2 AS CSV
#
# ROLE: Export only. Does NOT replace the geography SQL pipeline.
# Authoritative transforms (run these first):
#   sql/geography/01_bronze_ingestion.sql
#   sql/geography/02_silver_transformation.sql
#   sql/geography/03_gold_transformation.sql
#
# Runtime: Databricks notebook / job with Spark + Unity Catalog access.
# Logging: uses print for notebook visibility; wrap with dbutils/job logs in prod.

from __future__ import annotations

# NOTE: ``spark`` is provided by the Databricks runtime — do not import locally.

print("[geography.export] START — reading Gold store population")

# Read the final Gold table (must already exist from 03_gold_transformation.sql)
gold_df = spark.table(  # noqa: F821 — Databricks session
    "geo_data_databricks.gold.gold_store_population"
)
row_count = gold_df.count()
print(f"[geography.export] Gold rows={row_count}")

# ADLS Gen2 output path (override via job parameter / notebook widget in production)
output_path = (
    "abfss://geo-data@geodatademo.dfs.core.windows.net/"
    "gold-outputs/gold_store_population_csv/"
)
print(f"[geography.export] Writing CSV to {output_path}")

gold_df.coalesce(1) \
    .write \
    .format("csv") \
    .option("header", "true") \
    .mode("overwrite") \
    .save(output_path)

print("[geography.export] SUCCESS — Gold table exported to ADLS Gen2")
print(f"[geography.export] Output location: {output_path}")
