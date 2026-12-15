from __future__ import annotations

import json
import re
from pathlib import Path
from urllib.parse import quote

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse, HTMLResponse
from pydantic import BaseModel, Field

from src.casting_pipeline import generate_casting
from src.look_manager import (
    create_look_from_candidate,
    get_casting_run,
    get_latest_reference_run,
    get_reference_run,
    get_look,
    list_casting_runs,
    list_looks,
    list_reference_runs,
)
from src.prompt_builder import build_candidate_prompts, load_character_config
from src.reference_pipeline import ANGLE_PROMPTS, generate_reference_run

PROJECT_ROOT = Path(__file__).resolve().parents[1]
CHARACTER_CONFIG_DIR = PROJECT_ROOT / "config" / "characters"
WEB_INDEX = PROJECT_ROOT / "web" / "index.html"
IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".webp"}
CHARACTER_ID_PATTERN = re.compile(r"^[a-z0-9][a-z0-9_-]{0,63}$")

app = FastAPI(
    title="AI Character Studio",
    description=(
        "东方写实仙侠人物资产生产工具：角色设定、正面候选、Master/Look 管理、"
        "参考图扩展与多角度生成。图片审查由外部网页版 AI 按 SPEC.md 执行，"
        "不调用视觉质检 API。"
    ),
    version="0.3.0",
)


class DesignRequest(BaseModel):
    description: str = Field(min_length=1, max_length=12000)
    display_name: str = Field(min_length=1, max_length=80)


class SaveCharacterRequest(BaseModel):
    config: dict
    overwrite: bool = False


class PreviewRequest(BaseModel):
    count: int = Field(default=25, ge=1, le=100)
    start_index: int = Field(default=0, ge=0, le=100000)


class CastingRequest(BaseModel):
    count: int = Field(default=25, ge=1, le=100)
    concurrency: int | None = Field(default=None, ge=1, le=20)
    start_index: int = Field(default=0, ge=0, le=100000)


class CreateLookRequest(BaseModel):
    source_run_id: str = Field(min_length=1, max_length=32)
    source_file_name: str = Field(min_length=1, max_length=128)


class ReferenceVariationRequest(BaseModel):
    count: int = Field(default=5, ge=1, le=100)
    concurrency: int | None = Field(default=None, ge=1, le=20)


class MultiAngleRequest(BaseModel):
    angles: list[str] = Field(min_length=1, max_length=7)
    count_per_angle: int = Field(default=1, ge=1, le=20)
    concurrency: int | None = Field(default=None, ge=1, le=20)


def _assets_root() -> Path:
    from src.settings import Settings

    return Settings.from_env().assets_root.resolve()


def _character_config_path(character_id: str) -> Path:
    if not CHARACTER_ID_PATTERN.fullmatch(character_id):
        raise HTTPException(status_code=400, detail="角色 ID 格式不合法。")
    path = (CHARACTER_CONFIG_DIR / f"{character_id}.json").resolve()
    if not path.is_relative_to(CHARACTER_CONFIG_DIR.resolve()):
        raise HTTPException(status_code=400, detail="角色配置路径不合法。")
    if not path.is_file():
        raise HTTPException(status_code=404, detail=f"找不到角色配置：{character_id}")
    return path


def _asset_url(path: Path) -> str:
    root = _assets_root()
    resolved = path.resolve()
    try:
        relative = resolved.relative_to(root)
    except ValueError as exc:
        raise HTTPException(status_code=500, detail="素材路径超出素材根目录。") from exc
    return "/api/assets/" + quote(relative.as_posix(), safe="/")


def _serialize_casting_run(
    assets_root: Path,
    character_id: str,
    run_id: str,
) -> dict:
    try:
        config, image_paths = get_casting_run(assets_root, character_id, run_id)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    run_dir = assets_root / "characters" / character_id / "casting" / run_id
    images = [
        {
            "file_name": path.name,
            "status": "candidates",
            "url": _asset_url(path),
        }
        for path in image_paths
    ]
    return {
        "run": {
            "run_id": run_id,
            "run_dir": str(run_dir),
            "status": config.get("status", "unknown"),
            "requested_count": config.get("requested_count", 0),
            "success_count": config.get("success_count", 0),
            "failure_count": config.get("failure_count", 0),
            "started_at": config.get("started_at"),
            "finished_at": config.get("finished_at"),
        },
        "images": images,
    }


@app.get("/", response_class=HTMLResponse)
def index() -> HTMLResponse:
    if not WEB_INDEX.is_file():
        raise HTTPException(status_code=500, detail="本地操作界面文件缺失。")
    return HTMLResponse(WEB_INDEX.read_text(encoding="utf-8"))


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok", "service": "AI Character Studio", "version": "0.3.0"}


