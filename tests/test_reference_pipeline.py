import base64
import json
from pathlib import Path
from types import SimpleNamespace

import pytest
from PIL import Image

from src.look_manager import get_latest_reference_run
from src.reference_pipeline import generate_reference_run
from src.settings import Settings


def png_bytes() -> bytes:
    from io import BytesIO

    output = BytesIO()
    Image.new("RGB", (1024, 1536), "navy").save(output, format="PNG")
    return output.getvalue()


class FakeImages:
    def __init__(self, image_bytes: bytes):
        self.image_bytes = image_bytes
        self.calls = []

    async def edit(self, **kwargs):
        image_file = kwargs["image"]
        image_file.seek(0)
        source_header = image_file.read(8)
        self.calls.append(
            {
                "model": kwargs["model"],
                "prompt": kwargs["prompt"],
                "size": kwargs["size"],
                "quality": kwargs["quality"],
                "n": kwargs["n"],
                "source_header": source_header,
            }
        )
        return SimpleNamespace(
            data=[SimpleNamespace(b64_json=base64.b64encode(self.image_bytes).decode("ascii"))]
        )


class FakeClient:
    def __init__(self, image_bytes: bytes):
        self.images = FakeImages(image_bytes)
        self.closed = False

    async def close(self):
        self.closed = True


def make_character_and_look(tmp_path: Path):
    look_dir = (
        tmp_path
        / "characters"
        / "young_swordsman"
        / "looks"
        / "look_001"
    )
    look_dir.mkdir(parents=True)
    master_path = look_dir / "master.png"
    Image.new("RGB", (1024, 1536), "white").save(master_path)
    character = {
        "character_id": "young_swordsman",
        "display_name": "少年剑修",
        "character_core": "18岁少年剑修，白衣，清冷气质。",
        "character_core_en": "An 18-year-old young swordsman in white.",
        "negative_constraints": "显老、塑料皮肤。",
        "negative_constraints_en": "Mature appearance, plastic skin.",
    }
    look = {
        "look_id": "look_001",
        "display_name": "外观版本 01",
        "look_dir": str(look_dir),
        "master_path": str(master_path),
    }
    (look_dir / "look.json").write_text(
        json.dumps({"look_id": "look_001", "master_file": "master.png"}),
        encoding="utf-8",
    )
    return character, look


def mock_settings(tmp_path: Path, fake_client: FakeClient):
    return SimpleNamespace(
        assets_root=tmp_path,
        image_model="gpt-image-2.5-flare",
        image_size="1024x1536",
        image_quality="high",
        image_prompt_language="zh",
        image_concurrency=2,
        max_retries=0,
        create_image_client=lambda: fake_client,
    )


@pytest.mark.asyncio
async def test_reference_variations_use_master_and_save_complete_run(tmp_path, monkeypatch):
    character, look = make_character_and_look(tmp_path)
    fake_client = FakeClient(png_bytes())
    monkeypatch.setattr(Settings, "from_env", lambda: mock_settings(tmp_path, fake_client))

    result = await generate_reference_run(
        character,
        look,
        mode="variations",
        count=3,
        concurrency=2,
    )

    run_dir = Path(result["run_dir"])
    candidates = sorted((run_dir / "candidates").glob("*.png"))
    exports = sorted((run_dir / "exports" / "9x16").glob("*.png"))
    manifest = [
        json.loads(line)
        for line in (run_dir / "manifest.jsonl").read_text(encoding="utf-8").splitlines()
    ]
    config = json.loads((run_dir / "run_config.json").read_text(encoding="utf-8"))

    assert result["status"] == "completed"
    assert result["success_count"] == 3
    assert len(candidates) == 3
    assert len(exports) == 3
    assert len(manifest) == 3
    assert config["source_master"] == look["master_path"]
    assert all(item["status"] == "success" for item in manifest)
    assert all(item["source_master"] == look["master_path"] for item in manifest)
    assert all(item["prompt_en"] for item in manifest)
    assert len(fake_client.images.calls) == 3
    assert all(call["source_header"] == b"\x89PNG\r\n\x1a\n" for call in fake_client.images.calls)
    assert fake_client.closed

    latest, latest_images = get_latest_reference_run(
        tmp_path, "young_swordsman", "look_001", "variations"
    )
    assert latest["run_id"] == result["run_id"]
    assert len(latest_images) == 3


@pytest.mark.asyncio
async def test_multiview_generation_saves_each_selected_angle(tmp_path, monkeypatch):
    character, look = make_character_and_look(tmp_path)
    fake_client = FakeClient(png_bytes())
    monkeypatch.setattr(Settings, "from_env", lambda: mock_settings(tmp_path, fake_client))

    result = await generate_reference_run(
        character,
        look,
        mode="views",
        count=0,
        angles=["left_45", "back"],
        count_per_angle=2,
        concurrency=2,
    )

    run_dir = Path(result["run_dir"])
    names = sorted(path.name for path in (run_dir / "candidates").glob("*.png"))
    manifest = [
        json.loads(line)
        for line in (run_dir / "manifest.jsonl").read_text(encoding="utf-8").splitlines()
    ]

    assert result["requested_count"] == 4
    assert result["success_count"] == 4
    assert names == ["back_001.png", "back_002.png", "left_45_001.png", "left_45_002.png"]
    assert {item["angle"] for item in manifest} == {"left_45", "back"}
    assert any("左侧" in item["prompt"] for item in manifest)
    assert any("背对镜头" in item["prompt"] for item in manifest)
    assert len(fake_client.images.calls) == 4
    assert fake_client.closed


@pytest.mark.asyncio
async def test_missing_api_key_still_records_failed_run(tmp_path, monkeypatch):
    character, look = make_character_and_look(tmp_path)
    settings = mock_settings(tmp_path, FakeClient(png_bytes()))

    def fail_client():
        raise RuntimeError("缺少 IMAGE_API_KEY")

    settings.create_image_client = fail_client
    monkeypatch.setattr(Settings, "from_env", lambda: settings)

    result = await generate_reference_run(
        character,
        look,
        mode="variations",
        count=2,
    )

    run_dir = Path(result["run_dir"])
    manifest = [
        json.loads(line)
        for line in (run_dir / "manifest.jsonl").read_text(encoding="utf-8").splitlines()
    ]
    assert result["status"] == "failed"
    assert result["failure_count"] == 2
    assert all("缺少 IMAGE_API_KEY" in item["error"] for item in manifest)
    assert (look["master_path"] and Path(look["master_path"]).is_file())


@pytest.mark.asyncio
async def test_reference_generation_rejects_unknown_angle(tmp_path):
    character, look = make_character_and_look(tmp_path)
    with pytest.raises(ValueError, match="不支持的拍摄角度"):
        await generate_reference_run(
            character,
            look,
            mode="views",
            count=0,
            angles=["unknown"],
            count_per_angle=1,
        )
