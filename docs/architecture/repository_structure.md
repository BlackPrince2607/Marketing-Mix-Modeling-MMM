# Repository structure

```
config/
  catalog.yml                 # UC catalogs/schemas (single source)
  geography/tables.yml        # Geo table FQNs + SQL file list
  media/
    quality.yml               # DQ rules / FY windows / thresholds
    references.yml            # Env-based alias + campaign master paths
    channels/*.yml            # Per-channel Bronze→Silver column contracts

src/
  common/                     # logging, config_loader, paths, catalogs
  media/
    adapters/                 # registry + thin per-channel entrypoints
    transforms/               # dates, money, resolve, duplicates, hashing…
    quality/                  # accumulator + dispositions
    references/               # ReferenceBundle loader
    publishing/               # local stage/append/audit helpers
    pipeline/process_channel  # central Silver engine
    jobs/                     # CLI + local_runner
  geography/export/           # Gold CSV export only
  integration/                # province_grain_join_guard (diagnostic)

sql/geography/                # Authoritative geo transforms
sql/media/                    # Silver control DDL (audit tables)

notebooks/media/              # Thin Databricks runbooks
notebooks/geography/          # Geo docs + Gold DQ notebook

tests/                        # Mirrors packages
docs/architecture|execution|decisions/
```
