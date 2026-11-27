"""Flyers channel adapter — config: ``config/media/channels/flyers.yml``."""
from __future__ import annotations

from pathlib import Path

from media.adapters.base import run_adapter


def run(project_root: Path, pipeline_root: Path, output_root: Path):
    return run_adapter("flyers", project_root, pipeline_root, output_root)
