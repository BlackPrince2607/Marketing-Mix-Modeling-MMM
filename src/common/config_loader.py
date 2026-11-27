"""Shared YAML / catalog configuration loading (no domain business rules)."""
from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

from common.logging_setup import get_logger

log = get_logger(__name__)


def repo_root_from_here(marker: Path | None = None) -> Path:
    """Resolve monorepo root: directory containing ``config/catalog.yml``."""
    start = (marker or Path(__file__)).resolve()
    for parent in [start, *start.parents]:
        if (parent / "config" / "catalog.yml").is_file():
            return parent
    # Fallback: common/ is at src/common → parents[2]
    return Path(__file__).resolve().parents[2]


def load_yaml(path: Path) -> dict[str, Any]:
    """Load a YAML mapping from disk."""
    log.debug("load_yaml path=%s", path)
    with open(path, encoding="utf-8") as f:
        data = yaml.safe_load(f)
    if data is None:
        return {}
    if not isinstance(data, dict):
        raise TypeError(f"Expected mapping in {path}, got {type(data)}")
    return data


def load_catalog(repo_root: Path | None = None) -> dict[str, Any]:
    """Load ``config/catalog.yml``."""
    root = repo_root or repo_root_from_here()
    return load_yaml(root / "config" / "catalog.yml")


def media_config_dir(repo_root: Path | None = None) -> Path:
    root = repo_root or repo_root_from_here()
    return root / "config" / "media"


def load_media_quality(repo_root: Path | None = None) -> dict[str, Any]:
    """Load media quality rules (``config/media/quality.yml``)."""
    return load_yaml(media_config_dir(repo_root) / "quality.yml")


def load_media_references_path(repo_root: Path | None = None) -> Path:
    return media_config_dir(repo_root) / "references.yml"


def load_channel_config(channel_key: str, repo_root: Path | None = None) -> dict[str, Any]:
    """Load one channel YAML via the adapter registry file map."""
    from media.adapters.registry import channel_config_filename

    path = media_config_dir(repo_root) / "channels" / channel_config_filename(channel_key)
    return load_yaml(path)
