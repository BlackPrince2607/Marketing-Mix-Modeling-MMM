"""Local filesystem staging + append-versioned parquet publish (no UC)."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pandas as pd

from common.logging_setup import get_logger

log = get_logger(__name__)


def parquet_safe(frame: pd.DataFrame) -> pd.DataFrame:
    """Coerce object columns to str for mixed-type parquet safety."""
    out = frame.copy()
    for col in out.columns:
        if out[col].dtype == object:
            out[col] = out[col].map(
                lambda v: None
                if v is None or (isinstance(v, float) and v != v)
                else str(v)
            )
    return out


def append_parquet(path: Path, frame: pd.DataFrame) -> None:
    """Append ``frame`` to an existing parquet dataset (create if missing)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    frame = parquet_safe(frame)
    if path.exists():
        prior = pd.read_parquet(path)
        frame = pd.concat([prior, frame], ignore_index=True)
    frame.to_parquet(path, index=False)


def stage_channel_outputs(
    staging_dir: Path,
    *,
    silver: pd.DataFrame,
    issues: pd.DataFrame,
    quarantine: pd.DataFrame,
    metrics: dict[str, Any],
) -> None:
    """Write run-isolated staging artifacts for recovery / debug."""
    staging_dir.mkdir(parents=True, exist_ok=True)
    parquet_safe(silver).to_parquet(staging_dir / "silver.parquet", index=False)
    parquet_safe(issues).to_parquet(staging_dir / "issues.parquet", index=False)
    parquet_safe(quarantine).to_parquet(staging_dir / "quarantine.parquet", index=False)
    (staging_dir / "metrics.json").write_text(
        json.dumps(metrics, indent=2, default=str), encoding="utf-8"
    )
    log.debug("Staged parquet under %s", staging_dir)


def write_reference_snapshots(published_dir: Path, frames: dict[str, pd.DataFrame]) -> None:
    """Overwrite local reference parquet snapshots (versions remain in audit)."""
    ref_dir = published_dir / "ref"
    ref_dir.mkdir(parents=True, exist_ok=True)
    for name, frame in frames.items():
        frame.to_parquet(ref_dir / f"ref_{name}.parquet", index=False)


def append_audit_jsonl(published_dir: Path, audit: dict[str, Any]) -> Path:
    """Append one audit record to ``silver_media_pipeline_audit.jsonl``."""
    published_dir.mkdir(parents=True, exist_ok=True)
    audit_path = published_dir / "silver_media_pipeline_audit.jsonl"
    with open(audit_path, "a", encoding="utf-8") as f:
        f.write(json.dumps(audit, default=str) + "\n")
    log.debug("Appended audit row to %s", audit_path)
    return audit_path


def write_latest_successful_runs(published_dir: Path, results: list[dict[str, Any]]) -> Path:
    """Materialize local helper JSON for latest SUCCEEDED runs."""
    latest = []
    for r in results:
        if r.get("status") == "SUCCEEDED":
            latest.append(
                {
                    "platform_name": r["platform_name"],
                    "channel": r["channel"],
                    "silver_run_id": r["silver_run_id"],
                    "published_table": r["published_table"],
                    "finished_at": r["finished_at"],
                }
            )
    out = published_dir / "v_silver_latest_successful_runs.json"
    out.write_text(json.dumps(latest, indent=2), encoding="utf-8")
    return out
