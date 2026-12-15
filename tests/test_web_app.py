import json
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from src import web_app
from src.settings import Settings

RUN_ID = "20261215_090000_123456"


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
    config_dir = tmp_path / "config" / "characters"
    config_dir.mkdir(parents=True)
    assets_root = tmp_path / "assets"
    monkeypatch.setattr(web_app, "CHARACTER_CONFIG_DIR", config_dir)
    monkeypatch.setattr(
        Settings,
        "from_env",
        lambda: SimpleNamespace(assets_root=assets_root),
    )
    return TestClient(web_app.app), config_dir, assets_root


def save_test_character(config_dir: Path):
    (config_dir / "young_swordsman.json").write_text(
        json.dumps(sample_config(), ensure_ascii=False),
        encoding="utf-8",
    )


def make_casting_candidate(assets_root: Path) -> Path:
    run_dir = (
        assets_root
        / "characters"
        / "young_swordsman"
        / "casting"
        / RUN_ID
    )
    candidates = run_dir / "candidates"
    candidates.mkdir(parents=True)
    candidate = candidates / "candidate_001.png"
    Image.new("RGB", (1024, 1536), "white").save(candidate)
    (run_dir / "run_config.json").write_text(
        json.dumps(
            {
                "run_id": RUN_ID,
                "requested_count": 1,
                "success_count": 1,
                "failure_count": 0,
                "status": "completed",
                "started_at": "2026-12-15T09:00:00+08:00",
            }
        ),
        encoding="utf-8",
    )
    return candidate


def test_home_page_and_health_endpoint(client):
    app_client, _, _ = client
    page = app_client.get("/")
    assert page.status_code == 200
    assert "AI Character Studio" in page.text
    assert "本轮生成数量" in page.text
    assert 'id="castingCount"' in page.text
    assert 'id="variationCount"' in page.text
    assert 'id="viewCount"' in page.text
    assert 'value="left_45"' in page.text
    assert 'value="back"' in page.text
    assert "设为新外观 Master" in page.text
    assert "基于 Master 继续生成正面照" in page.text
    assert "尚未开放" not in page.text
    assert 'id="characterId"' not in page.text
    assert "tree-list" in page.text
    assert app_client.get("/api/health").json()["version"] == "0.3.0"


def test_save_list_and_preview_support_more_than_25(client):
    app_client, _, _ = client
    response = app_client.post(
        "/api/characters/save",
        json={"config": sample_config(), "overwrite": False},
    )
    assert response.status_code == 200
    character_id = response.json()["character_id"]
    assert character_id == "shaonianjianxiu"

    characters = app_client.get("/api/characters").json()
    assert characters[0]["display_name"] == "少年剑修"

    preview = app_client.post(
        f"/api/characters/{character_id}/preview",
        json={"count": 50, "start_index": 25},
    )
    assert preview.status_code == 200
    assert preview.json()["count"] == 50
    assert preview.json()["start_index"] == 25
    assert preview.json()["prompts"][0]["candidate_index"] == 26
    assert preview.json()["prompts"][0]["variation_round"] == 2

    too_many = app_client.post(
        f"/api/characters/{character_id}/preview",
        json={"count": 101},
    )
    assert too_many.status_code == 422


def test_save_assigns_suffix_when_role_name_is_reused(client):
    app_client, _, _ = client
    first = app_client.post("/api/characters/save", json={"config": sample_config()})
    second = app_client.post("/api/characters/save", json={"config": sample_config()})

    assert first.status_code == 200
    assert second.status_code == 200
    assert first.json()["character_id"] == "shaonianjianxiu"
    assert second.json()["character_id"] == "shaonianjianxiu_2"


def test_casting_run_history_and_candidate_image_are_accessible(client):
    app_client, config_dir, assets_root = client
    save_test_character(config_dir)
    candidate = make_casting_candidate(assets_root)

    runs = app_client.get("/api/characters/young_swordsman/casting-runs")
    assert runs.status_code == 200
    assert runs.json()["runs"][0]["run_id"] == RUN_ID

    detail = app_client.get(
        f"/api/characters/young_swordsman/casting-runs/{RUN_ID}"
    )
    assert detail.status_code == 200
    assert detail.json()["images"][0]["file_name"] == "candidate_001.png"

    image_response = app_client.get(detail.json()["images"][0]["url"])
    assert image_response.status_code == 200
    assert image_response.headers["content-type"].startswith("image/")
    assert candidate.is_file()


