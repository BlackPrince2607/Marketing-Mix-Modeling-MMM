"""province_grain_join_guard — diagnostic only; allocation must stay NOT_IMPLEMENTED."""
from __future__ import annotations

import pandas as pd

from integration.geo_media_contract import (
    ALLOCATION_STATUS,
    province_grain_join_guard,
    summarize_guard,
)


def test_guard_reports_allocation_not_implemented():
    media = pd.DataFrame(
        {
            "province_name": ["Ontario", "Alberta", "Ontario"],
            "spend": [10.0, 5.0, 7.0],
        }
    )
    geo = pd.DataFrame(
        {
            "province_name": ["Ontario", "Ontario", "Alberta"],
            "store_id": ["S1", "S2", "S3"],
        }
    )
    report = province_grain_join_guard(media, geo)
    assert report.allocation_status == ALLOCATION_STATUS
    assert report.allocation_status == "NOT_IMPLEMENTED"
    assert "NOT implemented" in report.allocation_message
    assert report.status == "OK"
    assert report.geo_stores_per_province["Ontario"] == 2
    text = summarize_guard(report)
    assert "NOT_IMPLEMENTED" in text
    assert "allocation" in text.lower()


def test_guard_warns_on_media_province_missing_from_geo():
    media = pd.DataFrame({"province_name": ["Ontario", "Yukon"]})
    geo = pd.DataFrame({"province_name": ["Ontario"], "store_id": ["S1"]})
    report = province_grain_join_guard(media, geo)
    assert report.status == "WARN"
    assert "Yukon" in report.provinces_in_media_missing_from_geo
    assert report.allocation_status == "NOT_IMPLEMENTED"
