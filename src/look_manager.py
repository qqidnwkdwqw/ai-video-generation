from __future__ import annotations

import json
import re
import shutil
from datetime import datetime
from pathlib import Path
from typing import Any

from PIL import Image

RUN_ID_PATTERN = re.compile(r"^\d{8}_\d{6}_\d{6}$")
LOOK_ID_PATTERN = re.compile(r"^look_\d{3,}$")
IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".webp"}
CANDIDATE_PATTERN = re.compile(r"^candidate_\d{3,}\.(png|jpg|jpeg|webp)$", re.IGNORECASE)


def _character_root(assets_root: str | Path, character_id: str) -> Path:
    if not re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,63}", character_id):
        raise ValueError("角色 ID 格式不合法。")
    return Path(assets_root).resolve() / "characters" / character_id


def _read_json(path: Path) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"无法读取运行记录：{path}") from exc
    if not isinstance(value, dict):
        raise ValueError(f"运行记录格式无效：{path}")
    return value


def _write_json(path: Path, value: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(
        json.dumps(value, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    temporary.replace(path)


def list_casting_runs(
    assets_root: str | Path,
    character_id: str,
) -> list[dict[str, Any]]:
    """列出角色所有正面海选批次，最新批次排在最前。"""
    casting_root = _character_root(assets_root, character_id) / "casting"
    if not casting_root.is_dir():
        return []

    runs = []
    for run_dir in sorted(
        (path for path in casting_root.iterdir() if path.is_dir()),
        key=lambda path: path.name,
        reverse=True,
    ):
        config_path = run_dir / "run_config.json"
        if not config_path.is_file():
            continue
        try:
            config = _read_json(config_path)
        except ValueError:
            continue
        runs.append(
            {
                "run_id": run_dir.name,
                "run_dir": str(run_dir),
                "requested_count": config.get("requested_count", 0),
                "success_count": config.get("success_count", 0),
                "failure_count": config.get("failure_count", 0),
                "status": config.get("status", "unknown"),
                "started_at": config.get("started_at"),
                "finished_at": config.get("finished_at"),
            }
        )
    return runs


def get_casting_run(
    assets_root: str | Path,
    character_id: str,
    run_id: str,
) -> tuple[dict[str, Any], list[Path]]:
    """读取一个正面海选批次及其原始候选图片。"""
    if not RUN_ID_PATTERN.fullmatch(run_id):
        raise ValueError("批次编号格式不合法。")

    casting_root = _character_root(assets_root, character_id) / "casting"
    run_dir = (casting_root / run_id).resolve()
    if not run_dir.is_relative_to(casting_root.resolve()):
        raise ValueError("批次路径不合法。")
    if not run_dir.is_dir():
        raise FileNotFoundError(f"找不到批次：{run_id}")

    config = _read_json(run_dir / "run_config.json")
    candidates_dir = run_dir / "candidates"
    images = (
        sorted(
            path for path in candidates_dir.iterdir()
            if path.is_file() and path.suffix.lower() in IMAGE_SUFFIXES
        )
        if candidates_dir.is_dir()
        else []
    )
    return config, images


def create_look_from_candidate(
    assets_root: str | Path,
    character_id: str,
    source_run_id: str,
    source_file_name: str,
    display_name: str | None = None,
) -> dict[str, Any]:
    """将一张正面候选复制为独立 Look 的 Master，不移动或修改原图。"""
    if not RUN_ID_PATTERN.fullmatch(source_run_id):
        raise ValueError("来源批次编号格式不合法。")
    if not CANDIDATE_PATTERN.fullmatch(source_file_name):
        raise ValueError("只能选择正面候选图片文件。")

    character_root = _character_root(assets_root, character_id)
    casting_root = character_root / "casting"
    source_path = (casting_root / source_run_id / "candidates" / source_file_name).resolve()
    if not source_path.is_relative_to(casting_root.resolve()):
        raise ValueError("来源图片路径不合法。")
    if not source_path.is_file():
        raise FileNotFoundError(f"找不到来源候选图片：{source_file_name}")

    # 先验证图片完整性，避免将损坏文件注册为 Master。
    try:
        with Image.open(source_path) as image:
            image.verify()
    except Exception as exc:
        raise ValueError(f"候选图片无法读取，不能设为 Master：{exc}") from exc

    looks_root = character_root / "looks"
    looks_root.mkdir(parents=True, exist_ok=True)

    source_relative = source_path.relative_to(Path(assets_root).resolve()).as_posix()
    for existing_dir in looks_root.glob("look_*"):
        metadata_path = existing_dir / "look.json"
        if not metadata_path.is_file():
            continue
        try:
            existing = _read_json(metadata_path)
        except ValueError:
            continue
        if existing.get("source_image") == source_relative:
            raise FileExistsError("这张候选图片已经登记为某个 Look 的 Master。")

    existing_ids = [
        int(match.group(1))
        for path in looks_root.iterdir()
        if path.is_dir()
        and (match := re.fullmatch(r"look_(\d{3,})", path.name))
    ]
    next_number = max(existing_ids, default=0) + 1
    while True:
        look_id = f"look_{next_number:03d}"
        look_dir = looks_root / look_id
        try:
            look_dir.mkdir()
            break
        except FileExistsError:
            next_number += 1

    generated_name = display_name.strip() if display_name and display_name.strip() else f"外观版本 {next_number:02d}"
    master_path = look_dir / "master.png"
    try:
        with Image.open(source_path) as image:
            image.convert("RGB").save(master_path, format="PNG")
        metadata = {
            "character_id": character_id,
            "look_id": look_id,
            "display_name": generated_name,
            "master_file": "master.png",
            "master_path": str(master_path),
            "source_run_id": source_run_id,
            "source_file_name": source_file_name,
            "source_image": source_relative,
            "created_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        }
        _write_json(look_dir / "look.json", metadata)
    except Exception:
        shutil.rmtree(look_dir, ignore_errors=True)
        raise

    return {**metadata, "look_dir": str(look_dir), "master_path": str(master_path)}


def list_looks(
    assets_root: str | Path,
    character_id: str,
) -> list[dict[str, Any]]:
    """列出角色已建立的外观版本。"""
    looks_root = _character_root(assets_root, character_id) / "looks"
    if not looks_root.is_dir():
        return []

    looks = []
    for look_dir in sorted(looks_root.iterdir(), key=lambda path: path.name):
        if not look_dir.is_dir() or not LOOK_ID_PATTERN.fullmatch(look_dir.name):
            continue
        metadata_path = look_dir / "look.json"
        if not metadata_path.is_file():
            continue
        try:
            metadata = _read_json(metadata_path)
        except ValueError:
            continue
        master_path = (look_dir / metadata.get("master_file", "master.png")).resolve()
        if not master_path.is_relative_to(look_dir.resolve()) or not master_path.is_file():
            continue
        looks.append({**metadata, "master_path": str(master_path), "look_dir": str(look_dir)})
    return looks


def get_look(
    assets_root: str | Path,
    character_id: str,
    look_id: str,
) -> dict[str, Any]:
    """读取指定 Look，并验证 Master 文件存在。"""
    if not LOOK_ID_PATTERN.fullmatch(look_id):
        raise ValueError("Look ID 格式不合法。")
    for look in list_looks(assets_root, character_id):
        if look["look_id"] == look_id:
            return look
    raise FileNotFoundError(f"找不到外观版本：{look_id}")


def get_latest_reference_run(
    assets_root: str | Path,
    character_id: str,
    look_id: str,
    mode: str,
) -> tuple[dict[str, Any], list[Path]]:
    """读取指定 Look 的最近一次同角度扩展或多角度生成结果。"""
    if mode not in {"variations", "views"}:
        raise ValueError("生成类型只支持 variations 或 views。")
    look = get_look(assets_root, character_id, look_id)
    mode_root = Path(look["look_dir"]) / mode
    latest_path = mode_root / "latest_run.json"
    if not latest_path.is_file():
        raise FileNotFoundError("该外观版本还没有此类生成记录。")

    latest = _read_json(latest_path)
    run_dir = Path(latest["run_dir"]).resolve()
    if not run_dir.is_relative_to(mode_root.resolve()) or not run_dir.is_dir():
        raise ValueError("最近一轮生成目录无效。")

    config = _read_json(run_dir / "run_config.json")
    candidates_dir = run_dir / "candidates"
    images = (
        sorted(
            path for path in candidates_dir.iterdir()
            if path.is_file() and path.suffix.lower() in IMAGE_SUFFIXES
        )
        if candidates_dir.is_dir()
        else []
    )
    return {**latest, "run_config": config}, images


def list_reference_runs(
    assets_root: str | Path,
    character_id: str,
    look_id: str,
    mode: str,
) -> list[dict[str, Any]]:
    """列出指定 Look 的参考图扩展/多角度历史批次。"""
    if mode not in {"variations", "views"}:
        raise ValueError("生成类型只支持 variations 或 views。")
    look = get_look(assets_root, character_id, look_id)
    mode_root = Path(look["look_dir"]) / mode
    if not mode_root.is_dir():
        return []

    runs = []
    for run_dir in sorted(
        (path for path in mode_root.iterdir() if path.is_dir()),
        key=lambda path: path.name,
        reverse=True,
    ):
        config_path = run_dir / "run_config.json"
        if not config_path.is_file():
            continue
        try:
            config = _read_json(config_path)
        except ValueError:
            continue
        runs.append(
            {
                "run_id": run_dir.name,
                "run_dir": str(run_dir),
                "requested_count": config.get("requested_count", 0),
                "success_count": config.get("success_count", 0),
                "failure_count": config.get("failure_count", 0),
                "status": config.get("status", "unknown"),
                "started_at": config.get("started_at"),
                "finished_at": config.get("finished_at"),
            }
        )
    return runs


def get_reference_run(
    assets_root: str | Path,
    character_id: str,
    look_id: str,
    mode: str,
    run_id: str,
) -> tuple[dict[str, Any], list[Path]]:
    """读取指定 Look 的一个历史参考图批次。"""
    if mode not in {"variations", "views"}:
        raise ValueError("生成类型只支持 variations 或 views。")
    if not RUN_ID_PATTERN.fullmatch(run_id):
        raise ValueError("批次编号格式不合法。")
    look = get_look(assets_root, character_id, look_id)
    mode_root = Path(look["look_dir"]) / mode
    run_dir = (mode_root / run_id).resolve()
    if not run_dir.is_relative_to(mode_root.resolve()):
        raise ValueError("批次路径不合法。")
    if not run_dir.is_dir():
        raise FileNotFoundError(f"找不到批次：{run_id}")

    config = _read_json(run_dir / "run_config.json")
    candidates_dir = run_dir / "candidates"
    images = (
        sorted(
            path for path in candidates_dir.iterdir()
            if path.is_file() and path.suffix.lower() in IMAGE_SUFFIXES
        )
        if candidates_dir.is_dir()
        else []
    )
    return config, images
