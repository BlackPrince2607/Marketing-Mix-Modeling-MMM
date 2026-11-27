"""Local / CI orchestration: Bronze Excel → Silver parquet (append_run_versioned)."""
from __future__ import annotations

import traceback
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd

from common.catalogs import media_section
from common.config_loader import load_catalog, load_channel_config, load_media_quality
from common.logging_setup import get_logger
from media.adapters.registry import CHANNEL_CONFIG_FILES, CHANNEL_KEYS, assert_known_channel
from media.pipeline.process_channel import process_channel_frame
from media.publishing.local import (
    append_audit_jsonl,
    append_parquet,
    stage_channel_outputs,
    write_latest_successful_runs,
    write_reference_snapshots,
)
from media.references.loader import load_references

log = get_logger(__name__)

# Back-compat alias for callers expecting CHANNEL_FILES
CHANNEL_FILES = CHANNEL_CONFIG_FILES


def load_local_bronze(project_root: Path, channel_cfg: dict[str, Any]) -> pd.DataFrame:
    """Read FY2024 + FY2025 sheets from the channel Bronze workbook under data assets."""
    path = project_root / channel_cfg["local_bronze_file"]
    log.info("Loading local Bronze path=%s sheets=FY2024,FY2025", path)
    frames = []
    for fy in ("FY2024", "FY2025"):
        part = pd.read_excel(path, sheet_name=fy)
        part["_source_fy_sheet"] = fy
        log.debug("Bronze sheet=%s rows=%s", fy, len(part))
        frames.append(part)
    out = pd.concat(frames, ignore_index=True)
    log.info("Local Bronze loaded rows=%s file=%s", len(out), path.name)
    return out


def run_channel_local(
    *,
    project_root: Path,
    pipeline_root: Path,
    channel_key: str,
    output_root: Path,
    silver_run_id: str | None = None,
) -> dict[str, Any]:
    """Run one channel: refs → bronze → silver → stage → append publish → audit."""
    assert_known_channel(channel_key)
    catalog = load_catalog(pipeline_root)
    media_cat = media_section(catalog)
    quality = load_media_quality(pipeline_root)
    channel_cfg = load_channel_config(channel_key, pipeline_root)
    refs_path = pipeline_root / "config" / "media" / "references.yml"

    run_id = silver_run_id or str(uuid.uuid4())
    started = datetime.now(timezone.utc).isoformat()
    staging_dir = output_root / "staging" / run_id / channel_key
    published_dir = output_root / "published"
    staging_dir.mkdir(parents=True, exist_ok=True)
    published_dir.mkdir(parents=True, exist_ok=True)

    log.info(
        "Channel run START channel=%s silver_run_id=%s staging=%s",
        channel_key,
        run_id,
        staging_dir,
    )

    audit: dict[str, Any] = {
        "silver_run_id": run_id,
        "channel": channel_key,
        "platform_name": channel_cfg["platform_name"],
        "started_at": started,
        "status": "FAILED",
        "engine_version": catalog.get("engine_version"),
        "config_version": catalog.get("config_version"),
        "source_table": channel_cfg["bronze_table"],
        "published_table": channel_cfg["silver_table"],
        "error": None,
    }

    try:
        refs = load_references(refs_path)
        audit["reference_versions"] = [v.__dict__ for v in refs.versions]
        bronze = load_local_bronze(project_root, channel_cfg)
        audit["bronze_row_count"] = len(bronze)

        id_col = channel_cfg["record_id_col"]
        audit["source_record_id_distinct"] = int(bronze[id_col].nunique())
        audit["source_record_id_unique"] = audit["source_record_id_distinct"] == len(bronze)
        if not audit["source_record_id_unique"]:
            log.warning(
                "Bronze PK not unique channel=%s rows=%s distinct=%s",
                channel_key,
                len(bronze),
                audit["source_record_id_distinct"],
            )

        silver, issues, quarantine, metrics = process_channel_frame(
            bronze,
            channel_cfg=channel_cfg,
            quality_cfg=quality,
            refs=refs,
            silver_run_id=run_id,
            source_table=channel_cfg["bronze_table"],
        )
        if metrics["bronze_row_count"] != metrics["silver_row_count"]:
            raise AssertionError(
                f"1:1 invariant failed: bronze={metrics['bronze_row_count']} silver={metrics['silver_row_count']}"
            )
        if not metrics["lineage_key_unique"]:
            raise AssertionError(
                f"lineage_key not unique: rows={metrics['silver_row_count']} distinct={metrics['lineage_key_distinct']}"
            )

        stage_channel_outputs(
            staging_dir,
            silver=silver,
            issues=issues,
            quarantine=quarantine,
            metrics=metrics,
        )

        append_parquet(published_dir / f"{channel_cfg['silver_table']}.parquet", silver)
        append_parquet(published_dir / "silver_media_quality_issues.parquet", issues)
        append_parquet(published_dir / "silver_media_quarantine.parquet", quarantine)
        log.info(
            "Published channel=%s silver_rows=%s issues=%s quarantine=%s",
            channel_key,
            len(silver),
            len(issues),
            len(quarantine),
        )

        write_reference_snapshots(published_dir, refs.frames)

        finished = datetime.now(timezone.utc).isoformat()
        audit.update(metrics)
        audit["finished_at"] = finished
        audit["status"] = "SUCCEEDED"
        audit["staging_path"] = str(staging_dir)
        audit["published_path"] = str(published_dir / f"{channel_cfg['silver_table']}.parquet")
        audit["publish_mode"] = media_cat.get("publish_mode")
        log.info(
            "Channel run SUCCEEDED channel=%s valid=%s warning=%s quarantine=%s gold_eligible=%s",
            channel_key,
            metrics.get("valid_count"),
            metrics.get("warning_count"),
            metrics.get("quarantine_count"),
            metrics.get("gold_eligible_count"),
        )

    except Exception as exc:  # noqa: BLE001 — capture full failure into audit row
        audit["error"] = f"{exc}\n{traceback.format_exc()}"
        audit["finished_at"] = datetime.now(timezone.utc).isoformat()
        audit["status"] = "FAILED"
        log.exception("Channel run FAILED channel=%s error=%s", channel_key, exc)

    append_audit_jsonl(published_dir, audit)
    return audit


def run_all_local(project_root: Path, pipeline_root: Path, output_root: Path) -> list[dict[str, Any]]:
    """Run every channel under one shared ``silver_run_id``."""
    run_id = str(uuid.uuid4())
    log.info("run_all_local START silver_run_id=%s channels=%s", run_id, list(CHANNEL_KEYS))
    results = []
    for key in CHANNEL_KEYS:
        results.append(
            run_channel_local(
                project_root=project_root,
                pipeline_root=pipeline_root,
                channel_key=key,
                output_root=output_root,
                silver_run_id=run_id,
            )
        )
    write_latest_successful_runs(output_root / "published", results)
    failed = [r["channel"] for r in results if r.get("status") != "SUCCEEDED"]
    if failed:
        log.error("run_all_local finished with failures: %s", failed)
    else:
        log.info("run_all_local SUCCEEDED all channels silver_run_id=%s", run_id)
    return results
