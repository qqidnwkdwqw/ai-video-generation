from __future__ import annotations

import argparse
import asyncio
import base64
import json
import logging
import random
from math import prod
from datetime import datetime
from io import BytesIO
from pathlib import Path
from typing import Any

from src.prompt_builder import build_candidate_prompts, load_character_config

logger = logging.getLogger("casting_pipeline")


def _verify_image(image_bytes: bytes) -> None:
    """确认 API 返回的是可读取的图片。"""
    from PIL import Image

    with Image.open(BytesIO(image_bytes)) as image:
        image.verify()


def _write_json(path: Path, data: dict[str, Any]) -> None:
    """原子写入 JSON，避免中断时留下半截文件。"""
    path.parent.mkdir(parents=True, exist_ok=True)
    temp_path = path.with_suffix(path.suffix + ".tmp")
    temp_path.write_text(
        json.dumps(data, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    temp_path.replace(path)


async def _request_image(
    client: Any,
    semaphore: asyncio.Semaphore,
    prompt: str,
    settings: Any,
) -> tuple[bytes, str | None]:
    """并发受控地请求一张图片，并对临时错误进行有限重试。"""
    from openai import APIConnectionError, APITimeoutError, InternalServerError, RateLimitError

    retryable_errors = (
        APIConnectionError,
        APITimeoutError,
        InternalServerError,
        RateLimitError,
    )

    for attempt in range(settings.max_retries + 1):
        try:
            async with semaphore:
                response = await client.images.generate(
                    model=settings.image_model,
                    prompt=prompt,
                    size=settings.image_size,
                    quality=settings.image_quality,
                    n=1,
                    output_format="png",
                )
            if not response.data or not response.data[0].b64_json:
                raise RuntimeError("图像 API 未返回 b64_json 图片数据。")

            image_bytes = base64.b64decode(response.data[0].b64_json)
            _verify_image(image_bytes)
            return image_bytes, getattr(response, "_request_id", None)
        except retryable_errors:
            if attempt >= settings.max_retries:
                raise
            delay = min(30.0, (2**attempt) + random.random())
            logger.warning(
                "图像请求暂时失败，%.1f 秒后重试（%s/%s）。",
                delay,
                attempt + 1,
                settings.max_retries,
            )
            await asyncio.sleep(delay)

    raise RuntimeError("图像请求重试次数耗尽。")


async def _generate_one(
    client: Any,
    semaphore: asyncio.Semaphore,
    candidate: dict[str, Any],
    candidates_dir: Path,
    exports_dir: Path,
    settings: Any,
) -> dict[str, Any]:
    index = candidate["candidate_index"]
    file_path = candidates_dir / f"candidate_{index:03d}.png"

    try:
        selected_prompt = (
            candidate["prompt_en"]
            if settings.image_prompt_language == "en"
            else candidate["prompt"]
        )
        image_bytes, request_id = await _request_image(
            client, semaphore, selected_prompt, settings
        )
        await asyncio.to_thread(file_path.write_bytes, image_bytes)

        export_path = None
        export_error = None
        try:
            from src.image_postprocess import export_center_crop_9x16

            export_path = await asyncio.to_thread(
                export_center_crop_9x16,
                file_path,
                exports_dir,
            )
        except Exception as exc:
            export_error = f"{type(exc).__name__}: {exc}"
            logger.exception("候选图 %03d 的 9:16 导出失败，原图已保留。", index)

        return {
            **candidate,
            "status": "success",
            "file_path": str(file_path),
            "export_9x16_path": str(export_path) if export_path else None,
            "export_error": export_error,
            "request_id": request_id,
            "model": settings.image_model,
            "size": settings.image_size,
            "quality": settings.image_quality,
            "used_prompt_language": settings.image_prompt_language,
            "error": None,
        }
    except Exception as exc:
        logger.exception("候选图 %03d 生成失败。", index)
        return {
            **candidate,
            "status": "error",
            "file_path": None,
            "export_9x16_path": None,
            "export_error": None,
            "request_id": None,
            "model": settings.image_model,
            "size": settings.image_size,
            "quality": settings.image_quality,
            "used_prompt_language": settings.image_prompt_language,
            "error": f"{type(exc).__name__}: {exc}",
        }


async def generate_casting(
    character_config_path: str | Path,
    count: int = 25,
    concurrency: int | None = None,
    dry_run: bool = False,
    start_index: int = 0,
) -> Path | None:
    """执行一轮角色海选，返回本轮素材目录。"""
    if not 1 <= count <= 100:
        raise ValueError("单次海选数量必须在 1～100 之间。")
    if concurrency is not None and concurrency < 1:
        raise ValueError("并发数必须至少为 1。")
    if start_index < 0:
        raise ValueError("start_index 不能小于 0。")

    config = load_character_config(character_config_path)
    prompts = build_candidate_prompts(config, count, start_index=start_index)

    # 预览提示词不需要加载 API SDK、配置或 API Key。
    if dry_run:
        for item in prompts:
            print(json.dumps(item, ensure_ascii=False))
        return None

    from src.settings import Settings

    settings = Settings.from_env()
    client = settings.create_image_client()

    run_id = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    casting_root = (
        settings.assets_root / "characters" / config["character_id"] / "casting"
    ).resolve()
    run_dir = casting_root / run_id
    candidates_dir = run_dir / "candidates"
    exports_dir = run_dir / "exports" / "9x16"
    candidates_dir.mkdir(parents=True, exist_ok=True)
    exports_dir.mkdir(parents=True, exist_ok=True)

    actual_concurrency = concurrency or settings.image_concurrency
    started_at = datetime.now().astimezone().isoformat(timespec="seconds")

    run_config = {
        "run_id": run_id,
        "character_id": config["character_id"],
        "display_name": config["display_name"],
        "image_model": settings.image_model,
        "image_size": settings.image_size,
        "image_quality": settings.image_quality,
        "image_prompt_language": settings.image_prompt_language,
        "export_aspect_ratio": "9:16",
        "requested_count": count,
        "variation_start_index": start_index,
        "variation_combination_count": prod(
            len(values) for values in config["variation_axes"].values()
        ),
        "image_concurrency": actual_concurrency,
        "started_at": started_at,
        "status": "running",
    }
    _write_json(run_dir / "run_config.json", run_config)

    latest_path = casting_root / "latest_run.json"
    latest_record = {
        "character_id": config["character_id"],
        "display_name": config["display_name"],
        "run_id": run_id,
        "run_dir": str(run_dir),
        "started_at": started_at,
        "status": "running",
    }
    _write_json(latest_path, latest_record)

    semaphore = asyncio.Semaphore(actual_concurrency)
    try:
        results = await asyncio.gather(
            *[
                _generate_one(
                    client,
                    semaphore,
                    item,
                    candidates_dir,
                    exports_dir,
                    settings,
                )
                for item in prompts
            ]
        )
    finally:
        await client.close()

    manifest_path = run_dir / "manifest.jsonl"
    with manifest_path.open("w", encoding="utf-8") as file:
        for result in results:
            file.write(json.dumps(result, ensure_ascii=False) + "\n")

    success_count = sum(result["status"] == "success" for result in results)
    failure_count = len(results) - success_count
    export_count = sum(bool(result.get("export_9x16_path")) for result in results)

    finished_at = datetime.now().astimezone().isoformat(timespec="seconds")
    run_config.update(
        {
            "finished_at": finished_at,
            "success_count": success_count,
            "failure_count": failure_count,
            "export_9x16_count": export_count,
            "status": "failed" if success_count == 0 else ("partial" if failure_count else "completed"),
        }
    )
    _write_json(run_dir / "run_config.json", run_config)

    latest_record.update(
        {
            "finished_at": finished_at,
            "success_count": success_count,
            "failure_count": failure_count,
            "status": run_config["status"],
        }
    )
    _write_json(latest_path, latest_record)

    print(f"海选完成：成功 {success_count} 张，失败 {failure_count} 张。")
    print(f"9:16 导出：{export_count} 张。")
    print(f"本轮目录：{run_dir}")
    print(f"原始候选图：{candidates_dir}")
    print(f"9:16 图片：{exports_dir}")
    print(f"生成记录：{manifest_path}")
    print(f"最新运行记录：{latest_path}")
    return run_dir


def main() -> None:
    parser = argparse.ArgumentParser(description="批量生成东方仙侠角色海选定妆照。")
    parser.add_argument(
        "--config",
        default="config/characters/er_shixiong.json",
        help="角色 JSON 配置文件路径。",
    )
    parser.add_argument("--count", type=int, default=25, help="生成候选数量，建议 20～30。")
    parser.add_argument("--concurrency", type=int, default=None, help="覆盖图片 API 并发数。")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="只生成提示词，不加载 API SDK、不调用 API、不产生费用。",
    )
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    asyncio.run(generate_casting(args.config, args.count, args.concurrency, args.dry_run))


if __name__ == "__main__":
    main()
