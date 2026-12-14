import json
from pathlib import Path

import pytest

from src.character_designer import (
    _extract_json_object,
    character_id_from_name,
    unique_character_id,
    save_character_config,
    validate_character_config,
)


def sample_config():
    return {
        "character_id": "young_swordsman",
        "display_name": "少年剑修",
        "role": "宗门年轻剑修",
        "character_core": "18岁少年剑修，气质清朗。",
        "character_core_en": "An 18-year-old young swordsman with a clear, youthful presence.",
        "negative_constraints": "显老、幼童感、塑料皮肤。",
        "negative_constraints_en": "Mature appearance, childlike appearance, plastic skin.",
        "variation_axes": {
            "hair_detail": ["发丝略整齐", "额前碎发略少", "鬓发更轻柔", "发束略高", "玉冠略窄"],
            "facial_detail": ["右侧嘴角细痣", "左眼下泪痣", "眼距略宽", "面部轮廓更柔和", "眉形更舒展"],
        },
        "variation_axes_en": {
            "hair_detail": ["Slightly neater strands", "Fewer loose forehead strands", "Softer temple strands", "Slightly higher hair tie", "Slightly narrower jade crown"],
            "facial_detail": ["Tiny mole right of the mouth", "Tiny tear mole below the left eye", "Slightly wider eye spacing", "Softer facial contour", "More relaxed eyebrow shape"],
        },
        "design_notes": [],
    }


def test_character_id_is_generated_from_role_name(tmp_path: Path):
    assert character_id_from_name("二师兄") == "ershixiong"
    assert character_id_from_name("小师妹") == "xiaoshimei"
    assert character_id_from_name("大师姐") == "dashijie"
    assert character_id_from_name("师尊") == "shizun"

    # 兼容旧版手动 ID：即使文件名不同，也不能重复创建同名角色。
    (tmp_path / "er_shixiong.json").write_text(
        json.dumps({"display_name": "二师兄"}), encoding="utf-8"
    )
    assert unique_character_id("二师兄", tmp_path) == "ershixiong_2"


def test_extract_json_object_accepts_markdown_fence():
    value = _extract_json_object(chr(96) * 3 + 'json\n{"character_id":"a"}\n' + chr(96) * 3)
    assert value == {"character_id": "a"}


def test_validate_character_config_accepts_complete_bilingual_config():
    config = validate_character_config(sample_config())
    assert config["character_id"] == "young_swordsman"
    assert len(config["variation_axes"]) == 2


def test_validate_character_config_rejects_invalid_id():
    config = sample_config()
    config["character_id"] = "../unsafe"
    with pytest.raises(ValueError, match="character_id"):
        validate_character_config(config)


def test_validate_character_config_rejects_mismatched_translations():
    config = sample_config()
    config["variation_axes_en"]["hair_detail"].pop()
    with pytest.raises(ValueError, match="五个英文选项"):
        validate_character_config(config)


def test_save_character_config_does_not_overwrite_by_default(tmp_path: Path):
    config = sample_config()
    path = save_character_config(config, tmp_path)
    assert path.is_file()
    saved = json.loads(path.read_text(encoding="utf-8"))
    assert saved["display_name"] == "少年剑修"

    with pytest.raises(FileExistsError, match="已存在"):
        save_character_config(config, tmp_path)

    config["display_name"] = "新名字"
    save_character_config(config, tmp_path, overwrite=True)
    saved = json.loads(path.read_text(encoding="utf-8"))
    assert saved["display_name"] == "新名字"
