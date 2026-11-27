# Local execution

## Setup

```powershell
cd D:\user\Documents\Sobeys_MMM_Data_Generation
python -m pip install -e ".[dev]"
# or: pip install -r requirements.txt
```

## Environment

| Variable | Purpose |
|----------|---------|
| `SOBEYS_DATA_ASSETS` | Sibling assets root (`Bronze/`, `Reference_Data/`) |
| `SOBEYS_CAMPAIGN_MASTER` | Campaign master workbook |
| `SOBEYS_LOG_LEVEL` | `DEBUG` \| `INFO` \| `WARNING` \| `ERROR` |

Defaults resolve to siblings of the monorepo when unset (see `.env.example`).

## Commands

```powershell
pytest -q
python -m media.jobs.run_silver --channel meta --output .\output
python -m media.jobs.run_silver --channel all --output .\output
```

Outputs under `output/published/` and `output/staging/<silver_run_id>/`.
