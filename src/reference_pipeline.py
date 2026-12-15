from __future__ import annotations

import asyncio
import base64
import json
import logging
import random
from datetime import datetime
from io import BytesIO
from pathlib import Path
from typing import Any

from src.image_postprocess import export_center_crop_9x16

logger = logging.getLogger("reference_pipeline")

ANGLE_PROMPTS: dict[str, tuple[str, str]] = {
    "left_45": (
        "人物头部向画面左侧转动约45度，呈自然三分之二侧脸，双眼和鼻梁结构清晰。",
        "Turn the subject's head approximately 45 degrees toward the left side of the frame, showing a natural three-quarter view with clear facial structure.",
    ),
    "right_45": (
        "人物头部向画面右侧转动约45度，呈自然三分之二侧脸，双眼和鼻梁结构清晰。",
        "Turn the subject's head approximately 45 degrees toward the right side of the frame, showing a natural three-quarter view with clear facial structure.",
    ),
    "left_90": (
        "人物头部向画面左侧转动约90度，呈标准左侧面轮廓，额头、鼻梁、嘴唇和下颌线自然连贯。",
        "Turn the subject approximately 90 degrees toward the left, showing a clean left profile with a natural forehead, nose, lips, and jawline.",
    ),
    "right_90": (
        "人物头部向画面右侧转动约90度，呈标准右侧面轮廓，额头、鼻梁、嘴唇和下颌线自然连贯。",
        "Turn the subject approximately 90 degrees toward the right, showing a clean right profile with a natural forehead, nose, lips, and jawline.",
    ),
    "back": (
        "人物背对镜头，展示后脑发型、头饰结构、肩背轮廓和服装背面；不要转头看镜头。",
        "Show the subject from the back, clearly presenting the rear hairstyle, hair accessory, shoulder silhouette, and back of the outfit. Do not turn the head toward the camera.",
    ),
    "half_body": (
        "改为自然半身构图，展示腰部以上、双臂和服装层次，人物站姿放松端正。",
        "Use a natural waist-up composition showing the torso, both arms, and outfit layers, with a relaxed and upright stance.",
    ),
    "full_body": (
        "改为完整全身构图，从头顶到鞋履全部入镜，人物自然站立，身体比例真实，服装完整可见。",
        "Use a complete full-body composition with the entire figure visible from head to footwear, standing naturally with realistic proportions and the full outfit clearly shown.",
    ),
}


