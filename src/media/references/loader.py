"""Load mandatory alias maps and campaign master for Silver standardization.

Paths come from ``config/media/references.yml`` with ``${ENV}`` substitution.
Missing files fail hard — never fabricate replacement maps.
"""
from __future__ import annotations

import os
import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd
import yaml

from common.logging_setup import get_logger
from common.paths import campaign_master_path, data_assets_root
from media.transforms.hashing import file_sha256
from media.transforms.strings import fold_key

log = get_logger(__name__)

_ENV_PATTERN = re.compile(r"\$\{([A-Za-z_][A-Za-z0-9_]*)\}")


def _default_env(name: str, monorepo_root: Path) -> str:
    """Repository-relative defaults when env vars are unset."""
    if name == "SOBEYS_DATA_ASSETS":
        return str(data_assets_root(monorepo_root))
    if name == "SOBEYS_CAMPAIGN_MASTER":
        return str(campaign_master_path(monorepo_root))
    return ""


def resolve_configured_path(raw: str, *, config_path: Path) -> Path:
    """Resolve reference paths with env substitution; no machine-specific hardcoding.

    - ``${VAR}`` expanded from environment, else repo-relative defaults for known keys
    - Relative paths resolve against monorepo root (parents of config/media/references.yml)
    - Absolute paths used as-is after expansion
    """
    monorepo_root = config_path.resolve().parents[2]  # config/media/references.yml

    def _sub(m: re.Match[str]) -> str:
        key = m.group(1)
        return os.environ.get(key) or _default_env(key, monorepo_root)

    expanded = _ENV_PATTERN.sub(_sub, raw)
    if not expanded.strip():
        raise FileNotFoundError(f"Reference path resolved empty from template: {raw}")
    path = Path(expanded)
    if not path.is_absolute():
        path = (monorepo_root / path).resolve()
    return path


@dataclass
class ReferenceVersion:
    """Audit metadata for one loaded reference file (path + content hash)."""

    reference_name: str
    source_path: str
    content_sha256: str
    row_count: int
    loaded_at: str


@dataclass
class ReferenceBundle:
    """In-memory alias dictionaries + campaign master sets used by Silver."""

    province_alias: dict[str, str]
    banner_alias: dict[str, str]
    campaign_alias: dict[str, str]
    campaign_alias_id: dict[str, str]
    distribution_alias: dict[str, str]
    campaign_ids: set[str]
    campaign_names: set[str]
    campaign_id_to_name: dict[str, str]
    versions: list[ReferenceVersion] = field(default_factory=list)
    frames: dict[str, pd.DataFrame] = field(default_factory=dict)


def _load_yaml(path: Path) -> dict[str, Any]:
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f)


def load_references(config_path: Path) -> ReferenceBundle:
    """Load all mandatory references; records SHA256 of each source file."""
    log.info("Loading references from %s", config_path)
    cfg = _load_yaml(config_path)
    refs = cfg["references"]
    loaded_at = datetime.now(timezone.utc).isoformat()
    versions: list[ReferenceVersion] = []
    frames: dict[str, pd.DataFrame] = {}

    overrides = cfg.get("databricks_volume_overrides") or {}
    use_volume = os.environ.get("SOBEYS_USE_VOLUME_REFS", "").lower() in {"1", "true", "yes"}
    if use_volume:
        log.info("SOBEYS_USE_VOLUME_REFS enabled — preferring Volume override paths")

    def load_one(key: str) -> pd.DataFrame:
        meta = refs[key]
        if use_volume and key in overrides and overrides[key]:
            path = Path(str(overrides[key]))
            log.debug("Reference %s using volume path %s", key, path)
        else:
            path = resolve_configured_path(str(meta["path"]), config_path=config_path)
            log.debug("Reference %s resolved to %s", key, path)
        if not path.exists():
            log.error("Mandatory reference missing: %s at %s", meta["name"], path)
            raise FileNotFoundError(
                f"Mandatory reference '{meta['name']}' not found at {path}. "
                "Set SOBEYS_DATA_ASSETS / SOBEYS_CAMPAIGN_MASTER or volume overrides. "
                "Do not substitute a fabricated map."
            )
        digest = file_sha256(str(path))
        df = pd.read_excel(path, sheet_name=meta["sheet"])
        versions.append(
            ReferenceVersion(
                reference_name=meta["name"],
                source_path=str(path.resolve()),
                content_sha256=digest,
                row_count=len(df),
                loaded_at=loaded_at,
            )
        )
        frames[meta["name"]] = df
        log.info(
            "Loaded reference name=%s rows=%s sha256=%s…",
            meta["name"],
            len(df),
            digest[:12],
        )
        return df

    prov = load_one("province_alias")
    ban = load_one("banner_alias")
    camp_alias = load_one("campaign_alias")
    dist = load_one("distribution_type_alias")
    master = load_one("campaign_master")

    def alias_dict(df: pd.DataFrame, dirty: str, canon: str) -> dict[str, str]:
        out: dict[str, str] = {}
        for _, row in df.iterrows():
            k = fold_key(row[dirty])
            v = row[canon]
            if k and pd.notna(v):
                out[k] = str(v)
        return out

    p_meta = refs["province_alias"]
    b_meta = refs["banner_alias"]
    c_meta = refs["campaign_alias"]
    d_meta = refs["distribution_type_alias"]

    province_alias = alias_dict(prov, p_meta["dirty_col"], p_meta["canonical_col"])
    banner_alias = alias_dict(ban, b_meta["dirty_col"], b_meta["canonical_col"])
    campaign_alias = alias_dict(camp_alias, c_meta["dirty_col"], c_meta["canonical_col"])
    campaign_alias_id: dict[str, str] = {}
    if c_meta.get("id_col") and c_meta["id_col"] in camp_alias.columns:
        for _, row in camp_alias.iterrows():
            k = fold_key(row[c_meta["dirty_col"]])
            if k and pd.notna(row[c_meta["id_col"]]):
                campaign_alias_id[k] = str(row[c_meta["id_col"]])
    distribution_alias = alias_dict(dist, d_meta["dirty_col"], d_meta["canonical_col"])

    campaign_ids = set(master["campaign_id"].astype(str))
    campaign_names = set(master["campaign_name"].astype(str))
    campaign_id_to_name = {
        str(r.campaign_id): str(r.campaign_name) for r in master.itertuples()
    }

    log.info(
        "Reference bundle ready provinces=%s banners=%s campaigns=%s "
        "campaign_master_ids=%s",
        len(province_alias),
        len(banner_alias),
        len(campaign_alias),
        len(campaign_ids),
    )
    return ReferenceBundle(
        province_alias=province_alias,
        banner_alias=banner_alias,
        campaign_alias=campaign_alias,
        campaign_alias_id=campaign_alias_id,
        distribution_alias=distribution_alias,
        campaign_ids=campaign_ids,
        campaign_names=campaign_names,
        campaign_id_to_name=campaign_id_to_name,
        versions=versions,
        frames=frames,
    )
