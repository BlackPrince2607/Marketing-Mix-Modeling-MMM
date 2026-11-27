# Databricks notebook source
# COMMAND ----------
from pyspark.sql import SparkSession

spark = SparkSession.builder.getOrCreate()

spark.sql(
    """
    SELECT channel, platform_name, silver_run_id, status,
           bronze_row_count, silver_row_count, valid_count, warning_count,
           quarantine_count, gold_eligible_count, lineage_key_unique,
           published_delta_version, finished_at
    FROM sobeys_project.silver.silver_media_pipeline_audit
    ORDER BY finished_at DESC
    """
).show(100, truncate=False)

spark.sql(
    """
    SELECT * FROM sobeys_project.silver.v_silver_latest_successful_runs
    """
).show(truncate=False)
