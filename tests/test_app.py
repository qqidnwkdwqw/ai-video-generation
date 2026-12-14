import json
from pathlib import Path

import pytest

from src.app import resolve_latest_run_dir


def test_resolve_latest_run_dir_reads_latest_pointer(tmp_path: Path):
    run_dir = tmp_path / "characters" / "er_shixiong" / "casting" / "run_001"
    run_dir.mkdir(parents=True)
    latest_file = run_dir.parent / "latest_run.json"
    latest_file.write_text(
        json.dumps({"run_dir": str(run_dir)}, ensure_ascii=False),
        encoding="utf-8",
    )

    assert resolve_latest_run_dir(tmp_path, "er_shixiong") == run_dir


def test_resolve_latest_run_dir_reports_missing_run(tmp_path: Path):
    with pytest.raises(FileNotFoundError, match="还没有找到"):
        resolve_latest_run_dir(tmp_path, "er_shixiong")
