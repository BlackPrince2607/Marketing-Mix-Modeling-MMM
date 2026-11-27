# Sobeys MMM Data Generation

Monorepo for **media Silver standardization** and **geography SQL medallion** pipelines.  
Data assets (Bronze Excel, alias maps) live outside Git in `../Sobeys_MMM_Data_Assets`.

## Architecture (short)

- **Media:** full Bronze input → shared `process_channel_frame` → append-versioned Silver (`silver_run_id`)
- **Geography:** `sql/geography/01→02→03` (authoritative); Python export only
- **Integration:** province join diagnostic — **allocation not implemented**
- **Not in scope:** incremental ingest, Media Gold, store allocation

Details: [`docs/architecture/overview.md`](docs/architecture/overview.md)

## Setup

```powershell
pip install -e ".[dev]"
# or: pip install -r requirements.txt
```

Copy `.env.example` for `SOBEYS_DATA_ASSETS` / `SOBEYS_CAMPAIGN_MASTER` / `SOBEYS_LOG_LEVEL`.

## Local

```powershell
pytest -q
python -m media.jobs.run_silver --channel meta
```

See [`docs/execution/local.md`](docs/execution/local.md).

## Databricks

`notebooks/media/00` → `01` → `02`  
See [`docs/execution/databricks.md`](docs/execution/databricks.md).

## Layout

| Path | Role |
|------|------|
| `config/` | Catalog, channels, quality, references |
| `src/common/` | Logging, config, paths, UC helpers |
| `src/media/` | Adapters, transforms, quality, publishing, jobs |
| `src/geography/export/` | Gold → ADLS export |
| `src/integration/` | Diagnostic join guard |
| `sql/geography/` | Geo transforms |
| `tests/` | Package-mirrored tests |

## Pending decisions

[`docs/decisions/pending_business_decisions.md`](docs/decisions/pending_business_decisions.md)
