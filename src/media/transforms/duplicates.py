"""Duplicate classification for Silver rows (flags only — rows are never dropped).

Classes: exact | same_key | conflicting | possible_identity_collision.
Gold collapse policy remains PENDING (keep_all_flag_only in quality.yml).
"""
from __future__ import annotations

from collections import defaultdict
from typing import Any

from common.logging_setup import get_logger
from media.transforms.hashing import sha256_hex, stable_json

log = get_logger(__name__)


def identity_tuple(row: dict[str, Any], identity_key: list[str]) -> tuple[Any, ...] | None:
    vals = []
    for k in identity_key:
        v = row.get(k)
        if v is None or (isinstance(v, float) and v != v):
            return None
        if hasattr(v, "isoformat"):
            vals.append(v.isoformat())
        else:
            vals.append(v)
    return tuple(vals)


def measure_tuple(row: dict[str, Any], measure_names: list[str]) -> tuple[Any, ...]:
    out = []
    for m in measure_names:
        v = row.get(m)
        out.append(None if v is None else str(v))
    return tuple(out)


def payload_hash(row: dict[str, Any], exclude: set[str]) -> str:
    material = {k: row[k] for k in sorted(row.keys()) if k not in exclude}
    return sha256_hex(stable_json(material))


def annotate_duplicates(
    rows: list[dict[str, Any]],
    *,
    identity_key: list[str],
    measure_names: list[str],
    identity_conflict_action: str,
    exclude_from_payload: set[str],
) -> None:
    """Mutate rows in place with duplicate flags. Preserves all rows."""
    by_payload: dict[str, list[int]] = defaultdict(list)
    by_identity: dict[tuple[Any, ...], list[int]] = defaultdict(list)

    for i, row in enumerate(rows):
        ph = payload_hash(row, exclude_from_payload)
        row["_payload_hash"] = ph
        by_payload[ph].append(i)
        key = identity_tuple(row, identity_key)
        row["_identity_key_complete"] = key is not None
        if key is not None:
            by_identity[key].append(i)

    for ph, idxs in by_payload.items():
        if len(idxs) < 2:
            continue
        group_id = f"exact:{ph[:16]}"
        for i in idxs:
            rows[i]["is_exact_duplicate"] = True
            rows[i]["duplicate_group_id"] = group_id
            rows[i]["duplicate_class"] = "exact"
            rows[i].setdefault("_dup_rules", []).append("EXACT_DUPLICATE")

    for key, idxs in by_identity.items():
        if len(idxs) < 2:
            continue
        measures = {measure_tuple(rows[i], measure_names) for i in idxs}
        group_id = f"id:{sha256_hex(stable_json(list(key)))[:16]}"
        if len(measures) == 1:
            for i in idxs:
                if rows[i].get("duplicate_class") == "exact":
                    continue
                rows[i]["is_same_key_duplicate"] = True
                rows[i]["duplicate_group_id"] = group_id
                rows[i]["duplicate_class"] = "same_key"
                rows[i].setdefault("_dup_rules", []).append("SAME_KEY_DUPLICATE")
        else:
            for i in idxs:
                rows[i]["duplicate_group_id"] = group_id
                if identity_conflict_action == "quarantine":
                    rows[i]["is_conflicting_duplicate"] = True
                    rows[i]["duplicate_class"] = "conflicting"
                    rows[i].setdefault("_dup_rules", []).append("CONFLICTING_DUPLICATE")
                else:
                    rows[i]["is_possible_identity_collision"] = True
                    if not rows[i].get("duplicate_class"):
                        rows[i]["duplicate_class"] = "possible_identity_collision"
                    rows[i].setdefault("_dup_rules", []).append("POSSIBLE_IDENTITY_COLLISION")

    exact_n = sum(1 for r in rows if r.get("is_exact_duplicate"))
    same_n = sum(1 for r in rows if r.get("is_same_key_duplicate"))
    conf_n = sum(1 for r in rows if r.get("is_conflicting_duplicate"))
    coll_n = sum(1 for r in rows if r.get("is_possible_identity_collision"))
    log.info(
        "Duplicate annotation exact=%s same_key=%s conflicting=%s collisions=%s total_rows=%s",
        exact_n,
        same_n,
        conf_n,
        coll_n,
        len(rows),
    )
