from media.quality.dispositions import QUARANTINE, WARNING, rollup_disposition
from media.transforms.duplicates import annotate_duplicates


def test_rollup():
    assert rollup_disposition(["valid", "warning"]) == WARNING
    assert rollup_disposition(["warning", "quarantine"]) == QUARANTINE


def test_conflicting_vs_warn():
    rows = [
        {
            "campaign_id_nk_std": "CMP001",
            "event_date": "2024-01-01",
            "province_name_std": "Ontario",
            "banner_name_std": "Sobeys",
            "amount_spent": 10.0,
            "a": 1,
        },
        {
            "campaign_id_nk_std": "CMP001",
            "event_date": "2024-01-01",
            "province_name_std": "Ontario",
            "banner_name_std": "Sobeys",
            "amount_spent": 20.0,
            "a": 2,
        },
    ]
    annotate_duplicates(
        rows,
        identity_key=["campaign_id_nk_std", "event_date", "province_name_std", "banner_name_std"],
        measure_names=["amount_spent"],
        identity_conflict_action="quarantine",
        exclude_from_payload=set(),
    )
    assert all(r["is_conflicting_duplicate"] for r in rows)

    rows2 = [dict(r) for r in rows]
    for r in rows2:
        r.pop("is_conflicting_duplicate", None)
        r.pop("duplicate_class", None)
        r.pop("_dup_rules", None)
    annotate_duplicates(
        rows2,
        identity_key=["campaign_id_nk_std", "event_date", "province_name_std", "banner_name_std"],
        measure_names=["amount_spent"],
        identity_conflict_action="warn",
        exclude_from_payload=set(),
    )
    assert all(r.get("is_possible_identity_collision") for r in rows2)


def test_null_identity_skipped():
    rows = [
        {
            "campaign_id_nk_std": "CMP001",
            "event_date": None,
            "province_name_std": "Ontario",
            "banner_name_std": "Sobeys",
            "amount_spent": 10.0,
            "x": 1,
        },
        {
            "campaign_id_nk_std": "CMP001",
            "event_date": None,
            "province_name_std": "Ontario",
            "banner_name_std": "Sobeys",
            "amount_spent": 20.0,
            "x": 2,
        },
    ]
    annotate_duplicates(
        rows,
        identity_key=["campaign_id_nk_std", "event_date", "province_name_std", "banner_name_std"],
        measure_names=["amount_spent"],
        identity_conflict_action="quarantine",
        exclude_from_payload=set(),
    )
    assert not rows[0].get("is_conflicting_duplicate")
