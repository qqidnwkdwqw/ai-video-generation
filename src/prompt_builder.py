from __future__ import annotations

import json
from itertools import product
from pathlib import Path
from typing import Any


def load_character_config(path: str | Path) -> dict[str, Any]:
    """读取角色 JSON 配置，并检查必需字段。"""
    config_path = Path(path)
    if not config_path.is_file():
        raise FileNotFoundError(f"找不到角色配置：{config_path}")

    with config_path.open("r", encoding="utf-8") as file:
        config = json.load(file)

    required = ("character_id", "display_name", "fixed_prompt", "negative_constraints", "variation_axes")
    missing = [key for key in required if key not in config]
    if missing:
        raise ValueError(f"角色配置缺少字段：{', '.join(missing)}")

    axes = config["variation_axes"]
    if not isinstance(axes, dict) or not axes:
        raise ValueError("variation_axes 必须是非空对象。")
    for axis_name, values in axes.items():
        if not isinstance(values, list) or not values:
            raise ValueError(f"变化维度 {axis_name} 必须配置非空数组。")

    return config


def build_candidate_prompt(config: dict[str, Any], index: int) -> tuple[str, dict[str, str]]:
    """按索引组合外貌记忆点，不改变角色的固定审美约束。"""
    axes = config["variation_axes"]
    axis_names = list(axes)
    axis_values = [axes[name] for name in axis_names]
    combinations = product(*axis_values)

    selected: tuple[str, ...] | None = None
    for current_index, combination in enumerate(combinations):
        if current_index == index:
            selected = combination
            break

    if selected is None:
        raise ValueError(f"候选编号 {index} 超出角色配置可组合的变化数量。")

    profile = {name: value for name, value in zip(axis_names, selected)}
    variation_text = "\n".join(f"- {name}：{value}" for name, value in profile.items())

    prompt = (
        f"角色：{config['display_name']}。\n"
        f"{config['fixed_prompt']}\n\n"
        f"本张候选图的细节变量（只允许在这些细节上变化）：\n"
        f"{variation_text}\n\n"
        f"必须遵守的排除项：{config['negative_constraints']}\n\n"
        "生成一张独立完整的单人竖屏电影定妆照。画面中只能有一个人物，"
        "人物面部清晰完整，不能生成拼图、九宫格、分镜板、文字、边框或水印。"
    )
    return prompt, profile


def build_candidate_prompts(config: dict[str, Any], count: int) -> list[dict[str, Any]]:
    """生成指定数量的独立候选提示词。"""
    if count < 1:
        raise ValueError("候选数量必须至少为 1。")

    prompts = []
    for index in range(count):
        prompt, profile = build_candidate_prompt(config, index)
        prompts.append({"candidate_index": index + 1, "prompt": prompt, "profile": profile})
    return prompts
