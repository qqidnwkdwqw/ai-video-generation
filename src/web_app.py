from __future__ import annotations

import json
from pathlib import Path
from urllib.parse import quote

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, HTMLResponse
from pydantic import BaseModel, Field

from src.casting_pipeline import generate_casting
from src.prompt_builder import build_candidate_prompts, load_character_config

PROJECT_ROOT = Path(__file__).resolve().parents[1]
CHARACTER_CONFIG_DIR = PROJECT_ROOT / "config" / "characters"
WEB_INDEX = PROJECT_ROOT / "web" / "index.html"
IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".webp"}

app = FastAPI(
    title="AI Character Studio",
    description="东方写实仙侠人物资产生产工具：人物设定、双语提示词、正面海选与 AI 质检。",
    version="0.2.0",
)


class DesignRequest(BaseModel):
    description: str = Field(min_length=1, max_length=12000)
    character_id: str | None = None
    display_name: str | None = None


class SaveCharacterRequest(BaseModel):
    config: dict
    overwrite: bool = False


class PreviewRequest(BaseModel):
    count: int = Field(default=25, ge=1, le=100)


class CastingRequest(BaseModel):
    count: int = Field(default=3, ge=1, le=100)
    concurrency: int | None = Field(default=1, ge=1, le=20)


def _character_config_path(character_id: str) -> Path:
    import re

    if not re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,63}", character_id):
        raise HTTPException(status_code=400, detail="角色 ID 格式不合法。")
    path = (CHARACTER_CONFIG_DIR / f"{character_id}.json").resolve()
    if not path.is_relative_to(CHARACTER_CONFIG_DIR.resolve()):
        raise HTTPException(status_code=400, detail="角色配置路径不合法。")
    if not path.is_file():
        raise HTTPException(status_code=404, detail=f"找不到角色配置：{character_id}")
    return path


@app.get("/", response_class=HTMLResponse)
def index() -> HTMLResponse:
    if not WEB_INDEX.is_file():
        raise HTTPException(status_code=500, detail="本地操作界面文件缺失。")
    return HTMLResponse(WEB_INDEX.read_text(encoding="utf-8"))


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok", "service": "AI Character Studio"}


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
    from src.character_designer import design_character_config

    try:
        config = await design_character_config(
            description=request.description,
            character_id=request.character_id,
            display_name=request.display_name,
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
    from src.character_designer import save_character_config, validate_character_config

    try:
        config = validate_character_config(request.config)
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
    prompts = build_candidate_prompts(config, request.count)
    return {
        "character_id": character_id,
        "count": len(prompts),
        "prompts": prompts,
    }


@app.post("/api/characters/{character_id}/casting")
async def cast_character(character_id: str, request: CastingRequest) -> dict[str, str | int]:
    config_path = _character_config_path(character_id)
    try:
        run_dir = await generate_casting(
            character_config_path=config_path,
            count=request.count,
            concurrency=request.concurrency,
            dry_run=False,
        )
    except Exception as exc:
        raise HTTPException(
            status_code=502,
            detail=f"图片生成失败：{type(exc).__name__}: {exc}",
        ) from exc

    if run_dir is None:
        raise HTTPException(status_code=500, detail="生成任务没有返回结果目录。")
    return {
        "character_id": character_id,
        "requested_count": request.count,
        "run_dir": str(run_dir),
    }


@app.post("/api/characters/{character_id}/inspect-latest")
async def inspect_latest(character_id: str) -> dict[str, int]:
    _character_config_path(character_id)
    from src.app import resolve_latest_run_dir
    from src.auto_inspector import inspect_casting
    from src.settings import Settings

    try:
        settings = Settings.from_env()
        run_dir = resolve_latest_run_dir(settings.assets_root, character_id)
        return await inspect_casting(run_dir=run_dir)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=502,
            detail=f"图片质检失败：{type(exc).__name__}: {exc}",
        ) from exc


@app.get("/api/characters/{character_id}/latest-run")
def latest_run(character_id: str) -> dict:
    _character_config_path(character_id)
    from src.settings import Settings

    settings = Settings.from_env()
    assets_root = settings.assets_root.resolve()
    latest_file = (
        assets_root / "characters" / character_id / "casting" / "latest_run.json"
    )
    if not latest_file.is_file():
        raise HTTPException(status_code=404, detail="该人物还没有生成记录。")

    try:
        record = json.loads(latest_file.read_text(encoding="utf-8"))
        run_dir = Path(record["run_dir"]).resolve()
        run_dir.relative_to(
            (assets_root / "characters" / character_id / "casting").resolve()
        )
    except (OSError, KeyError, ValueError, json.JSONDecodeError) as exc:
        raise HTTPException(status_code=500, detail="最近一轮运行记录无效。") from exc

    images = []
    for folder in ("candidates", "approved", "rejected", "manual_review"):
        image_dir = run_dir / folder
        if not image_dir.is_dir():
            continue
        for image_path in sorted(image_dir.iterdir()):
            if not image_path.is_file() or image_path.suffix.lower() not in IMAGE_SUFFIXES:
                continue
            relative = image_path.resolve().relative_to(assets_root)
            images.append(
                {
                    "file_name": image_path.name,
                    "status": folder,
                    "url": "/api/assets/" + quote(relative.as_posix(), safe="/"),
                }
            )

    return {"run": record, "images": images}


@app.get("/api/assets/{relative_path:path}")
def read_asset(relative_path: str) -> FileResponse:
    from src.settings import Settings

    root = Settings.from_env().assets_root.resolve()
    target = (root / relative_path).resolve()
    try:
        target.relative_to(root)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail="素材路径无效。") from exc

    if not target.is_file() or target.suffix.lower() not in IMAGE_SUFFIXES:
        raise HTTPException(status_code=404, detail="图片不存在。")
    return FileResponse(target)
