from __future__ import annotations

from pathlib import Path

import pandas as pd

from media.publishing.local import (
    append_audit_jsonl,
    append_parquet,
    parquet_safe,
    stage_channel_outputs,
    write_latest_successful_runs,
)


def test_parquet_safe_and_append(tmp_path: Path):
    df = pd.DataFrame({"a": [1, None], "b": ["x", "y"]})
    safe = parquet_safe(df)
    assert list(safe.columns) == ["a", "b"]
    path = tmp_path / "t.parquet"
    append_parquet(path, df)
    append_parquet(path, df)
    out = pd.read_parquet(path)
    assert len(out) == 4


def test_stage_and_audit(tmp_path: Path):
    silver = pd.DataFrame({"lineage_key": ["a"], "record_disposition": ["valid"]})
    issues = pd.DataFrame({"rule_code": ["X"]})
    quar = pd.DataFrame({"lineage_key": ["a"]})
    staging = tmp_path / "staging"
    stage_channel_outputs(
        staging,
        silver=silver,
        issues=issues,
        quarantine=quar,
        metrics={"bronze_row_count": 1},
    )
    assert (staging / "silver.parquet").exists()
    assert (staging / "metrics.json").exists()
    pub = tmp_path / "published"
    append_audit_jsonl(pub, {"status": "SUCCEEDED", "channel": "meta"})
    assert (pub / "silver_media_pipeline_audit.jsonl").exists()
    write_latest_successful_runs(
        pub,
        [{"status": "SUCCEEDED", "platform_name": "Meta", "channel": "meta",
          "silver_run_id": "r1", "published_table": "t", "finished_at": "now"}],
    )
    assert (pub / "v_silver_latest_successful_runs.json").exists()
