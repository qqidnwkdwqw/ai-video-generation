import json
from pathlib import Path

import pytest
from PIL import Image

from src.look_manager import (
    create_look_from_candidate,
    get_casting_run,
    get_look,
    list_casting_runs,
    list_looks,
)

RUN_ID = "20261215_090000_123456"


def make_candidate(assets_root: Path) -> Path:
    run_dir = (
        assets_root
        / "characters"
        / "young_swordsman"
        / "casting"
        / RUN_ID
    )
    candidates = run_dir / "candidates"
    candidates.mkdir(parents=True)
    Image.new("RGB", (1024, 1536), "white").save(candidates / "candidate_001.png")
    (run_dir / "run_config.json").write_text(
        json.dumps(
            {
                "run_id": RUN_ID,
                "requested_count": 1,
                "success_count": 1,
                "failure_count": 0,
                "status": "completed",
            }
        ),
        encoding="utf-8",
    )
    return candidates / "candidate_001.png"


def test_list_casting_runs_and_get_images(tmp_path: Path):
    source = make_candidate(tmp_path)

    runs = list_casting_runs(tmp_path, "young_swordsman")
    assert len(runs) == 1
    assert runs[0]["run_id"] == RUN_ID
    assert runs[0]["success_count"] == 1

    config, images = get_casting_run(tmp_path, "young_swordsman", RUN_ID)
    assert config["status"] == "completed"
    assert images == [source]


def test_create_look_copies_master_and_preserves_source(tmp_path: Path):
    source = make_candidate(tmp_path)

    look = create_look_from_candidate(
        tmp_path,
        "young_swordsman",
        RUN_ID,
        "candidate_001.png",
    )

    master = Path(look["master_path"])
    metadata = json.loads((master.parent / "look.json").read_text(encoding="utf-8"))

    assert look["look_id"] == "look_001"
    assert look["display_name"] == "外观版本 01"
    assert master.is_file()
    assert source.is_file()
    assert metadata["source_run_id"] == RUN_ID
    assert metadata["source_file_name"] == "candidate_001.png"
    with Image.open(master) as image:
        assert image.size == (1024, 1536)

    assert len(list_looks(tmp_path, "young_swordsman")) == 1
    assert get_look(tmp_path, "young_swordsman", "look_001")["look_id"] == "look_001"


def test_look_ids_increment_and_same_master_cannot_be_registered_twice(tmp_path: Path):
    make_candidate(tmp_path)
    first = create_look_from_candidate(
        tmp_path, "young_swordsman", RUN_ID, "candidate_001.png"
    )

    second_run = (
        tmp_path / "characters" / "young_swordsman" / "casting"
        / "20261215_090001_123456"
    )
    candidates = second_run / "candidates"
    candidates.mkdir(parents=True)
    Image.new("RGB", (1024, 1536), "black").save(candidates / "candidate_002.png")
    (second_run / "run_config.json").write_text(
        json.dumps({"requested_count": 1, "success_count": 1, "failure_count": 0}),
        encoding="utf-8",
    )
    second = create_look_from_candidate(
        tmp_path,
        "young_swordsman",
        second_run.name,
        "candidate_002.png",
    )

    assert first["look_id"] == "look_001"
    assert second["look_id"] == "look_002"
    with pytest.raises(FileExistsError, match="已经登记"):
        create_look_from_candidate(
            tmp_path, "young_swordsman", RUN_ID, "candidate_001.png"
        )


def test_look_manager_rejects_path_traversal_and_missing_files(tmp_path: Path):
    make_candidate(tmp_path)
    with pytest.raises(ValueError, match="批次编号"):
        create_look_from_candidate(
            tmp_path, "young_swordsman", "../outside", "candidate_001.png"
        )
    with pytest.raises(ValueError, match="候选图片"):
        create_look_from_candidate(
            tmp_path, "young_swordsman", RUN_ID, "../../outside.png"
        )
    with pytest.raises(FileNotFoundError):
        get_look(tmp_path, "young_swordsman", "look_001")
