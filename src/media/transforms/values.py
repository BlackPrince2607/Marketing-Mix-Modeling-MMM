"""Native Python value coercion for Bronze cell values (pandas-safe)."""
from __future__ import annotations

from typing import Any

import pandas as pd


def to_native(v: Any) -> Any:
    """Convert pandas/numpy scalars to plain Python; NaN → None."""
    if pd.isna(v):
        return None
    if hasattr(v, "item"):
        try:
            return v.item()
        except Exception:  # noqa: BLE001
            return v
    return v
