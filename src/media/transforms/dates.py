"""Source-aware date parsing.

Slash dates:
- first > 12 and second <= 12 → DMY
- second > 12 and first <= 12 → MDY
- both <= 12 → ambiguous (quarantine; event_date NULL)
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date, datetime
from typing import Any

from media.transforms.strings import clean_string

_ISO = re.compile(r"^(\d{4})-(\d{2})-(\d{2})(?:[ T].*)?$")
_YMD_SLASH = re.compile(r"^(\d{4})/(\d{1,2})/(\d{1,2})$")
_SLASH = re.compile(r"^(\d{1,2})/(\d{1,2})/(\d{4})$")
_MON_DD_YYYY = re.compile(
    r"^(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\s+(\d{1,2}),?\s+(\d{4})$",
    re.I,
)
_DD_MON_YYYY = re.compile(
    r"^(\d{1,2})-(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*-(\d{4})$",
    re.I,
)

_MONTHS = {
    "jan": 1,
    "feb": 2,
    "mar": 3,
    "apr": 4,
    "may": 5,
    "jun": 6,
    "jul": 7,
    "aug": 8,
    "sep": 9,
    "oct": 10,
    "nov": 11,
    "dec": 12,
}


@dataclass(frozen=True)
class DateParseResult:
    event_date: date | None
    status: str  # clean | recoverable_mdy | recoverable_dmy | recoverable | ambiguous | unparseable
    mdy_candidate: date | None = None
    dmy_candidate: date | None = None
    rule_code: str | None = None


def _safe_date(y: int, m: int, d: int) -> date | None:
    try:
        return date(y, m, d)
    except ValueError:
        return None


def parse_event_date(raw: Any) -> DateParseResult:
    if raw is None or (isinstance(raw, float) and raw != raw):
        return DateParseResult(None, "unparseable", rule_code="DATE_UNPARSEABLE")

    if isinstance(raw, datetime):
        return DateParseResult(raw.date(), "clean")
    if isinstance(raw, date):
        return DateParseResult(raw, "clean")

    # Excel serials occasionally appear as ints/floats
    if isinstance(raw, (int, float)) and not isinstance(raw, bool):
        try:
            import pandas as pd

            ts = pd.to_datetime(raw, unit="D", origin="1899-12-30", errors="coerce")
            if ts is not pd.NaT and not pd.isna(ts):
                return DateParseResult(ts.date(), "recoverable", rule_code="DATE_FORMAT_RECOVERED")
        except Exception:  # noqa: BLE001
            pass

    text = clean_string(raw)
    if text is None:
        return DateParseResult(None, "unparseable", rule_code="DATE_UNPARSEABLE")

    m = _ISO.match(text)
    if m:
        dt = _safe_date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
        if dt:
            return DateParseResult(dt, "clean")
        return DateParseResult(None, "unparseable", rule_code="DATE_UNPARSEABLE")

    m = _YMD_SLASH.match(text)
    if m:
        dt = _safe_date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
        if dt:
            return DateParseResult(dt, "recoverable", rule_code="DATE_FORMAT_RECOVERED")
        return DateParseResult(None, "unparseable", rule_code="DATE_UNPARSEABLE")

    m = _SLASH.match(text)
    if m:
        a, b, y = int(m.group(1)), int(m.group(2)), int(m.group(3))
        if a > 12 and b <= 12:
            dt = _safe_date(y, b, a)
            if dt:
                return DateParseResult(dt, "recoverable_dmy", rule_code="DATE_FORMAT_RECOVERED")
            return DateParseResult(None, "unparseable", rule_code="DATE_UNPARSEABLE")
        if b > 12 and a <= 12:
            dt = _safe_date(y, a, b)
            if dt:
                return DateParseResult(dt, "recoverable_mdy", rule_code="DATE_FORMAT_RECOVERED")
            return DateParseResult(None, "unparseable", rule_code="DATE_UNPARSEABLE")
        if a <= 12 and b <= 12:
            mdy = _safe_date(y, a, b)
            dmy = _safe_date(y, b, a)
            return DateParseResult(
                None,
                "ambiguous",
                mdy_candidate=mdy,
                dmy_candidate=dmy,
                rule_code="DATE_AMBIGUOUS_SLASH",
            )
        return DateParseResult(None, "unparseable", rule_code="DATE_UNPARSEABLE")

    m = _MON_DD_YYYY.match(text)
    if m:
        mon = _MONTHS[m.group(1)[:3].lower()]
        dt = _safe_date(int(m.group(3)), mon, int(m.group(2)))
        if dt:
            return DateParseResult(dt, "recoverable", rule_code="DATE_FORMAT_RECOVERED")
        return DateParseResult(None, "unparseable", rule_code="DATE_UNPARSEABLE")

    m = _DD_MON_YYYY.match(text)
    if m:
        mon = _MONTHS[m.group(2)[:3].lower()]
        dt = _safe_date(int(m.group(3)), mon, int(m.group(1)))
        if dt:
            return DateParseResult(dt, "recoverable", rule_code="DATE_FORMAT_RECOVERED")
        return DateParseResult(None, "unparseable", rule_code="DATE_UNPARSEABLE")

    return DateParseResult(None, "unparseable", rule_code="DATE_UNPARSEABLE")
