import json
from pathlib import Path

from src.prompt_builder import build_candidate_prompts, load_character_config

CONFIG_PATH = Path("config/characters/er_shixiong.json")


def test_character_config_loads():
    config = load_character_config(CONFIG_PATH)
    assert config["character_id"] == "er_shixiong"
    assert config["display_name"] == "二师兄"


def test_candidate_prompts_are_unique_and_keep_fixed_constraints():
    config = load_character_config(CONFIG_PATH)
    prompts = build_candidate_prompts(config, 25)

    assert len(prompts) == 25
    assert len({item["prompt"] for item in prompts}) == 25
    assert all("18～19 岁" in item["prompt"] for item in prompts)
    assert all("素白" in item["prompt"] for item in prompts)
    assert all("九宫格" in item["prompt"] for item in prompts)


def test_candidate_count_cannot_exceed_variation_combinations():
    config = load_character_config(CONFIG_PATH)
    combination_count = 1
    for values in config["variation_axes"].values():
        combination_count *= len(values)

    prompts = build_candidate_prompts(config, combination_count)
    assert len(prompts) == combination_count
