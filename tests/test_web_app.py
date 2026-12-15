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
    assert "多角度素材生成" in page.text
    assert "尚未开放" in page.text
    assert "角色称号 / 名称" in page.text
    assert 'id="characterId"' not in page.text
    assert "latest_run.json" in page.text
    assert "预览不会写入文件" in page.text
    assert "tree-list" in page.text
    assert client.get("/api/health").json()["status"] == "ok"


def test_save_list_and_preview_character(client):
    response = client.post(
        "/api/characters/save",
        json={"config": sample_config(), "overwrite": False},
    )
    assert response.status_code == 200
    assert response.json()["character_id"] == "shaonianjianxiu"

    characters = client.get("/api/characters").json()
    assert characters[0]["display_name"] == "少年剑修"

    preview = client.post(
        "/api/characters/shaonianjianxiu/preview",
        json={"count": 25},
    )
    assert preview.status_code == 200
    assert preview.json()["count"] == 25
    assert len(preview.json()["prompts"]) == 25
    assert "prompt_en" in preview.json()["prompts"][0]


def test_save_assigns_suffix_when_role_name_is_reused(client):
    first = client.post("/api/characters/save", json={"config": sample_config()})
    second = client.post("/api/characters/save", json={"config": sample_config()})

    assert first.status_code == 200
    assert second.status_code == 200
    assert first.json()["character_id"] == "shaonianjianxiu"
    assert second.json()["character_id"] == "shaonianjianxiu_2"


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


def test_reference_run_history_can_be_browsed(client):
    app_client, config_dir, assets_root = client
    save_test_character(config_dir)
    make_casting_candidate(assets_root)
    created = app_client.post(
        "/api/characters/young_swordsman/looks",
        json={"source_run_id": RUN_ID, "source_file_name": "candidate_001.png"},
    )
    assert created.status_code == 200

    look_dir = (
        assets_root / "characters" / "young_swordsman" / "looks" / "look_001"
    )
    run_id = "20261215_091000_123456"
    run_dir = look_dir / "views" / run_id
    candidates = run_dir / "candidates"
    candidates.mkdir(parents=True)
    Image.new("RGB", (1024, 1536), "gray").save(candidates / "left_45_001.png")
    (run_dir / "run_config.json").write_text(
        json.dumps(
            {
                "run_id": run_id,
                "requested_count": 1,
                "success_count": 1,
                "failure_count": 0,
                "status": "completed",
            }
        ),
        encoding="utf-8",
    )

    history = app_client.get(
        "/api/characters/young_swordsman/looks/look_001/runs?mode=views"
    )
    assert history.status_code == 200
    assert history.json()["runs"][0]["run_id"] == run_id

    detail = app_client.get(
        f"/api/characters/young_swordsman/looks/look_001/runs/{run_id}?mode=views"
    )
    assert detail.status_code == 200
    assert detail.json()["images"][0]["file_name"] == "left_45_001.png"
    assert app_client.get(detail.json()["images"][0]["url"]).status_code == 200
