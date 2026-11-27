from __future__ import annotations

from pathlib import Path


def test_export_script_exists():
    root = Path(__file__).resolve().parents[2]
    path = root / "src" / "geography" / "export" / "gold_to_adls.py"
    assert path.is_file()
    text = path.read_text(encoding="utf-8")
    assert "gold_store_population" in text
    assert "EXPORT ONLY" in text or "Export only" in text or "export" in text.lower()
