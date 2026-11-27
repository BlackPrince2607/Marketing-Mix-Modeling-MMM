"""String cleanup helpers shared by alias resolution and parsers."""
from __future__ import annotations

import re
from typing import Any


_WS = re.compile(r"\s+")


def clean_string(value: Any) -> str | None:
    """Trim, collapse whitespace; treat blank/NaN tokens as None."""
    if value is None:
        return None
    if isinstance(value, float) and value != value:  # NaN
        return None
    text = str(value).strip()
    if text == "" or text.lower() in {"nan", "none", "<na>", "nat"}:
        return None
    return _WS.sub(" ", text)


def fold_key(value: str | None) -> str | None:
    """Casefold key for alias-map lookups."""
    cleaned = clean_string(value)
    if cleaned is None:
        return None
    return cleaned.casefold()
