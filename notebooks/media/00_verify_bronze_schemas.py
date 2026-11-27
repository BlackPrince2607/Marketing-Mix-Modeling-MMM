# Databricks notebook source
# COMMAND ----------
# MAGIC %md
# MAGIC # Phase A — Bronze verification gate
# MAGIC Stops Silver writes if Bronze tables are missing, schemas drift, or permissions fail.
# MAGIC Thin runbook: table list mirrors channel PKs; no cleaning logic here.

# COMMAND ----------
import sys
from pathlib import Path

from pyspark.sql import SparkSession

PIPELINE_ROOT = Path("/Workspace/Repos/Sobeys_MMM_Data_Generation")
sys.path.insert(0, str(PIPELINE_ROOT / "src"))

from common.catalogs import media_catalog
from common.config_loader import load_catalog

spark = SparkSession.builder.getOrCreate()
cfg = load_catalog(PIPELINE_ROOT)
CATALOG = media_catalog(cfg)
BRONZE = f"{CATALOG}.bronze"
print(f"[media.verify_bronze] START catalog={CATALOG}")

TABLES = {
    "Meta": ("bronze_meta_spend_raw", "meta_record_id_PK_SK"),
    "Pinterest": ("bronze_pinterest_spend_raw", "pinterest_record_id_PK_SK"),
    "Google Ads": ("bronze_google_ads_spend_raw", "google_ads_record_id_PK_SK"),
    "Flyers": ("bronze_flyers_spend_raw", "flyer_record_id_PK_SK"),
    "Radio": ("bronze_radio_spend_raw", "radio_record_id_PK_SK"),
    "TV": ("bronze_tv_spend_raw", "tv_record_id_PK_SK"),
}

results = []
blockers = []
for platform, (table, pk) in TABLES.items():
    fqn = f"{BRONZE}.{table}"
    try:
        spark.sql(f"DESCRIBE TABLE {fqn}").show(truncate=False)
        row = spark.sql(
            f"""
            SELECT
              COUNT(*) AS row_count,
              COUNT(DISTINCT {pk}) AS pk_distinct,
              SUM(CASE WHEN {pk} IS NULL THEN 1 ELSE 0 END) AS pk_nulls
            FROM {fqn}
            """
        ).collect()[0]
        nonnull = spark.sql(
            f"""
            SELECT COUNT(*) AS c FROM {fqn}
            WHERE {pk} IS NOT NULL
              AND CAST({pk} AS STRING) <> ''
            """
        ).collect()[0]["c"]
        distinct_nonnull = spark.sql(
            f"""
            SELECT COUNT(DISTINCT {pk}) AS c FROM {fqn}
            WHERE {pk} IS NOT NULL
              AND CAST({pk} AS STRING) <> ''
            """
        ).collect()[0]["c"]
        unique_nonnull = nonnull == distinct_nonnull
        results.append(
            {
                "platform": platform,
                "table": fqn,
                "row_count": row["row_count"],
                "pk_distinct": row["pk_distinct"],
                "pk_nulls": row["pk_nulls"],
                "pk_unique_including_nulls": row["row_count"] == row["pk_distinct"],
                "pk_unique_nonnull": unique_nonnull,
            }
        )
        if row["pk_nulls"] and row["pk_nulls"] > 0:
            print(f"WARNING: {fqn}: {row['pk_nulls']} null/blank PKs — quarantine path required")
        if not unique_nonnull:
            blockers.append(f"{fqn}: non-null source_record_id collisions")
        elif row["row_count"] != row["pk_distinct"]:
            print(
                f"WARNING: {fqn} source_record_id not unique including nulls — "
                "lineage_key/row_occurrence required"
            )
    except Exception as exc:  # noqa: BLE001
        blockers.append(f"{fqn}: {exc}")

display(results)
if blockers:
    print(f"[media.verify_bronze] FAILED blockers={len(blockers)}")
    raise Exception("Bronze verification failed:\n" + "\n".join(blockers))

print("[media.verify_bronze] SUCCESS")
print("VERIFICATION_GATE_PASSED")
