from __future__ import annotations

from pathlib import Path

from common.catalogs import media_catalog, media_section, media_silver_fqn
from common.config_loader import load_catalog, load_channel_config, load_media_quality, repo_root_from_here
from common.paths import campaign_master_path, data_assets_root
from media.adapters.registry import CHANNEL_KEYS, channel_config_filename


def test_repo_root_and_catalog():
    root = repo_root_from_here()
    assert (root / "config" / "catalog.yml").is_file()
    cfg = load_catalog(root)
    assert "media" in cfg and "geography" in cfg
    assert media_catalog(cfg) == "sobeys_project"
    media = media_section(cfg)
    assert media.get("publish_mode") == "append_run_versioned"
    assert media_silver_fqn("silver_meta_daily", cfg).endswith(".silver.silver_meta_daily")


def test_channel_registry_and_quality():
    assert len(CHANNEL_KEYS) == 6
    assert channel_config_filename("meta") == "meta.yml"
    root = repo_root_from_here()
    q = load_media_quality(root)
    assert "rules" in q and "DATE_AMBIGUOUS_SLASH" in q["rules"]
    ch = load_channel_config("meta", root)
    assert ch["platform_name"] == "Meta"


def test_asset_path_helpers_resolve():
    root = repo_root_from_here()
    assets = data_assets_root(root)
    master = campaign_master_path(root)
    assert isinstance(assets, Path)
    assert isinstance(master, Path)
    assert assets.name == "Sobeys_MMM_Data_Assets" or "SOBEYS_DATA_ASSETS" in str(assets)
