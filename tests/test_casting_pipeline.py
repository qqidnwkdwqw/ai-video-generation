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
