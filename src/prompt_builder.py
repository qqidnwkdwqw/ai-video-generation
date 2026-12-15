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

IMAGE_QUALITY_PREFIX_EN = (
    "Photorealistic live-action cinematic photography of a real human, straight-out-of-camera DSLR original. "
    "Absolutely no anime, cartoon, manga, 2.5D painterly rendering, 3D render, CGI, game-engine look, "
    "beauty retouching, airbrushed skin, or plastic appearance. Preserve realistic pores, natural skin-tone "
    "transitions, subtle skin texture, and fine facial vellus hair. Front-facing, eye-level chest-up portrait; "
    "the subject faces and looks directly into the camera with a level head; hair must not cover eyebrows or eyes. "
    "Soft, even window-side natural diffused light; simple, softly blurred light-gray background. "
    "Vertical 9:16 composition, 85mm portrait lens, f/1.8 shallow depth of field, Fujifilm color rendering, "
    "subtle natural film grain, 8K detail."
)


def normalize_prompt_text(text: str) -> str:
    """清理多余空格和换行，不改变英文单词之间的必要空格。"""
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"[ \t\u3000]+", " ", text)
    text = re.sub(r" *\n *", "\n", text)
    text = re.sub(r" +([，。；：！？、])", r"\1", text)
    return text.strip()


def load_character_config(path: str | Path) -> dict[str, Any]:
    """读取角色 JSON 配置，并检查中英文固定设定与变量结构。"""
    config_path = Path(path)
    if not config_path.is_file():
        raise FileNotFoundError(f"找不到角色配置：{config_path}")

    with config_path.open("r", encoding="utf-8") as file:
        config = json.load(file)

    if "character_core" not in config and "fixed_prompt" in config:
        config["character_core"] = config["fixed_prompt"]

    required = (
        "character_id",
        "display_name",
        "character_core",
        "character_core_en",
        "negative_constraints",
        "negative_constraints_en",
        "variation_axes",
        "variation_axes_en",
    )
    missing = [key for key in required if key not in config]
    if missing:
        raise ValueError(f"角色配置缺少双语字段：{', '.join(missing)}")

    for field in (
        "character_core",
        "character_core_en",
        "negative_constraints",
        "negative_constraints_en",
    ):
        if not isinstance(config[field], str) or not config[field].strip():
            raise ValueError(f"{field} 必须是非空字符串。")
        config[field] = normalize_prompt_text(config[field])

    axes = config["variation_axes"]
    axes_en = config["variation_axes_en"]
    if not isinstance(axes, dict) or not axes:
        raise ValueError("variation_axes 必须是非空对象。")
    if not isinstance(axes_en, dict) or list(axes_en) != list(axes):
        raise ValueError("variation_axes_en 的维度名称和顺序必须与 variation_axes 完全一致。")

    cleaned_axes: dict[str, list[str]] = {}
    cleaned_axes_en: dict[str, list[str]] = {}
    for axis_name, values in axes.items():
        values_en = axes_en[axis_name]
        if not isinstance(values, list) or not values:
            raise ValueError(f"变化维度 {axis_name} 必须配置非空中文数组。")
        if not isinstance(values_en, list) or len(values_en) != len(values):
            raise ValueError(f"变化维度 {axis_name} 的中英文选项数量不一致。")
        if not all(isinstance(value, str) and value.strip() for value in values):
            raise ValueError(f"变化维度 {axis_name} 中存在空的中文选项。")
        if not all(isinstance(value, str) and value.strip() for value in values_en):
            raise ValueError(f"变化维度 {axis_name} 中存在空的英文选项。")
        cleaned_axes[axis_name] = [normalize_prompt_text(value) for value in values]
        cleaned_axes_en[axis_name] = [normalize_prompt_text(value) for value in values_en]

    config["variation_axes"] = cleaned_axes
    config["variation_axes_en"] = cleaned_axes_en
    return config


