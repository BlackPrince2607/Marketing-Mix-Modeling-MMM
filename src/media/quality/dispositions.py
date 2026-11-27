"""Record disposition vocabulary for Silver rows.

``quarantine`` blocks Gold eligibility; ``warning`` retains the row as gold_eligible
when no higher-impact issue is present.
"""
from __future__ import annotations

VALID = "valid"
WARNING = "warning"
QUARANTINE = "quarantine"

DISPOSITION_RANK = {VALID: 0, WARNING: 1, QUARANTINE: 2}


def rollup_disposition(impacts: list[str]) -> str:
    """Highest-impact disposition wins (quarantine > warning > valid)."""
    best = VALID
    for d in impacts:
        if DISPOSITION_RANK.get(d, 0) > DISPOSITION_RANK[best]:
            best = d
    return best
