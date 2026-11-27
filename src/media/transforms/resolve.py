"""Alias / campaign-id resolution against mandatory reference maps.

Unresolved dirty values quarantine; recoverable aliases warn.
Never invent mappings outside the loaded ReferenceBundle.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

from media.transforms.strings import clean_string, fold_key

_CMP = re.compile(r"^CMP[-\s]?(\d+)$", re.I)


@dataclass(frozen=True)
class ResolveResult:
    value: str | None
    status: str  # clean | recoverable | quarantine | not_applicable | missing
    rule_code: str | None = None


def normalize_campaign_id(raw: Any) -> tuple[str | None, str, str | None]:
    text = clean_string(raw)
    if text is None:
        return None, "missing", "CAMPAIGN_UNKNOWN"
    compact = text.replace(" ", "").replace("-", "").upper()
    m = _CMP.match(text.replace(" ", ""))
    if m:
        std = f"CMP{int(m.group(1)):03d}" if len(m.group(1)) <= 3 else f"CMP{m.group(1)}"
        # Prefer zero-padded 3 when original like CMP001 / CMP-001
        digits = m.group(1)
        std = f"CMP{digits.zfill(3)}" if len(digits) <= 3 else f"CMP{digits}"
        status = "clean" if text == std else "recoverable"
        rule = "CAMPAIGN_ID_NORMALIZED" if status == "recoverable" else None
        return std, status, rule
    if compact.startswith("CMP") and compact[3:].isdigit():
        digits = compact[3:]
        std = f"CMP{digits.zfill(3)}" if len(digits) <= 3 else f"CMP{digits}"
        return std, "recoverable", "CAMPAIGN_ID_NORMALIZED"
    return text, "unknown", "CAMPAIGN_UNKNOWN"


def resolve_mapped(
    raw: Any,
    *,
    alias_map: dict[str, str],
    canonical: set[str],
    quarantine_values: set[str],
    resolved_rule: str,
    unresolved_rule: str,
    missing_allowed: bool = False,
    missing_rule: str | None = None,
) -> ResolveResult:
    text = clean_string(raw)
    if text is None:
        if missing_allowed:
            return ResolveResult(None, "not_applicable", missing_rule)
        return ResolveResult(None, "quarantine", unresolved_rule)

    if text in canonical:
        return ResolveResult(text, "clean")

    key = fold_key(text)
    assert key is not None
    if key in quarantine_values:
        return ResolveResult(None, "quarantine", unresolved_rule)

    if key in alias_map:
        return ResolveResult(alias_map[key], "recoverable", resolved_rule)

    for c in canonical:
        if fold_key(c) == key:
            return ResolveResult(c, "recoverable", resolved_rule)

    return ResolveResult(None, "quarantine", unresolved_rule)