@app.get("/api/characters")
def list_characters() -> list[dict[str, str]]:
    CHARACTER_CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    characters = []
    for path in sorted(CHARACTER_CONFIG_DIR.glob("*.json")):
        try:
            config = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        characters.append(
            {
                "character_id": config.get("character_id", path.stem),
                "display_name": config.get("display_name", path.stem),
                "role": config.get("role", ""),
            }
        )
    return characters


@app.post("/api/characters/design")
async def design_character(request: DesignRequest) -> dict:
    from src.character_designer import design_character_config, unique_character_id

    try:
        config = await design_character_config(
            description=request.description,
            display_name=request.display_name,
        )
        config["character_id"] = unique_character_id(
            config["display_name"], CHARACTER_CONFIG_DIR
        )
        preview = build_candidate_prompts(config, 1)[0]
        return {
            "config": config,
            "preview": {
                "prompt": preview["prompt"],
                "prompt_en": preview["prompt_en"],
            },
        }
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=502,
            detail=f"人物方案生成失败：{type(exc).__name__}: {exc}",
        ) from exc


@app.post("/api/characters/save")
def save_character(request: SaveCharacterRequest) -> dict[str, str]:
    from src.character_designer import (
        save_character_config,
        unique_character_id,
        validate_character_config,
    )

    try:
        config = validate_character_config(request.config)
        config["character_id"] = unique_character_id(
            config["display_name"], CHARACTER_CONFIG_DIR
        )
        path = save_character_config(
            config,
            CHARACTER_CONFIG_DIR,
            overwrite=request.overwrite,
        )
    except FileExistsError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    return {
        "character_id": config["character_id"],
        "display_name": config["display_name"],
        "config_path": str(path),
    }


@app.post("/api/characters/{character_id}/preview")
def preview_prompts(character_id: str, request: PreviewRequest) -> dict:
    config = load_character_config(_character_config_path(character_id))
    prompts = build_candidate_prompts(
        config, request.count, start_index=request.start_index
    )
    return {
        "character_id": character_id,
        "count": len(prompts),
        "start_index": request.start_index,
        "prompts": prompts,
    }


@app.post("/api/characters/{character_id}/casting")
async def cast_character(character_id: str, request: CastingRequest) -> dict:
    config_path = _character_config_path(character_id)
    try:
        run_dir = await generate_casting(
            character_config_path=config_path,
            count=request.count,
            concurrency=request.concurrency,
            dry_run=False,
            start_index=request.start_index,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=502,
            detail=f"图片生成失败：{type(exc).__name__}: {exc}",
        ) from exc

    if run_dir is None:
        raise HTTPException(status_code=500, detail="生成任务没有返回结果目录。")
    run_config = json.loads((run_dir / "run_config.json").read_text(encoding="utf-8"))
    return {
        "character_id": character_id,
        "requested_count": request.count,
        "success_count": run_config.get("success_count", 0),
        "failure_count": run_config.get("failure_count", 0),
        "status": run_config.get("status", "unknown"),
        "run_id": run_dir.name,
        "run_dir": str(run_dir),
    }


@app.get("/api/characters/{character_id}/casting-runs")
def get_casting_runs(character_id: str) -> dict:
    _character_config_path(character_id)
    return {"runs": list_casting_runs(_assets_root(), character_id)}


@app.get("/api/characters/{character_id}/casting-runs/{run_id}")
def get_one_casting_run(character_id: str, run_id: str) -> dict:
    _character_config_path(character_id)
    return _serialize_casting_run(_assets_root(), character_id, run_id)


@app.get("/api/characters/{character_id}/latest-run")
def latest_run(character_id: str) -> dict:
    _character_config_path(character_id)
    latest_file = (
        _assets_root() / "characters" / character_id / "casting" / "latest_run.json"
    )
    if not latest_file.is_file():
        raise HTTPException(status_code=404, detail="该人物还没有生成记录。")
    try:
        record = json.loads(latest_file.read_text(encoding="utf-8"))
        run_id = record["run_id"]
    except (OSError, KeyError, json.JSONDecodeError) as exc:
        raise HTTPException(status_code=500, detail="最近一轮运行记录无效。") from exc
    return _serialize_casting_run(_assets_root(), character_id, run_id)


@app.get("/api/characters/{character_id}/looks")
def get_character_looks(character_id: str) -> dict:
    _character_config_path(character_id)
    result = []
    for look in list_looks(_assets_root(), character_id):
        result.append(
            {
                "look_id": look["look_id"],
                "display_name": look["display_name"],
                "created_at": look.get("created_at"),
                "source_run_id": look.get("source_run_id"),
                "source_file_name": look.get("source_file_name"),
                "master_url": _asset_url(Path(look["master_path"])),
            }
        )
    return {"looks": result}


