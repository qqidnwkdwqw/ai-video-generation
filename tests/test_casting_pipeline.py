import base64
import builtins
import json
from io import BytesIO
from pathlib import Path
from types import SimpleNamespace

import pytest

from src.casting_pipeline import generate_casting
from src.prompt_builder import IMAGE_QUALITY_PREFIX
from src.settings import Settings

CONFIG_PATH = Path("config/characters/er_shixiong.json")


@pytest.mark.asyncio
async def test_dry_run_prints_25_prompts_without_api_credentials(capsys, monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("IMAGE_API_KEY", raising=False)

    result = await generate_casting(
        character_config_path=CONFIG_PATH,
        count=25,
        dry_run=True,
    )

    output = capsys.readouterr().out
    assert result is None
    assert output.count('"candidate_index"') == 25
    assert IMAGE_QUALITY_PREFIX in output
    assert "18～19 岁" in output
    assert "嘴角右侧" in output
    assert "左眼下方" in output
    assert "眼距略宽" in output
    assert '"prompt_en"' in output
    assert "Photorealistic live-action" in output


@pytest.mark.asyncio
async def test_dry_run_does_not_import_openai(capsys, monkeypatch):
    original_import = builtins.__import__

    def block_openai_import(name, *args, **kwargs):
        if name == "openai" or name.startswith("openai."):
            raise AssertionError("Dry-run 不应导入 OpenAI SDK。")
        return original_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", block_openai_import)
    await generate_casting(
        character_config_path=CONFIG_PATH,
        count=1,
        dry_run=True,
    )
    assert '"candidate_index": 1' in capsys.readouterr().out


def _png_bytes() -> bytes:
    from PIL import Image

    output = BytesIO()
    Image.new("RGB", (1024, 1536), "white").save(output, format="PNG")
    return output.getvalue()


class FakeImages:
    def __init__(self, image_bytes: bytes):
        self.image_bytes = image_bytes
        self.prompts = []

    async def generate(self, **kwargs):
        self.prompts.append(kwargs["prompt"])
        return SimpleNamespace(
            data=[SimpleNamespace(b64_json=base64.b64encode(self.image_bytes).decode("ascii"))]
        )


class FakeClient:
    def __init__(self, image_bytes: bytes):
        self.images = FakeImages(image_bytes)
        self.closed = False

    async def close(self):
        self.closed = True


@pytest.mark.asyncio
async def test_dry_run_supports_more_than_25_candidates(capsys):
    result = await generate_casting(
        character_config_path=CONFIG_PATH,
        count=40,
        dry_run=True,
    )
    output = capsys.readouterr().out

    assert result is None
    assert output.count('"candidate_index"') == 40
    assert '"variation_round": 2' in output
    assert "独立重采样" in output


@pytest.mark.asyncio
async def test_casting_pipeline_saves_images_and_run_metadata(tmp_path, monkeypatch):
    image_bytes = _png_bytes()
    fake_client = FakeClient(image_bytes)
    settings = SimpleNamespace(
        assets_root=tmp_path,
        image_model="mock-image-model",
        image_size="1024x1536",
        image_quality="high",
        image_prompt_language="zh",
        image_concurrency=2,
        max_retries=0,
        create_image_client=lambda: fake_client,
    )
    monkeypatch.setattr(Settings, "from_env", lambda: settings)

    run_dir = await generate_casting(
        character_config_path=CONFIG_PATH,
        count=2,
        concurrency=2,
        start_index=25,
    )

    candidates = sorted((run_dir / "candidates").glob("*.png"))
    exports = sorted((run_dir / "exports" / "9x16").glob("*.png"))
    manifest = [
        json.loads(line)
        for line in (run_dir / "manifest.jsonl").read_text(encoding="utf-8").splitlines()
    ]
    run_config = json.loads((run_dir / "run_config.json").read_text(encoding="utf-8"))
    latest = json.loads(
        (run_dir.parent / "latest_run.json").read_text(encoding="utf-8")
    )

    assert [path.name for path in candidates] == ["candidate_026.png", "candidate_027.png"]
    assert len(exports) == 2
    assert len(manifest) == 2
    assert run_config["requested_count"] == 2
    assert run_config["variation_start_index"] == 25
    assert run_config["variation_combination_count"] == 25
    assert run_config["status"] == "completed"
    assert run_config["success_count"] == 2
    assert latest["run_id"] == run_dir.name
    assert latest["status"] == "completed"
    assert all(item["status"] == "success" for item in manifest)
    assert all("独立重采样" in item["prompt"] for item in manifest)
    assert len(fake_client.images.prompts) == 2
    assert fake_client.closed
