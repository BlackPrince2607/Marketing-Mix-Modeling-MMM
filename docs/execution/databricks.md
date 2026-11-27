# Databricks execution

1. Sync monorepo to Workspace Files (or install wheel from `pyproject.toml`).
2. Ensure Volume refs exist; notebook sets `SOBEYS_USE_VOLUME_REFS=true`.
3. Run in order:
   1. `notebooks/media/00_verify_bronze_schemas.py` → must print `VERIFICATION_GATE_PASSED`
   2. `notebooks/media/01_run_silver_all_channels.py`
   3. `notebooks/media/02_silver_reconciliation_report.py`

## Geography

Run SQL in order against `geo_data_databricks`:

1. `sql/geography/01_bronze_ingestion.sql`
2. `sql/geography/02_silver_transformation.sql`
3. `sql/geography/03_gold_transformation.sql`

Optional: `src/geography/export/gold_to_adls.py`  
Optional DQ: `notebooks/geography/01_gold_data_quality_validation.py`

## Notes

- Notebooks are thin: configs via `common.config_loader`, cleaning via `process_channel_frame`.
- Publish is append-preserving by `silver_run_id`; failed channels do not erase prior SUCCEEDED history.
