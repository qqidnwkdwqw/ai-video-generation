import re
from pathlib import Path

import pytest

from src.prompt_builder import (
    IMAGE_QUALITY_PREFIX,
    IMAGE_QUALITY_PREFIX_EN,
    build_candidate_prompts,
    load_character_config,
    normalize_prompt_text,
)

CONFIG_PATH = Path("config/characters/er_shixiong.json")


def test_character_config_loads_fixed_core_and_separate_variations():
    config = load_character_config(CONFIG_PATH)
    assert config["character_id"] == "er_shixiong"
    assert config["display_name"] == "二师兄"
    assert "18～19 岁" in config["character_core"]
    assert "variation_axes" in config
    assert "facial_memory_detail" in config["variation_axes"]
    assert "character_core_en" in config
    assert "variation_axes_en" in config


def test_prompt_normalization_removes_accidental_spacing():
    text = "真实摄影  ，  85mm  f/1.8\n  皮肤纹理\t\t清晰"
    normalized = normalize_prompt_text(text)

    assert normalized == "真实摄影， 85mm f/1.8\n皮肤纹理 清晰"
    assert "  " not in normalized
    assert "\t" not in normalized


def test_all_25_prompts_share_quality_prefix_and_fixed_character_core():
    config = load_character_config(CONFIG_PATH)
    prompts = build_candidate_prompts(config, 25)

    assert len(prompts) == 25
    assert len({item["prompt"] for item in prompts}) == 25

    for item in prompts:
        prompt = item["prompt"]
        assert prompt.startswith(IMAGE_QUALITY_PREFIX)
        assert "真实人类电影实拍" in prompt
        assert "单反相机原片直出" in prompt
        assert "85mm" in prompt
        assert "9:16" in prompt
        assert "8K" in prompt
        assert "18～19 岁" in prompt
        assert "高岭之花" in prompt
        assert "素白真丝交领长袍" in prompt
        assert "九宫格" in prompt
        assert item["prompt_en"].startswith(IMAGE_QUALITY_PREFIX_EN)
        assert "real human" in item["prompt_en"].lower()
        assert "18–19" in item["prompt_en"]
        assert "no collage" in item["prompt_en"].lower()
        assert len(item["profile_en"]) == len(item["profile"])
        assert "  " not in prompt
        assert "\t" not in prompt
        assert re.search(r" +[，。；：！？、]", prompt) is None


def test_first_three_candidates_change_requested_facial_memory_points():
    config = load_character_config(CONFIG_PATH)
    prompts = build_candidate_prompts(config, 3)

    facial_profiles = [
        item["profile"]["facial_memory_detail"]
        for item in prompts
    ]

    assert len(set(facial_profiles)) == 3
    assert "嘴角右侧" in facial_profiles[0]
    assert "左眼下方" in facial_profiles[1]
    assert "眼距略宽" in facial_profiles[2]


def test_candidate_count_can_exceed_25_with_independent_resampling():
    config = load_character_config(CONFIG_PATH)
    prompts = build_candidate_prompts(config, 50)

    assert len(prompts) == 50
    assert prompts[0]["variation_round"] == 1
    assert prompts[24]["variation_round"] == 1
    assert prompts[25]["variation_round"] == 2
    assert prompts[25]["candidate_index"] == 26
    assert prompts[25]["variation_index"] == 1
    assert "独立重采样" in prompts[25]["prompt"]
    assert "Independent resampling" in prompts[25]["prompt_en"]
    assert prompts[0]["prompt"] != prompts[25]["prompt"]


def test_candidate_generation_supports_continuation_offset():
    config = load_character_config(CONFIG_PATH)
    prompts = build_candidate_prompts(config, 3, start_index=25)

    assert [item["candidate_index"] for item in prompts] == [26, 27, 28]
    assert all(item["variation_round"] == 2 for item in prompts)


def test_candidate_count_is_limited_to_100_per_run():
    config = load_character_config(CONFIG_PATH)
    with pytest.raises(ValueError, match="1～100"):
        build_candidate_prompts(config, 101)
