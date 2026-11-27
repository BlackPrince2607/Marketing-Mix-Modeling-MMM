"""Shared adapter dispatch — channel YAML selects schema; engine is shared."""
from __future__ import annotations

from pathlib import Path
from typing import Any

from common.logging_setup import get_logger
from media.adapters.registry import assert_known_channel

log = get_logger(__name__)


def run_adapter(
    channel_key: str,
    project_root: Path,
    pipeline_root: Path,
    output_root: Path,
) -> dict[str, Any]:
    """Run one channel via the local Silver job (full Bronze input → append publish)."""
    assert_known_channel(channel_key)
    # Late import avoids circular dependency: jobs → adapters registry only
    from media.jobs.local_runner import run_channel_local

    log.info("Adapter dispatch channel=%s project_root=%s", channel_key, project_root)
    return run_channel_local(
        project_root=project_root,
        pipeline_root=pipeline_root,
        channel_key=channel_key,
        output_root=output_root,
    )