def _write_json(path: Path, value: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(
        json.dumps(value, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    temporary.replace(path)


def _verify_image(image_bytes: bytes) -> None:
    from PIL import Image

    with Image.open(BytesIO(image_bytes)) as image:
        image.verify()


def _build_reference_prompts(
    character: dict[str, Any],
    mode: str,
    angle: str,
    sample_index: int,
) -> tuple[str, str]:
    if mode == "variations":
        zh_instruction = (
            "生成一张新的独立正面胸像定妆照片。以输入参考图作为唯一人物身份与外观依据，"
            "保持同一个人的脸、五官比例、脸型骨相、年龄观感、肤色、发型、头饰、服装和气质。"
            "继续保持正面平视、双眼看向镜头、头部端正和胸像景别。"
            "允许出现自然且细微的拍摄瞬间差异，但不得改变人物身份或设计，不得把参考图简单原样复制。"
        )
        en_instruction = (
            "Create one new independent frontal chest-up casting photograph. Use the supplied reference "
            "image as the sole source of the person's identity and appearance. Preserve the exact same "
            "person, facial identity, feature proportions, facial structure, age appearance, skin tone, "
            "hairstyle, hair accessories, outfit, and overall temperament. Keep the eye-level frontal view, "
            "direct gaze, level head, and chest-up framing. Allow only subtle natural photographic capture "
            "differences. Do not redesign the person and do not merely return an unchanged copy of the reference."
        )
        mode_label = "同角度正面扩展"
    elif mode == "views":
        if angle not in ANGLE_PROMPTS:
            raise ValueError(f"不支持的多角度类型：{angle}")
        zh_angle, en_angle = ANGLE_PROMPTS[angle]
        zh_instruction = (
            "以输入参考图作为唯一人物身份与外观依据，生成指定视角的一张独立人物照片。"
            "严格保持同一个人的身份、年龄观感、五官特征、脸型骨相、肤色、发型、头饰、服装材质与颜色。"
            f"{zh_angle} 不得重新设计人物，不得改变服装或增加无关配饰。"
        )
        en_instruction = (
            "Use the supplied reference image as the sole source of the person's identity and appearance. "
            "Create one independent character photograph from the requested view. Strictly preserve the "
            "same identity, age appearance, facial features, facial structure, skin tone, hairstyle, hair "
            "accessories, outfit materials, and outfit colors. "
            f"{en_angle} Do not redesign the character, change the outfit, or add unrelated accessories."
        )
        mode_label = f"多角度-{angle}"
    else:
        raise ValueError("生成类型只支持 variations 或 views。")

    zh_prompt = (
        "真实人类电影实拍摄影，必须像真实相机拍摄的照片，保留自然皮肤纹理和真实人体比例。"
        "将参考图中的人物视为已锁定的角色定妆，不要创造新人物。"
        f"\\n【角色】{character['display_name']}\\n"
        f"【固定人物设定】{character['character_core']}\\n"
        f"【生成要求】{zh_instruction}\\n"
        f"【排除项】{character.get('negative_constraints', '')}\\n"
        f"【本次样本】{mode_label}，独立样本编号 {sample_index}。"
        "画面中只能有一个人物；不得生成九宫格、拼图、分镜板、文字、边框或水印。"
    )
    en_prompt = (
        "Photorealistic live-action cinematic photography of the same real human shown in the reference image. "
        "Preserve natural skin texture and realistic human proportions. Treat the reference as a locked character design; "
        "do not invent a different person."
        f"\\nCharacter: {character['display_name']}\\n"
        f"Fixed character identity: {character['character_core_en']}\\n"
        f"Generation requirements: {en_instruction}\\n"
        f"Negative constraints: {character.get('negative_constraints_en', '')}\\n"
        f"Sample: {mode_label}, independent sample #{sample_index}. "
        "Show exactly one person; no collage, contact sheet, storyboard grid, text, border, or watermark."
    )
    return zh_prompt, en_prompt


async def _request_edit(
    client: Any,
    semaphore: asyncio.Semaphore,
    master_path: Path,
    prompt: str,
    settings: Any,
) -> tuple[bytes, str | None]:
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
                # 每个请求单独打开文件，避免并发任务共享文件指针。
                with master_path.open("rb") as image_file:
                    response = await client.images.edit(
                        model=settings.image_model,
                        image=image_file,
                        prompt=prompt,
                        size=settings.image_size,
                        quality=settings.image_quality,
                        n=1,
                        output_format="png",
                    )

            if not response.data or not response.data[0].b64_json:
                raise RuntimeError("图像编辑 API 未返回 b64_json 图片数据。")
            image_bytes = base64.b64decode(response.data[0].b64_json)
            _verify_image(image_bytes)
            return image_bytes, getattr(response, "_request_id", None)
        except retryable_errors:
            if attempt >= settings.max_retries:
                raise
            delay = min(30.0, (2**attempt) + random.random())
            logger.warning(
                "参考图生成暂时失败，%.1f 秒后重试（%s/%s）。",
                delay,
                attempt + 1,
                settings.max_retries,
            )
            await asyncio.sleep(delay)

    raise RuntimeError("参考图生成重试次数耗尽。")


async def _generate_one(
    client: Any,
    semaphore: asyncio.Semaphore,
    task: dict[str, Any],
    master_path: Path,
    candidates_dir: Path,
    exports_dir: Path,
    character: dict[str, Any],
    mode: str,
    settings: Any,
) -> dict[str, Any]:
    angle = task["angle"]
    index = task["candidate_index"]
    prefix = f"{angle}_" if angle != "front" else ""
    file_path = candidates_dir / f"{prefix}{index:03d}.png"
    prompt_zh, prompt_en = _build_reference_prompts(
        character, mode, angle, index
    )
    selected_prompt = prompt_en if settings.image_prompt_language == "en" else prompt_zh

    result: dict[str, Any] = {
        **task,
        "prompt": prompt_zh,
        "prompt_en": prompt_en,
        "source_master": str(master_path),
        "model": settings.image_model,
        "size": settings.image_size,
        "quality": settings.image_quality,
        "used_prompt_language": settings.image_prompt_language,
        "file_path": None,
        "export_9x16_path": None,
        "request_id": None,
        "status": "error",
        "error": None,
    }
    try:
        image_bytes, request_id = await _request_edit(
            client, semaphore, master_path, selected_prompt, settings
        )
        await asyncio.to_thread(file_path.write_bytes, image_bytes)
        result["file_path"] = str(file_path)
        result["request_id"] = request_id
        result["status"] = "success"

        try:
            export_path = await asyncio.to_thread(
                export_center_crop_9x16, file_path, exports_dir
            )
            result["export_9x16_path"] = str(export_path)
        except Exception as exc:
            result["export_error"] = f"{type(exc).__name__}: {exc}"
            logger.exception("参考图候选 %s 的 9:16 导出失败，原图已保留。", file_path.name)
    except Exception as exc:
        result["error"] = f"{type(exc).__name__}: {exc}"
        logger.exception("参考图候选 %s 生成失败。", file_path.name)
    return result


async def generate_reference_run(
    character: dict[str, Any],
    look: dict[str, Any],
    mode: str,
    count: int,
    concurrency: int | None = None,
    angles: list[str] | None = None,
    count_per_angle: int = 1,
) -> dict[str, Any]:
    """以 Look 的 Master 为参考，生成同角度扩展或指定多角度照片。"""
    if mode not in {"variations", "views"}:
        raise ValueError("生成类型只支持 variations 或 views。")
    if mode == "variations" and not 1 <= count <= 100:
        raise ValueError("单次扩展数量必须在 1～100 之间。")
    if mode == "views":
        if not angles:
            raise ValueError("请至少选择一个拍摄角度。")
        if len(set(angles)) != len(angles):
            raise ValueError("拍摄角度不能重复。")
        unsupported = [angle for angle in angles if angle not in ANGLE_PROMPTS]
        if unsupported:
            raise ValueError(f"不支持的拍摄角度：{', '.join(unsupported)}")
        if not 1 <= count_per_angle <= 20:
            raise ValueError("每个角度的生成数量必须在 1～20 之间。")
        count = len(angles) * count_per_angle
        if count > 100:
            raise ValueError("本轮多角度总数量不能超过 100 张。")
    if concurrency is not None and concurrency < 1:
        raise ValueError("并发数必须至少为 1。")

    from src.settings import Settings

    settings = Settings.from_env()
    master_path = Path(look["master_path"]).resolve()
    if not master_path.is_file():
        raise FileNotFoundError(f"找不到 Master 参考图：{master_path}")

    if mode == "variations":
        tasks = [{"candidate_index": index, "angle": "front"} for index in range(1, count + 1)]
    else:
        tasks = [
            {"candidate_index": index, "angle": angle}
            for angle in angles or []
            for index in range(1, count_per_angle + 1)
        ]

    run_id = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    mode_root = Path(look["look_dir"]).resolve() / mode
    run_dir = mode_root / run_id
    candidates_dir = run_dir / "candidates"
    exports_dir = run_dir / "exports" / "9x16"
    candidates_dir.mkdir(parents=True, exist_ok=False)
    exports_dir.mkdir(parents=True, exist_ok=True)

    actual_concurrency = concurrency or settings.image_concurrency
    started_at = datetime.now().astimezone().isoformat(timespec="seconds")
    run_config: dict[str, Any] = {
        "run_id": run_id,
        "character_id": character["character_id"],
        "display_name": character["display_name"],
        "look_id": look["look_id"],
        "look_name": look["display_name"],
        "mode": mode,
        "source_master": str(master_path),
        "image_model": settings.image_model,
        "image_size": settings.image_size,
        "image_quality": settings.image_quality,
        "image_prompt_language": settings.image_prompt_language,
        "export_aspect_ratio": "9:16",
        "requested_count": count,
        "angles": angles or [],
        "count_per_angle": count_per_angle if mode == "views" else None,
        "image_concurrency": actual_concurrency,
        "started_at": started_at,
        "status": "running",
    }
    _write_json(run_dir / "run_config.json", run_config)

    latest_path = mode_root / "latest_run.json"
    latest_record: dict[str, Any] = {
        "character_id": character["character_id"],
        "look_id": look["look_id"],
        "mode": mode,
        "run_id": run_id,
        "run_dir": str(run_dir),
        "source_master": str(master_path),
        "started_at": started_at,
        "status": "running",
    }
    _write_json(latest_path, latest_record)

    client = None
    results: list[dict[str, Any]]
    try:
        try:
            client = settings.create_image_client()
        except Exception as exc:
            # 即使未配置 API Key，也留下失败记录，便于网页解释原因。
            results = [
                {
                    **task,
                    "prompt": _build_reference_prompts(
                        character,
                        mode,
                        task["angle"],
                        task["candidate_index"],
                    )[0],
                    "prompt_en": _build_reference_prompts(
                        character,
                        mode,
                        task["angle"],
                        task["candidate_index"],
                    )[1],
                    "model": settings.image_model,
                    "size": settings.image_size,
                    "quality": settings.image_quality,
                    "used_prompt_language": settings.image_prompt_language,
                    "status": "error",
                    "file_path": None,
                    "export_9x16_path": None,
                    "request_id": None,
                    "source_master": str(master_path),
                    "error": f"{type(exc).__name__}: {exc}",
                }
                for task in tasks
            ]
        else:
            semaphore = asyncio.Semaphore(actual_concurrency)
            results = await asyncio.gather(
                *[
                    _generate_one(
                        client,
                        semaphore,
                        task,
                        master_path,
                        candidates_dir,
                        exports_dir,
                        character,
                        mode,
                        settings,
                    )
                    for task in tasks
                ]
            )
    finally:
        if client is not None:
            try:
                await client.close()
            except Exception:
                logger.exception("关闭图像 API 客户端时发生错误。")

    with (run_dir / "manifest.jsonl").open("w", encoding="utf-8") as file:
        for result in results:
            file.write(json.dumps(result, ensure_ascii=False) + "\n")

    success_count = sum(item["status"] == "success" for item in results)
    failure_count = len(results) - success_count
    export_count = sum(bool(item.get("export_9x16_path")) for item in results)
    finished_at = datetime.now().astimezone().isoformat(timespec="seconds")
    status = "failed" if success_count == 0 else ("partial" if failure_count else "completed")

    run_config.update(
        {
            "finished_at": finished_at,
            "success_count": success_count,
            "failure_count": failure_count,
            "export_9x16_count": export_count,
            "status": status,
        }
    )
    _write_json(run_dir / "run_config.json", run_config)
    latest_record.update(
        {
            "finished_at": finished_at,
            "success_count": success_count,
            "failure_count": failure_count,
            "status": status,
        }
    )
    _write_json(latest_path, latest_record)

    return {
        "character_id": character["character_id"],
        "look_id": look["look_id"],
        "mode": mode,
        "run_id": run_id,
        "run_dir": str(run_dir),
        "requested_count": count,
        "success_count": success_count,
        "failure_count": failure_count,
        "export_9x16_count": export_count,
        "status": status,
    }
