# Geography Git history preservation

The former nested `geo-data/` repository was migrated into this monorepo.

## Upstream remote

- **URL:** `git@github.com:sanjay-2004-max/geo-data.git`
- **Tip at migration:** `bfce7b53bcc6e144a3c19280e607f747879602b1` (`Final`) on `main`
- **Full backup (with `.git`):** `D:\user\Documents\Sobeys_MMM_geo-data_BACKUP`
- **Remote note also stored in:** sibling `Sobeys_MMM_Data_Assets/GEO_DATA_GIT_REMOTE.txt`

## What lives in the monorepo

| Layer | Path | Role |
|-------|------|------|
| Bronze SQL | `sql/geography/01_bronze_ingestion.sql` | Source of truth |
| Silver SQL | `sql/geography/02_silver_transformation.sql` | Source of truth |
| Gold SQL | `sql/geography/03_gold_transformation.sql` | Source of truth |
| Export only | `src/geography/export/gold_to_adls.py` | ADLS CSV export — **not** the SQL pipeline |
| Table constants | `config/geography/tables.yml` | Documentation / FQNs |

SQL SHA256 at migration matched the backup tip commit for all three layers.

## Accessing prior history

```bash
git remote add geography-upstream git@github.com:sanjay-2004-max/geo-data.git
git fetch geography-upstream
git log geography-upstream/main
```

Or inspect the local backup clone:

```bash
git -C ../Sobeys_MMM_geo-data_BACKUP log --oneline
```

Nested `geo-data/.git` was removed after this information was preserved; do not treat the monorepo tip alone as a replacement for the upstream geography history.
