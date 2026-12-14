import builtins
from pathlib import Path

import pytest

from src.casting_pipeline import generate_casting
from src.prompt_builder import IMAGE_QUALITY_PREFIX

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
