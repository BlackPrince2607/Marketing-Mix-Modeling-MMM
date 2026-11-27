from __future__ import annotations

from pathlib import Path

import pandas as pd

from common.config_loader import load_channel_config, load_media_quality
from media.pipeline.process_channel import process_channel_frame
from media.references.loader import load_references

REPO = Path(__file__).resolve().parents[3]


def test_meta_fixture_one_to_one_and_ambiguous_date():
    refs = load_references(REPO / "config" / "media" / "references.yml")
    quality = load_media_quality(REPO)
    channel = load_channel_config("meta", REPO)

    df = pd.DataFrame(
        [
            {
                "meta_record_id_PK_SK": 1,
                "campaign_id_NK": "CMP001",
                "campaign_name": "So.be.it.",
                "spend_date": "2024-01-10",
                "province_name": "ON",
                "amount_spent": "$10.00",
                "currency_code": "CAD",
                "retail_banner": "Sobeys Inc.",
            },
            {
                "meta_record_id_PK_SK": 2,
                "campaign_id_NK": "CMP001",
                "campaign_name": "So.be.it.",
                "spend_date": "07/03/2023",  # ambiguous
                "province_name": "Ontario",
                "amount_spent": 5.0,
                "currency_code": "CAD",
                "retail_banner": "Sobeys",
            },
            {
                "meta_record_id_PK_SK": 3,
                "campaign_id_NK": "CMP999",
                "campaign_name": "So Local",
                "spend_date": "not-a-date",
                "province_name": "Canada",
                "amount_spent": None,
                "currency_code": "CAD",
                "retail_banner": "Empire Stores",
            },
        ]
    )
    silver, issues, quarantine, metrics = process_channel_frame(
        df,
        channel_cfg=channel,
        quality_cfg=quality,
        refs=refs,
        silver_run_id="test-run",
        source_table=channel["bronze_table"],
    )
    assert metrics["bronze_row_count"] == metrics["silver_row_count"] == 3
    assert metrics["lineage_key_unique"] is True
    amb = silver.loc[silver["source_record_id"] == 2].iloc[0]
    assert amb["event_date"] is None or pd.isna(amb["event_date"])
    assert amb["record_disposition"] == "quarantine"
    assert bool(amb["gold_eligible"]) is False
    assert len(quarantine) >= 2
