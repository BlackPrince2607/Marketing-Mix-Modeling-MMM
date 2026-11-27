"""Parse spend / measure amounts into Decimal(18,2)-style values.

Strips $, commas, and CAD tokens. Does not apply FX or invent defaults.
Statuses: clean | recoverable | unparseable | missing (with rule_code when needed).
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from typing import Any

_CLEAN = re.compile(r"[$,\s]")
_CAD = re.compile(r"CAD", re.I)


@dataclass(frozen=True)
class MoneyParseResult:
    value: Decimal | None
    status: str  # clean | recoverable | unparseable | missing
    rule_code: str | None = None


def parse_money(raw: Any) -> MoneyParseResult:
    """Parse a raw Bronze measure into a quantized Decimal or None."""
    if raw is None or (isinstance(raw, float) and raw != raw):
        return MoneyParseResult(None, "missing", rule_code="MEASURE_MISSING")
    if isinstance(raw, bool):
        return MoneyParseResult(None, "unparseable", rule_code="MEASURE_UNPARSEABLE")
    if isinstance(raw, (int, float, Decimal)):
        try:
            if isinstance(raw, float) and (raw != raw or raw in (float("inf"), float("-inf"))):
                return MoneyParseResult(None, "unparseable", rule_code="MEASURE_UNPARSEABLE")
            val = Decimal(str(raw))
            if not val.is_finite():
                return MoneyParseResult(None, "unparseable", rule_code="MEASURE_UNPARSEABLE")
            return MoneyParseResult(val.quantize(Decimal("0.01")), "clean")
        except (InvalidOperation, ValueError, OverflowError):
            return MoneyParseResult(None, "unparseable", rule_code="MEASURE_UNPARSEABLE")

    text = str(raw).strip()
    if text == "" or text.lower() in {"nan", "none", "inf", "-inf", "+inf"}:
        return MoneyParseResult(None, "missing" if text == "" or text.lower() in {"nan", "none"} else "unparseable",
                                rule_code="MEASURE_MISSING" if text == "" or text.lower() in {"nan", "none"} else "MEASURE_UNPARSEABLE")

    had_fmt = bool(_CAD.search(text) or "$" in text or "," in text)
    cleaned = _CAD.sub("", text)
    cleaned = _CLEAN.sub("", cleaned)
    try:
        val = Decimal(cleaned)
        if not val.is_finite():
            return MoneyParseResult(None, "unparseable", rule_code="MEASURE_UNPARSEABLE")
        val = val.quantize(Decimal("0.01"))
    except (InvalidOperation, ValueError, OverflowError):
        return MoneyParseResult(None, "unparseable", rule_code="MEASURE_UNPARSEABLE")
    if had_fmt:
        return MoneyParseResult(val, "recoverable", rule_code="MONEY_FORMAT_RECOVERED")
    return MoneyParseResult(val, "clean")