def test_create_master_from_candidate_and_list_look(client):
    app_client, config_dir, assets_root = client
    save_test_character(config_dir)
    make_casting_candidate(assets_root)

    created = app_client.post(
        "/api/characters/young_swordsman/looks",
        json={
            "source_run_id": RUN_ID,
            "source_file_name": "candidate_001.png",
        },
    )
    assert created.status_code == 200
    assert created.json()["look_id"] == "look_001"
    assert created.json()["display_name"] == "外观版本 01"

    looks = app_client.get("/api/characters/young_swordsman/looks")
    assert looks.status_code == 200
    assert looks.json()["looks"][0]["look_id"] == "look_001"

    master_response = app_client.get(looks.json()["looks"][0]["master_url"])
    assert master_response.status_code == 200
    assert master_response.headers["content-type"].startswith("image/")

    duplicate = app_client.post(
        "/api/characters/young_swordsman/looks",
        json={
            "source_run_id": RUN_ID,
            "source_file_name": "candidate_001.png",
        },
    )
    assert duplicate.status_code == 409


def test_create_master_rejects_path_traversal(client):
    app_client, config_dir, assets_root = client
    save_test_character(config_dir)
    make_casting_candidate(assets_root)

    response = app_client.post(
        "/api/characters/young_swordsman/looks",
        json={
            "source_run_id": RUN_ID,
            "source_file_name": "../../outside.png",
        },
    )
    assert response.status_code == 422


def test_variation_endpoint_forwards_user_selected_count(client, monkeypatch):
    app_client, config_dir, assets_root = client
    save_test_character(config_dir)
    make_casting_candidate(assets_root)
    created = app_client.post(
        "/api/characters/young_swordsman/looks",
        json={"source_run_id": RUN_ID, "source_file_name": "candidate_001.png"},
    )
    assert created.status_code == 200

    captured = {}

    async def fake_generate(character, look, **kwargs):
        captured.update(kwargs)
        return {
            "character_id": character["character_id"],
            "look_id": look["look_id"],
            "mode": kwargs["mode"],
            "requested_count": kwargs["count"],
            "success_count": kwargs["count"],
            "failure_count": 0,
            "status": "completed",
            "run_dir": "mock-run",
        }

    monkeypatch.setattr(web_app, "generate_reference_run", fake_generate)
    response = app_client.post(
        "/api/characters/young_swordsman/looks/look_001/variations",
        json={"count": 37},
    )

    assert response.status_code == 200
    assert response.json()["requested_count"] == 37
    assert captured["count"] == 37
    assert captured["mode"] == "variations"


def test_views_endpoint_rejects_unknown_angle(client):
    app_client, config_dir, assets_root = client
    save_test_character(config_dir)
    make_casting_candidate(assets_root)
    created = app_client.post(
        "/api/characters/young_swordsman/looks",
        json={"source_run_id": RUN_ID, "source_file_name": "candidate_001.png"},
    )
    assert created.status_code == 200

    response = app_client.post(
        "/api/characters/young_swordsman/looks/look_001/views",
        json={"angles": ["unknown"], "count_per_angle": 1},
    )
    assert response.status_code == 422


def test_unsafe_character_and_look_ids_are_rejected(client):
    app_client, _, _ = client
    response = app_client.post(
        "/api/characters/../outside/preview",
        json={"count": 1},
    )
    assert response.status_code in {404, 405}
    response = app_client.get(
        "/api/characters/young_swordsman/looks/../../outside/latest-run"
    )
    assert response.status_code in {404, 422}


def test_visual_inspection_api_is_not_added(client):
    app_client, _, _ = client
    response = app_client.post("/api/characters/er_shixiong/inspect-latest", json={})
    assert response.status_code == 404
    page = app_client.get("/")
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
