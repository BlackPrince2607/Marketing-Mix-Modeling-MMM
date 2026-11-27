"""Unity Catalog FQN helpers driven by ``config/catalog.yml``."""
from __future__ import annotations

from typing import Any

from common.config_loader import load_catalog
from common.logging_setup import get_logger

log = get_logger(__name__)


def geography_section(cfg: dict[str, Any] | None = None) -> dict[str, Any]:
    cfg = cfg or load_catalog()
    return dict(cfg.get("geography") or {})


def media_section(cfg: dict[str, Any] | None = None) -> dict[str, Any]:
    """Return the nested ``media:`` block (authoritative media UC settings)."""
    cfg = cfg or load_catalog()
    media = cfg.get("media")
    if isinstance(media, dict):
        return dict(media)
    # Legacy flattened keys (pre-cleanup)
    return {
        "catalog": cfg.get("catalog", "sobeys_project"),
        "bronze_schema": cfg.get("bronze_schema", "bronze"),
        "silver_schema": cfg.get("silver_schema", "silver"),
        "gold_schema": cfg.get("gold_schema", "gold"),
        "publish_mode": cfg.get("publish_mode"),
        "staging_table_prefix": cfg.get("staging_table_prefix"),
        "tables": cfg.get("tables"),
        "duplicate_survivor_policy": cfg.get("duplicate_survivor_policy"),
    }


def geography_gold_store_population(cfg: dict[str, Any] | None = None) -> str:
    geo = geography_section(cfg)
    fqn_name = str(
        geo.get("gold_store_population")
        or "geo_data_databricks.gold.gold_store_population"
    )
    log.debug("geography_gold_store_population=%s", fqn_name)
    return fqn_name


def media_catalog(cfg: dict[str, Any] | None = None) -> str:
    media = media_section(cfg)
    name = str(media.get("catalog") or "sobeys_project")
    log.debug("media_catalog=%s", name)
    return name


def media_silver_fqn(table: str, cfg: dict[str, Any] | None = None) -> str:
    media = media_section(cfg)
    catalog = media.get("catalog") or "sobeys_project"
    schema = media.get("silver_schema") or "silver"
    return f"{catalog}.{schema}.{table}"


def fqn(catalog: str, schema: str, table: str) -> str:
    return f"{catalog}.{schema}.{table}"
