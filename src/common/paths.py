"""Repository-relative path helpers for external assets (outside Git)."""
from __future__ import annotations

import os
from pathlib import Path

from common.config_loader import repo_root_from_here


def data_assets_root(repo_root: Path | None = None) -> Path:
    """Root containing ``Bronze/`` and ``Reference_Data/``.

    Resolution: ``SOBEYS_DATA_ASSETS`` env, else sibling ``Sobeys_MMM_Data_Assets``.
    """
    env = os.environ.get("SOBEYS_DATA_ASSETS")
    if env:
        return Path(env)
    root = repo_root or repo_root_from_here()
    return (root.parent / "Sobeys_MMM_Data_Assets").resolve()


def campaign_master_path(repo_root: Path | None = None) -> Path:
    """Authoritative campaign master workbook path.

    Resolution: ``SOBEYS_CAMPAIGN_MASTER`` env, else sibling
    ``Sobeys_MMM_Final_Campaign_Master.xlsx``.
    """
    env = os.environ.get("SOBEYS_CAMPAIGN_MASTER")
    if env:
        return Path(env)
    root = repo_root or repo_root_from_here()
    return (root.parent / "Sobeys_MMM_Final_Campaign_Master.xlsx").resolve()
