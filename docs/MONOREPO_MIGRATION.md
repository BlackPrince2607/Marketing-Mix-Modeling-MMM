# Monorepo migration inventory

## Removed from Git working tree
- `geo-data/` — nested Git metadata removed after preserving remote/history
- `media-pipeline/` — superseded by monorepo `src/media`, `config/media`, `notebooks/media`

## Geography history preserved
- Remote: `git@github.com:sanjay-2004-max/geo-data.git` (monorepo remote `geography-upstream`)
- Tip: `bfce7b53bcc6e144a3c19280e607f747879602b1`
- Full clone backup: `../Sobeys_MMM_geo-data_BACKUP` (includes `.git`)
- Note files: `docs/GEOGRAPHY_GIT_HISTORY.md`, `docs/GEO_DATA_GIT_REMOTE.txt`, assets `GEO_DATA_GIT_REMOTE.txt`

## Moved outside Git (sibling `Sobeys_MMM_Data_Assets`)
- Bronze/, Reference_Data/, scripts/, Validation/, Documentation/, Data_Quality/, media_validation_docs/, zips, inspection JSON

## Not duplicated into config/
- Alias Excel files remain only under `Sobeys_MMM_Data_Assets/Reference_Data/`
- Campaign master remains `../Sobeys_MMM_Final_Campaign_Master.xlsx` (env `SOBEYS_CAMPAIGN_MASTER`)

## SQL layers retained (SHA256 match backup)
- sql/geography/01_bronze_ingestion.sql
- sql/geography/02_silver_transformation.sql
- sql/geography/03_gold_transformation.sql

## Integration
- `src/integration/geo_media_contract.py` — `province_grain_join_guard` reports `allocation_status=NOT_IMPLEMENTED`
