"""Quality issue accumulator and fiscal-window helpers.

Rules metadata (severity / disposition) come from ``config/media/quality.yml``.
This module does not invent rules — it only records them against a row.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from typing import Any

from common.logging_setup import get_logger
from media.quality.dispositions import (
    QUARANTINE,
    VALID,
    WARNING,
    rollup_disposition,
)

log = get_logger(__name__)


@dataclass
class QualityIssue:
    """Single rule hit attached to a Bronze/Silver field."""

    rule_code: str
    severity: str
    disposition: str
    field_name: str
    message: str
    raw_value: Any = None
    std_value: Any = None


@dataclass
class QualityAccumulator:
    """Collects issues for one row; disposition is the max-impact rollup."""

    issues: list[QualityIssue] = field(default_factory=list)

    def add(
        self,
        rule_code: str | None,
        *,
        rules: dict[str, dict],
        field_name: str,
        message: str,
        raw_value: Any = None,
        std_value: Any = None,
        force_disposition: str | None = None,
    ) -> None:
        if not rule_code:
            return
        meta = rules.get(rule_code, {"severity": "warning", "disposition": WARNING})
        disp = force_disposition or meta.get("disposition", WARNING)
        self.issues.append(
            QualityIssue(
                rule_code=rule_code,
                severity=meta.get("severity", "warning"),
                disposition=disp,
                field_name=field_name,
                message=message,
                raw_value=raw_value,
                std_value=std_value,
            )
        )
        log.debug(
            "quality issue rule=%s disposition=%s field=%s msg=%s",
            rule_code,
            disp,
            field_name,
            message,
        )

    def disposition(self) -> str:
        return rollup_disposition([i.disposition for i in self.issues] or [VALID])

    def codes(self) -> list[str]:
        return sorted({i.rule_code for i in self.issues})


def fiscal_label(event_date: date | None, windows: dict[str, dict[str, str]]) -> str | None:
    """Return FY label if ``event_date`` falls in a configured window, else None."""
    if event_date is None:
        return None
    for label, w in windows.items():
        start = date.fromisoformat(w["start"])
        end = date.fromisoformat(w["end"])
        if start <= event_date <= end:
            return label
    return None


def flag_fy_window(
    event_date: date | None,
    windows: dict[str, dict[str, str]],
    acc: QualityAccumulator,
    rules: dict[str, dict],
) -> None:
    """Warn (not quarantine) when event_date is outside all known FY windows.

    Engineering policy — see PENDING_BUSINESS_DECISIONS for Gold treatment.
    """
    if event_date is None:
        return
    if fiscal_label(event_date, windows) is None:
        acc.add(
            "DATE_OUTSIDE_FY_WINDOW",
            rules=rules,
            field_name="event_date",
            message="event_date outside configured FY windows",
            std_value=str(event_date),
        )
