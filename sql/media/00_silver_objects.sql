-- ============================================================
-- MEDIA SILVER — control / audit objects (Unity Catalog)
-- Catalog : sobeys_project
-- Schema  : silver
-- Purpose : Pipeline audit + satellite tables for issues/quarantine.
-- Note    : Channel daily tables are created on first successful publish.
--           Row-level cleaning logic lives in src/media/ (not this SQL).
-- ============================================================

USE CATALOG sobeys_project;
CREATE SCHEMA IF NOT EXISTS silver;

-- Historical channel tables are created on first successful publish.
-- Control tables may be pre-created empty if desired.

CREATE TABLE IF NOT EXISTS sobeys_project.silver.silver_media_pipeline_audit (
  silver_run_id STRING,
  channel STRING,
  platform_name STRING,
  started_at STRING,
  finished_at STRING,
  status STRING,
  engine_version STRING,
  config_version STRING,
  source_table STRING,
  published_table STRING,
  bronze_row_count BIGINT,
  silver_row_count BIGINT,
  valid_count BIGINT,
  warning_count BIGINT,
  quarantine_count BIGINT,
  gold_eligible_count BIGINT,
  published_delta_version BIGINT,
  error STRING,
  reference_versions STRING
) USING DELTA;
