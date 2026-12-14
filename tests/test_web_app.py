import json

import pytest
from fastapi.testclient import TestClient

from src import web_app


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


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(web_app, "CHARACTER_CONFIG_DIR", tmp_path)
    return TestClient(web_app.app)


def test_home_page_and_health_endpoint(client):
    page = client.get("/")
    assert page.status_code == 200
    assert "AI Character Studio" in page.text
    assert "不是生成侧面或背面" in page.text
    assert "Look ID" in page.text
    assert "IMAGE_PROMPT_LANGUAGE" in page.text
    assert "latest_run.json" in page.text
    assert client.get("/api/health").json()["status"] == "ok"


def test_save_list_and_preview_character(client):
    response = client.post(
        "/api/characters/save",
        json={"config": sample_config(), "overwrite": False},
    )
    assert response.status_code == 200
    assert response.json()["character_id"] == "young_swordsman"

    characters = client.get("/api/characters").json()
    assert characters[0]["display_name"] == "少年剑修"

    preview = client.post(
        "/api/characters/young_swordsman/preview",
        json={"count": 25},
    )
    assert preview.status_code == 200
    assert preview.json()["count"] == 25
    assert len(preview.json()["prompts"]) == 25
    assert "prompt_en" in preview.json()["prompts"][0]


def test_save_rejects_overwrite_without_explicit_permission(client):
    client.post("/api/characters/save", json={"config": sample_config()})
    response = client.post("/api/characters/save", json={"config": sample_config()})
    assert response.status_code == 409


def test_preview_rejects_unsafe_character_id(client):
    response = client.post(
        "/api/characters/../outside/preview",
        json={"count": 1},
    )
    assert response.status_code in {404, 405}



def test_visual_inspection_api_and_button_are_removed(client):
    response = client.post("/api/characters/er_shixiong/inspect-latest", json={})
    assert response.status_code == 404

    page = client.get("/")
    assert "inspectBtn" not in page.text
    assert "AI质检最近一轮" not in page.text
