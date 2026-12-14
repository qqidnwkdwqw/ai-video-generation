from __future__ import annotations

import argparse
import asyncio
import base64
import json
import logging
import random
from datetime import datetime
from io import BytesIO
from pathlib import Path
from typing import Any

from openai import APIConnectionError, APITimeoutError, InternalServerError, RateLimitError
from PIL import Image

from src.prompt_builder import build_candidate_prompts, load_character_config
from src.settings import Settings

logger = logging.getLogger("casting_pipeline")
RETRYABLE_ERRORS = (APIConnectionError, APITimeoutError, InternalServerError, RateLimitError)


def _verify_image(image_bytes: bytes) -> None:
    """确认 API 返回的是可读取的图片。"""
    with Image.open(BytesIO(image_bytes)) as image:
        image.verify()


async def _request_image(
    client: Any,
    semaphore: asyncio.Semaphore,
    prompt: str,
    settings: Settings,
) -> tuple[bytes, str | None]:
    """并发受控地请求一张图片，并对临时错误进行有限重试。"""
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
        except RETRYABLE_ERRORS:
            if attempt >= settings.max_retries:
                raise
            delay = min(30.0, (2**attempt) + random.random())
            logger.warning("图像请求暂时失败，%.1f 秒后重试（%s/%s）。",
                           delay, attempt + 1, settings.max_retries)
            await asyncio.sleep(delay)

    raise RuntimeError("图像请求重试次数耗尽。")


async def _generate_one(
    client: Any,
    semaphore: asyncio.Semaphore,
    candidate: dict[str, Any],
    candidates_dir: Path,
    settings: Settings,
) -> dict[str, Any]:
    index = candidate["candidate_index"]
    file_path = candidates_dir / f"candidate_{index:03d}.png"

    try:
        image_bytes, request_id = await _request_image(
            client, semaphore, candidate["prompt"], settings
        )
        await asyncio.to_thread(file_path.write_bytes, image_bytes)
        return {
            **candidate,
            "status": "success",
            "file_path": str(file_path),
            "request_id": request_id,
            "model": settings.image_model,
            "size": settings.image_size,
            "quality": settings.image_quality,
            "error": None,
        }
    except Exception as exc:
        logger.exception("候选图 %03d 生成失败。", index)
        return {
            **candidate,
            "status": "error",
            "file_path": None,
            "request_id": None,
            "model": settings.image_model,
            "size": settings.image_size,
            "quality": settings.image_quality,
            "error": f"{type(exc).__name__}: {exc}",
        }


async def generate_casting(
    character_config_path: str | Path,
    count: int = 25,
    concurrency: int | None = None,
    dry_run: bool = False,
) -> Path | None:
    """执行一轮角色海选，返回本轮素材目录。"""
    if not 1 <= count <= 100:
        raise ValueError("单次海选数量必须在 1～100 之间，建议先生成 20～30 张。")
    if concurrency is not None and concurrency < 1:
        raise ValueError("并发数必须至少为 1。")

    config = load_character_config(character_config_path)
    prompts = build_candidate_prompts(config, count)

    if dry_run:
        for item in prompts:
            print(json.dumps(item, ensure_ascii=False))
        return None

    settings = Settings.from_env()
    client = settings.create_image_client()
    run_id = datetime.now().strftime("%Y%m%d_%H%M%S")
    run_dir = settings.assets_root / "characters" / config["character_id"] / "casting" / run_id
    candidates_dir = run_dir / "candidates"
    candidates_dir.mkdir(parents=True, exist_ok=True)
    actual_concurrency = concurrency or settings.image_concurrency

    run_config = {
        "run_id": run_id,
        "character_id": config["character_id"],
        "display_name": config["display_name"],
        "image_model": settings.image_model,
        "image_size": settings.image_size,
        "image_quality": settings.image_quality,
        "requested_count": count,
        "image_concurrency": actual_concurrency,
        "started_at": datetime.now().astimezone().isoformat(timespec="seconds"),
    }
    (run_dir / "run_config.json").write_text(
        json.dumps(run_config, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    semaphore = asyncio.Semaphore(actual_concurrency)
    try:
        results = await asyncio.gather(
            *[
                _generate_one(client, semaphore, item, candidates_dir, settings)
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
    print(f"海选完成：成功 {success_count} 张，失败 {failure_count} 张。")
    print(f"本轮目录：{run_dir}")
    print(f"候选图片：{candidates_dir}")
    print(f"生成记录：{manifest_path}")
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
    parser.add_argument("--dry-run", action="store_true", help="只生成提示词，不调用 API、不产生费用。")
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    asyncio.run(generate_casting(args.config, args.count, args.concurrency, args.dry_run))


if __name__ == "__main__":
    main()