@app.post("/api/characters/{character_id}/looks")
def create_character_look(character_id: str, request: CreateLookRequest) -> dict:
    _character_config_path(character_id)
    try:
        look = create_look_from_candidate(
            _assets_root(),
            character_id,
            request.source_run_id,
            request.source_file_name,
        )
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except FileExistsError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    return {
        "look_id": look["look_id"],
        "display_name": look["display_name"],
        "master_url": _asset_url(Path(look["master_path"])),
        "look_dir": look["look_dir"],
    }


@app.post("/api/characters/{character_id}/looks/{look_id}/variations")
async def generate_look_variations(
    character_id: str,
    look_id: str,
    request: ReferenceVariationRequest,
) -> dict:
    config = load_character_config(_character_config_path(character_id))
    try:
        look = get_look(_assets_root(), character_id, look_id)
        result = await generate_reference_run(
            config,
            look,
            mode="variations",
            count=request.count,
            concurrency=request.concurrency,
        )
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=502,
            detail=f"参考图扩展生成失败：{type(exc).__name__}: {exc}",
        ) from exc
    return result


@app.post("/api/characters/{character_id}/looks/{look_id}/views")
async def generate_look_views(
    character_id: str,
    look_id: str,
    request: MultiAngleRequest,
) -> dict:
    config = load_character_config(_character_config_path(character_id))
    try:
        look = get_look(_assets_root(), character_id, look_id)
        result = await generate_reference_run(
            config,
            look,
            mode="views",
            count=0,
            concurrency=request.concurrency,
            angles=request.angles,
            count_per_angle=request.count_per_angle,
        )
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=502,
            detail=f"多角度生成失败：{type(exc).__name__}: {exc}",
        ) from exc
    return result


@app.get("/api/characters/{character_id}/looks/{look_id}/runs")
def get_look_runs(
    character_id: str,
    look_id: str,
    mode: str = Query(default="variations", pattern="^(variations|views)$"),
) -> dict:
    _character_config_path(character_id)
    try:
        runs = list_reference_runs(_assets_root(), character_id, look_id, mode)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return {"runs": runs}


@app.get("/api/characters/{character_id}/looks/{look_id}/runs/{run_id}")
def get_one_look_run(
    character_id: str,
    look_id: str,
    run_id: str,
    mode: str = Query(default="variations", pattern="^(variations|views)$"),
) -> dict:
    _character_config_path(character_id)
    try:
        config, image_paths = get_reference_run(
            _assets_root(), character_id, look_id, mode, run_id
        )
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    images = [
        {"file_name": path.name, "status": "candidates", "url": _asset_url(path)}
        for path in image_paths
    ]
    look = get_look(_assets_root(), character_id, look_id)
    run_dir = Path(look["look_dir"]) / mode / run_id
    return {
        "run": {
            "run_id": run_id,
            "run_dir": str(run_dir),
            "status": config.get("status", "unknown"),
            "requested_count": config.get("requested_count", 0),
            "success_count": config.get("success_count", 0),
            "failure_count": config.get("failure_count", 0),
            "started_at": config.get("started_at"),
            "finished_at": config.get("finished_at"),
        },
        "images": images,
    }


@app.get("/api/characters/{character_id}/looks/{look_id}/latest-run")
def get_look_latest_run(
    character_id: str,
    look_id: str,
    mode: str = Query(default="variations", pattern="^(variations|views)$"),
) -> dict:
    _character_config_path(character_id)
    try:
        latest, image_paths = get_latest_reference_run(
            _assets_root(), character_id, look_id, mode
        )
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    images = []
    for path in image_paths:
        images.append(
            {
                "file_name": path.name,
                "status": "candidates",
                "url": _asset_url(path),
            }
        )
    return {
        "run": {
            **latest,
            "requested_count": latest["run_config"].get("requested_count", 0),
            "success_count": latest["run_config"].get("success_count", 0),
            "failure_count": latest["run_config"].get("failure_count", 0),
        },
        "images": images,
    }


@app.get("/api/assets/{relative_path:path}")
def read_asset(relative_path: str) -> FileResponse:
    root = _assets_root()
    target = (root / relative_path).resolve()
    try:
        target.relative_to(root)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail="素材路径无效。") from exc

    if not target.is_file() or target.suffix.lower() not in IMAGE_SUFFIXES:
        raise HTTPException(status_code=404, detail="图片不存在。")
    return FileResponse(target)