def _build_candidate_prompt_language(
    config: dict[str, Any],
    index: int,
    language: str,
) -> tuple[str, dict[str, str]]:
    if language not in {"zh", "en"}:
        raise ValueError("提示词语言只支持 zh 或 en。")

    axes_key = "variation_axes" if language == "zh" else "variation_axes_en"
    axes = config[axes_key]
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
    variation_text = "\n".join(f"- {name}: {value}" for name, value in profile.items())

    if language == "zh":
        prompt = (
            f"{IMAGE_QUALITY_PREFIX}\n\n"
            f"【角色】{config['display_name']}\n"
            f"【固定人物设定】\n{config['character_core']}\n\n"
            "【本张候选的有限变化】\n"
            f"{variation_text}\n"
            "只允许改变以上列出的细节。年龄观感、身份、脸型骨相、眉眼神态、主要服装、"
            "发型基本结构、摄影构图和世界观必须保持角色固定设定，不得自行发挥。\n\n"
            f"【必须遵守的排除项】\n{config['negative_constraints']}\n\n"
            "生成一张独立完整的单人正面胸像定妆照。人物面部和双肩完整清晰，"
            "画面中只能有一个人物；不得生成拼图、九宫格、分镜板、文字、边框或水印。"
        )
    else:
        prompt = (
            f"{IMAGE_QUALITY_PREFIX_EN}\n\n"
            f"Character: {config['display_name']}\n"
            f"Fixed character identity:\n{config['character_core_en']}\n\n"
            "Limited variations for this candidate:\n"
            f"{variation_text}\n"
            "Only change the details explicitly listed above. Preserve the character's age appearance, "
            "identity, facial structure, expression, main outfit, fundamental hairstyle, camera framing, "
            "and world setting exactly as defined. Do not improvise additional changes.\n\n"
            f"Mandatory negative constraints:\n{config['negative_constraints_en']}\n\n"
            "Generate one independent, complete, single-person frontal chest-up character casting portrait. "
            "Keep the full face and both shoulders clearly visible. Show exactly one person; no collage, "
            "contact sheet, storyboard grid, text, border, or watermark."
        )

    return normalize_prompt_text(prompt), profile


def build_candidate_prompt(config: dict[str, Any], index: int) -> tuple[str, dict[str, str]]:
    """生成中文候选提示词，保留原有函数接口以兼容现有调用。"""
    return _build_candidate_prompt_language(config, index, "zh")


def build_candidate_prompts(
    config: dict[str, Any],
    count: int,
    start_index: int = 0,
) -> list[dict[str, Any]]:
    """生成指定数量的双语候选提示词；超过变量组合数时从头循环并标记重采样轮次。"""
    if not 1 <= count <= 100:
        raise ValueError("单次候选数量必须在 1～100 之间。")
    if start_index < 0:
        raise ValueError("start_index 不能小于 0。")

    combination_count = prod(len(values) for values in config["variation_axes"].values())
    prompts = []

    for offset in range(count):
        global_index = start_index + offset
        variation_index = global_index % combination_count
        variation_round = global_index // combination_count

        prompt, profile = _build_candidate_prompt_language(
            config, variation_index, "zh"
        )
        prompt_en, profile_en = _build_candidate_prompt_language(
            config, variation_index, "en"
        )

        # 变量组合耗尽后允许随机重采样；明确标记独立样本，避免误认为新变量组合。
        if variation_round:
            prompt += (
                f"\n\n【独立重采样】这是第 {global_index + 1} 张独立候选，"
                "本轮细节组合已在前一轮出现。请重新生成一张独立摄影样本，"
                "允许自然、轻微的拍摄瞬间差异，但必须严格保持同一人物身份、"
                "年龄观感、脸型骨相、五官、发型、服装和正面胸像构图。"
                "不得复制已有图片，不得创造新人物。"
            )
            prompt_en += (
                f"\n\nIndependent resampling instance #{global_index + 1}. "
                "This controlled detail combination has appeared in an earlier round. "
                "Create a fresh independent photographic sample with only subtle natural "
                "capture differences. Preserve exactly the same identity, age appearance, "
                "facial structure, features, hairstyle, outfit, and frontal chest-up framing. "
                "Do not reproduce an existing image or invent another person."
            )

        prompts.append(
            {
                "candidate_index": global_index + 1,
                "variation_index": variation_index + 1,
                "variation_round": variation_round + 1,
                "prompt": prompt,
                "prompt_en": prompt_en,
                "profile": profile,
                "profile_en": profile_en,
            }
        )
    return prompts
