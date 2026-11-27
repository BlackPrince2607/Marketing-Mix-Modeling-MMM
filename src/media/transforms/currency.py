"""Currency code normalization only — no FX conversion, no silent CAD default."""
from __future__ import annotations

from typing import Any

from media.transforms.strings import clean_string, fold_key

# Alias normalize only — no FX, no silent default CAD.
_CURRENCY_ALIASES = {
    "cad": "CAD",
    "cdn": "CAD",
    "c$": "CAD",
    "canadian dollar": "CAD",
    "usd": "USD",
    "us$": "USD",
    "eur": "EUR",
}


def normalize_currency(raw: Any) -> tuple[str | None, str]:
    """Return (std_code, status) where status is clean|recoverable|missing|unknown."""
    text = clean_string(raw)
    if text is None:
        return None, "missing"
    key = fold_key(text)
    assert key is not None
    if key in _CURRENCY_ALIASES:
        std = _CURRENCY_ALIASES[key]
        return std, ("clean" if text == std else "recoverable")
    if len(text) == 3 and text.isalpha():
        return text.upper(), ("clean" if text.isupper() else "recoverable")
    return text, "unknown"
