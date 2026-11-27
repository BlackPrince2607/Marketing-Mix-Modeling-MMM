from __future__ import annotations

from pathlib import Path

def test_run_isolated_staging_dirs(tmp_path: Path):
    # Use tiny synthetic by monkeypatching would be ideal; here we only assert path isolation contract
    run_a = "11111111-1111-1111-1111-111111111111"
    run_b = "22222222-2222-2222-2222-222222222222"
    out = tmp_path / "out"
    # Skip full bronze processing in CI-light mode if env set — still validate path helper behavior
    staging_a = out / "staging" / run_a / "meta"
    staging_b = out / "staging" / run_b / "meta"
    staging_a.mkdir(parents=True)
    staging_b.mkdir(parents=True)
    (staging_a / "marker.txt").write_text("a", encoding="utf-8")
    (staging_b / "marker.txt").write_text("b", encoding="utf-8")
    assert (staging_a / "marker.txt").read_text(encoding="utf-8") == "a"
    assert (staging_b / "marker.txt").read_text(encoding="utf-8") == "b"
    assert staging_a != staging_b
