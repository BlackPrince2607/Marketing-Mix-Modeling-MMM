"""Deterministic hashing for Bronze payload identity and lineage keys."""
from __future__ import annotations

import hashlib
import json
from typing import Any


def stable_json(obj: Any) -> str:
    return json.dumps(obj, sort_keys=True, default=str, separators=(",", ":"))


def sha256_hex(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def file_sha256(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def bronze_row_hash(payload: dict[str, Any]) -> str:
    return sha256_hex(stable_json(payload))


def lineage_key(
    *,
    platform_name: str,
    source_table: str,
    source_record_id: Any,
    event_date_raw: Any,
    bronze_row_hash_material: str,
    row_occurrence: int = 0,
) -> str:
    """Collision-safe lineage key. row_occurrence disambiguates identical payloads."""
    material = "|".join(
        [
            str(platform_name),
            str(source_table),
            str(source_record_id),
            "" if event_date_raw is None else str(event_date_raw),
            bronze_row_hash_material,
            str(row_occurrence),
        ]
    )
    return sha256_hex(material)
