from __future__ import annotations

import json
import re
from itertools import product
from math import prod
from pathlib import Path
from typing import Any


# 所有角色共用的真实摄影画质前缀，不随角色变量改变。
IMAGE_QUALITY_PREFIX = (
    "真实人类电影实拍质感，单反相机原片直出，必须像真实摄影照片。"
    "严禁二次元、动漫、漫画、2.5D厚涂、3D渲染、CG、游戏建模、磨皮美颜和塑料皮肤。"
    "保留真实毛孔、自然肤色过渡、细微皮肤纹理与面部细绒毛，不做过度修饰。"
    "正面平视胸像，人物正对镜头，双眼直视镜头，头部端正；头发不得遮挡眉毛和眼睛。"
    "使用柔和、均匀的窗边自然漫反射光，背景简洁、浅灰色并充分虚化。"
    "竖屏9:16构图，85mm人像镜头，f/1.8浅景深，富士色彩，轻微自然底片颗粒，8K细节。"
)


def normalize_prompt_text(text: str) -> str:
    """清理多余空格和换行，不改变英文单词之间的必要空格。"""
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"[ \t\u3000]+", " ", text)
    text = re.sub(r" *\n *", "\n", text)
    text = re.sub(r" +([，。；：！？、])", r"\1", text)
    return text.strip()


def load_character_config(path: str | Path) -> dict[str, Any]:
    """读取角色 JSON 配置，并检查固定设定和变量结构。"""
    config_path = Path(path)
    if not config_path.is_file():
        raise FileNotFoundError(f"找不到角色配置：{config_path}")

    with config_path.open("r", encoding="utf-8") as file:
        config = json.load(file)

    # 兼容旧角色配置，后续新配置统一使用 character_core。
    if "character_core" not in config and "fixed_prompt" in config:
        config["character_core"] = config["fixed_prompt"]

    required = (
        "character_id",
        "display_name",
        "character_core",
        "negative_constraints",
        "variation_axes",
    )
    missing = [key for key in required if key not in config]
    if missing:
        raise ValueError(f"角色配置缺少字段：{', '.join(missing)}")

    if not isinstance(config["character_core"], str) or not config["character_core"].strip():
        raise ValueError("character_core 必须是非空字符串。")
    if not isinstance(config["negative_constraints"], str):
        raise ValueError("negative_constraints 必须是字符串。")

    config["character_core"] = normalize_prompt_text(config["character_core"])
    config["negative_constraints"] = normalize_prompt_text(config["negative_constraints"])

    axes = config["variation_axes"]
    if not isinstance(axes, dict) or not axes:
        raise ValueError("variation_axes 必须是非空对象。")

    cleaned_axes: dict[str, list[str]] = {}
    for axis_name, values in axes.items():
        if not isinstance(values, list) or not values:
            raise ValueError(f"变化维度 {axis_name} 必须配置非空数组。")
        if not all(isinstance(value, str) and value.strip() for value in values):
            raise ValueError(f"变化维度 {axis_name} 中的每个选项都必须是非空字符串。")
        cleaned_axes[axis_name] = [normalize_prompt_text(value) for value in values]

    config["variation_axes"] = cleaned_axes
    return config


def build_candidate_prompt(config: dict[str, Any], index: int) -> tuple[str, dict[str, str]]:
    """按索引组合候选细节；画质前缀和角色核心设定始终固定。"""
    axes = config["variation_axes"]
    axis_names = list(axes)
    axis_values = [axes[name] for name in axis_names]

    selected: tuple[str, ...] | None = None
    for current_index, combination in enumerate(product(*axis_values)):
        if current_index == index:
            selected = combination
            break

    if selected is None:
        raise ValueError(f"候选编号 {index} 超出角色配置可组合的变化数量。")

    profile = {name: value for name, value in zip(axis_names, selected)}
    variation_text = "\n".join(
        f"- {name}：{value}" for name, value in profile.items()
    )

    prompt = (
        f"{IMAGE_QUALITY_PREFIX}\n\n"
        f"【角色】{config['display_name']}\n"
        f"【固定人物设定】\n{config['character_core']}\n\n"
        "【本张候选的有限变化】\n"
        f"{variation_text}\n"
        "只允许改变以上列出的细节。年龄观感、脸型骨相、眉眼神态、服装、"
        "发型基本结构、摄影构图和世界观必须保持角色固定设定，不得自行发挥。\n\n"
        f"【必须遵守的排除项】\n{config['negative_constraints']}\n\n"
        "生成一张独立完整的单人正面胸像定妆照。人物面部和双肩完整清晰，"
        "画面中只能有一个人物；不得生成拼图、九宫格、分镜板、文字、边框或水印。"
    )
    return normalize_prompt_text(prompt), profile


def build_candidate_prompts(config: dict[str, Any], count: int) -> list[dict[str, Any]]:
    """生成指定数量的独立候选提示词，并提前检查变量组合数量。"""
    if count < 1:
        raise ValueError("候选数量必须至少为 1。")

    combination_count = prod(len(values) for values in config["variation_axes"].values())
    if count > combination_count:
        raise ValueError(
            f"请求生成 {count} 张，但当前角色配置只有 {combination_count} 种变量组合。"
        )

    prompts = []
    for index in range(count):
        prompt, profile = build_candidate_prompt(config, index)
        prompts.append(
            {
                "candidate_index": index + 1,
                "prompt": prompt,
                "profile": profile,
            }
        )
    return prompts
