# Databricks notebook source
# COMMAND ----------
# MAGIC %md
# MAGIC # Run Silver — all channels
# MAGIC Thin runbook: loads configs, calls ``process_channel_frame``, publishes to UC.
# MAGIC Prerequisites: `00_verify_bronze_schemas` passed; package on cluster;
# MAGIC `SOBEYS_USE_VOLUME_REFS=true` (default below) for Volume reference files.

# COMMAND ----------
# MAGIC %pip install pyyaml openpyxl pandas pyarrow --quiet
# MAGIC dbutils.library.restartPython()

# COMMAND ----------
import json
import os
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

from pyspark.sql import SparkSession

PIPELINE_ROOT = Path("/Workspace/Repos/Sobeys_MMM_Data_Generation")
sys.path.insert(0, str(PIPELINE_ROOT / "src"))
os.environ.setdefault("SOBEYS_USE_VOLUME_REFS", "true")

from common.catalogs import media_catalog, media_section, media_silver_fqn
from common.config_loader import load_catalog, load_channel_config, load_media_quality
from media.adapters.registry import CHANNEL_KEYS
from media.pipeline.process_channel import process_channel_frame
from media.references.loader import load_references

spark = SparkSession.builder.getOrCreate()
catalog_cfg = load_catalog(PIPELINE_ROOT)
media_cfg = media_section(catalog_cfg)
cat = media_catalog(catalog_cfg)
silver_schema = media_cfg.get("silver_schema") or "silver"

spark.sql(f"USE CATALOG {cat}")
spark.sql(f"CREATE SCHEMA IF NOT EXISTS {silver_schema}")

quality = load_media_quality(PIPELINE_ROOT)
refs = load_references(PIPELINE_ROOT / "config" / "media" / "references.yml")
silver_run_id = str(uuid.uuid4())
print(f"[media.silver] START silver_run_id={silver_run_id}")
print(f"[media.silver] References loaded count={len(refs.versions)}")

for name, frame in refs.frames.items():
    sdf = spark.createDataFrame(frame.astype(str))
    sdf.write.mode("overwrite").saveAsTable(media_silver_fqn(f"ref_{name}", catalog_cfg))

results = []
for key in CHANNEL_KEYS:
    print(f"[media.silver] Channel START key={key}")
    channel = load_channel_config(key, PIPELINE_ROOT)
    started = datetime.now(timezone.utc).isoformat()
    hist = media_silver_fqn(channel["silver_table"], catalog_cfg)
    audit = {
        "silver_run_id": silver_run_id,
        "channel": key,
        "platform_name": channel["platform_name"],
        "started_at": started,
        "status": "FAILED",
        "engine_version": catalog_cfg.get("engine_version"),
        "config_version": catalog_cfg.get("config_version"),
        "reference_versions": [v.__dict__ for v in refs.versions],
        "source_table": channel["bronze_table"],
        "published_table": hist,
    }
    try:
        bronze_pdf = spark.table(channel["bronze_table"]).toPandas()
        staging_name = media_silver_fqn(
            f"_stg_{key}_{silver_run_id.replace('-', '')}", catalog_cfg
        )
        silver, issues, quarantine, metrics = process_channel_frame(
            bronze_pdf,
            channel_cfg=channel,
            quality_cfg=quality,
            refs=refs,
            silver_run_id=silver_run_id,
            source_table=channel["bronze_table"],
        )
        assert metrics["bronze_row_count"] == metrics["silver_row_count"]
        assert metrics["lineage_key_unique"]

        silver_sdf = spark.createDataFrame(silver.astype(object).where(silver.notna(), None))
        silver_sdf.write.mode("overwrite").saveAsTable(staging_name)

        snap = media_silver_fqn(
            f"_snap_{key}_{silver_run_id.replace('-', '')}", catalog_cfg
        )
        spark.sql(f"CREATE OR REPLACE TABLE {snap} AS SELECT * FROM {staging_name}")
        if not spark.catalog.tableExists(hist):
            spark.sql(f"CREATE TABLE {hist} AS SELECT * FROM {snap}")
        else:
            spark.sql(f"INSERT INTO {hist} SELECT * FROM {snap}")

        iss_t = media_silver_fqn("silver_media_quality_issues", catalog_cfg)
        quar_t = media_silver_fqn("silver_media_quarantine", catalog_cfg)
        iss_sdf = spark.createDataFrame(issues.astype(object).where(issues.notna(), None))
        quar_sdf = spark.createDataFrame(quarantine.astype(object).where(quarantine.notna(), None))
        if not spark.catalog.tableExists(iss_t):
            iss_sdf.write.mode("overwrite").saveAsTable(iss_t)
        else:
            iss_sdf.write.mode("append").saveAsTable(iss_t)
        if not spark.catalog.tableExists(quar_t):
            quar_sdf.write.mode("overwrite").saveAsTable(quar_t)
        else:
            quar_sdf.write.mode("append").saveAsTable(quar_t)

        hist_version = spark.sql(f"DESCRIBE HISTORY {hist} LIMIT 1").collect()[0]["version"]
        audit.update(metrics)
        audit["status"] = "SUCCEEDED"
        audit["finished_at"] = datetime.now(timezone.utc).isoformat()
        audit["published_delta_version"] = hist_version
        print(
            f"[media.silver] Channel SUCCEEDED key={key} "
            f"rows={metrics.get('silver_row_count')} quarantine={metrics.get('quarantine_count')}"
        )
    except Exception as exc:  # noqa: BLE001
        audit["error"] = str(exc)
        audit["finished_at"] = datetime.now(timezone.utc).isoformat()
        audit["status"] = "FAILED"
        print(f"[media.silver] Channel FAILED key={key} error={exc}")
    results.append(audit)

audit_t = media_silver_fqn("silver_media_pipeline_audit", catalog_cfg)
audit_sdf = spark.createDataFrame([json.loads(json.dumps(a, default=str)) for a in results])
if not spark.catalog.tableExists(audit_t):
    audit_sdf.write.mode("overwrite").saveAsTable(audit_t)
else:
    audit_sdf.write.mode("append").saveAsTable(audit_t)

latest_view = media_silver_fqn("v_silver_latest_successful_runs", catalog_cfg)
spark.sql(
    f"""
    CREATE OR REPLACE VIEW {latest_view} AS
    SELECT platform_name, channel, silver_run_id, published_table, finished_at
    FROM (
      SELECT *, ROW_NUMBER() OVER (PARTITION BY channel ORDER BY finished_at DESC) rn
      FROM {audit_t}
      WHERE status = 'SUCCEEDED'
    ) s WHERE rn = 1
    """
)

display(results)
if any(r["status"] != "SUCCEEDED" for r in results):
    raise Exception("One or more channels failed — published prior successful runs remain intact")
