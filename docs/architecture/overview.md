# Architecture overview

## Monorepo purpose

One Git repository for **media Silver standardization** and **geography medallion SQL**, with shared config/logging helpers. Generated Bronze Excel and alias workbooks stay in sibling `Sobeys_MMM_Data_Assets` (outside Git).

## Pipelines

| Pipeline | Authority | Catalog |
|----------|-----------|---------|
| Media Bronze → Silver | Python `process_channel_frame` + channel YAML | `sobeys_project` |
| Geography Bronze → Silver → Gold | `sql/geography/01…03` | `geo_data_databricks` |
| Integration | Diagnostic only | N/A |

Media Gold and store allocation are **not implemented**.

## Media data flow (full input)

```
Bronze (Excel or UC table)
  → references (alias maps + campaign master)
  → process_channel_frame (1:1 rows)
  → staging (run-isolated)
  → append publish (silver_run_id history)
  → audit + quality_issues + quarantine
```

## Package boundaries

| Package | May depend on | Must not contain |
|---------|---------------|------------------|
| `common` | stdlib, pyyaml | media/geo business rules |
| `media.*` | common, media internals | geography SQL logic |
| `geography` | common (optional) | media transforms |
| `integration` | common, pandas | allocation implementations |

## Publishing semantics

- Mode: `append_run_versioned` (`config/catalog.yml` → `media.publish_mode`)
- Each successful channel run appends Silver rows tagged with `silver_run_id`
- Duplicates are **flagged**, never silently dropped
- Quarantine blocks `gold_eligible` only

## Explicit non-goals

- Incremental / ingest batch ledgers
- Media Gold transforms
- Media-to-store allocation
