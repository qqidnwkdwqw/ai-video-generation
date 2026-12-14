from __future__ import annotations

import argparse
import asyncio
import base64
import json
import logging
import mimetypes
import random
import shutil
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, Field

logger = logging.getLogger("auto_inspector")

HardFailFlag = Literal[
    "older_appearance",
    "underage_appearance",
    "villain_expression",
    "upturned_brows",
    "squinting_eyes",
    "smirking_expression",
    "v_shaped_face",
    "square_face",
    "heavy_freckles",
    "plastic_skin",
    "ornate_cloud_embroidery",
    "ornate_embroidery",
    "sheer_fabric",
    "wrong_robe_color",
    "non_photorealistic_render",
    "hair_obscures_eyes",
    "severe_anatomy_defect",
]


class InspectionScores(BaseModel):
    """各审美维度评分，范围均为 0～10。"""

    age_fit: float = Field(ge=0, le=10, description="18～19 岁少年观感，非 23 岁以上成熟男性、非幼童")
    facial_harmony: float = Field(ge=0, le=10, description="自然端正的少年骨相，拒绝锥子脸和方正厚重脸")
    expression: float = Field(ge=0, le=10, description="高岭之花式冷淡疏离、沉稳可靠，无反派表情")
    distinctiveness: float = Field(ge=0, le=10, description="自然且有记忆点，避免 AI 均值脸")
    outfit: float = Field(ge=0, le=10, description="极简素白真丝交领长袍，无繁复云纹和廉价网纱")
    photorealism: float = Field(ge=0, le=10, description="真实人类电影实拍感、毛孔肤色与织物质感")
    anatomy: float = Field(ge=0, le=10, description="面部、颈肩、发冠和人体结构完整度")


class InspectionResult(BaseModel):
    """视觉模型输出的结构化质检结果。"""

    age_appearance: Literal["18-19", "20-22", "23+", "under-18", "uncertain"]
    age_confidence: float = Field(ge=0, le=1)
    scores: InspectionScores
    hard_fail_flags: list[HardFailFlag]
    strengths: list[str]
    issues: list[str]
    summary: str


@dataclass(frozen=True)
class InspectionDecision:
    overall_score: int
    passed_auto_filter: bool
    manual_review_required: bool
    rejection_reasons: list[str]


WEIGHTS = {
    "age_fit": 0.20,
    "facial_harmony": 0.15,
    "expression": 0.20,
    "distinctiveness": 0.10,
    "outfit": 0.15,
    "photorealism": 0.10,
    "anatomy": 0.10,
}

INSPECTION_INSTRUCTIONS = """
你是东方写实仙侠电影的选角质检副导演。只评价图片中可见的视觉表现，不推断人物真实身份或真实年龄。

目标角色：18～19 岁的少年剑修（二师兄）。必须有刚迈过少年门槛的清朗感；不能显得 23 岁以上，也不能像未成年儿童。
气质必须是高岭之花般的冷淡、清贵、疏离，同时沉稳可靠，不得出现阴鸷反派感。

请逐项检查：
1. 年龄观感：18～19 岁为目标；视觉年龄明确超过 22 岁（age_appearance=23+）属于一票否决，未成年儿童观感同样否决。20～22 岁不作为年龄单项硬否决，但应降低 age_fit。若无法可靠判断，必须填 uncertain 并降低 age_confidence；一旦填 23+，即表示判断其视觉年龄明确超过 22 岁。
2. 眉眼神态：眉形必须平直舒展，眉尾不得上吊；眼睛清亮、自然内双，不得微眯；唇线平直放松，嘴角不得邪魅上扬。明显反派感、上挑眉、眯眼或邪魅笑均应标记。
3. 脸型骨相：自然端正的少年骨相，下颌线清晰流畅，下巴清隽微圆；网红锥子脸和方正厚重脸均不符合要求。
4. 视觉辨识度：避免无特点的 AI 均值脸；允许自然、克制的右侧嘴角黑痣、眼下泪痣或略宽眼距，不得夸张成妆容污点。
5. 服装：极简素白真丝交领长袍，真实哑光织物质感；繁复云纹刺绣、其他明显繁复刺绣、透明廉价网纱或明显偏色均不符合要求。
6. 发型与构图：乌黑长发半束、素白玉冠、自然龙须鬓发；头发不得遮挡眉毛和眼睛。应为正面平视胸像、人物直视镜头。
7. 摄影质感：应像真实人类电影实拍/单反原片，保留真实毛孔、自然肤色过渡和细绒毛；二次元、2.5D 厚涂、3D 渲染、CG、明显磨皮塑料感均不符合要求。
8. 背景与光线：柔和均匀的自然漫反射光，浅灰基调的简洁虚化背景，远景可有极淡的淡青色云雾山峰轮廓。
9. 结构：检查五官、耳朵、发冠、脖颈、肩线和衣物是否存在明显生成错误。

hard_fail_flags 只标记图片中明确、严重违反标准的问题：
- 视觉年龄明确超过 22 岁：older_appearance（age_appearance=23+ 时直接一票否决）。
- 明显未成年儿童观感：underage_appearance。
- 阴鸷反派感：villain_expression。
- 眉尾明显上吊：upturned_brows；明显眯眼：squinting_eyes；邪魅上扬笑：smirking_expression。
- 明显网红锥子脸：v_shaped_face；明显方正厚重脸：square_face。
- 密集雀斑：heavy_freckles；明显磨皮塑料皮肤：plastic_skin。
- 明显繁复云纹刺绣：ornate_cloud_embroidery；其他严重繁复刺绣：ornate_embroidery。
- 明显廉价透明网纱：sheer_fabric；袍服明显不是素白：wrong_robe_color。
- 明显不是写实摄影、而是动漫/厚涂/3D/CG：non_photorealistic_render。
- 头发遮住眉眼：hair_obscures_eyes；严重人体结构错误：severe_anatomy_defect。

年龄判断必须谨慎：若无法可靠判断，必须使用 uncertain；一旦输出 23+，就表示视觉年龄明确超过 22 岁并触发一票否决。不确定时交由人工复核，不要假装精确。
请客观、克制地评分。评分只代表对当前项目审美标准的匹配度，不是对真实人物的判断。
"""


def calculate_overall_score(scores: InspectionScores) -> int:
    """按固定权重计算总分，避免视觉模型自行编造总分。"""
    weighted_score = sum(getattr(scores, name) * weight for name, weight in WEIGHTS.items())
    return round(weighted_score * 10)


def make_decision(
    result: InspectionResult,
    threshold: int = 78,
    age_confidence_threshold: float = 0.75,
) -> InspectionDecision:
    """应用本地硬规则；年龄不确定时保留人工复核机会。"""
    flags = set(result.hard_fail_flags)
    reasons = sorted(flags - {"older_appearance", "underage_appearance"})

    if result.age_appearance == "23+" or (
        "older_appearance" in flags
        and result.age_confidence >= age_confidence_threshold
    ):
        reasons.append("older_appearance")
    if (
        "underage_appearance" in flags or result.age_appearance == "under-18"
    ) and result.age_confidence >= age_confidence_threshold:
        reasons.append("underage_appearance")

    score = calculate_overall_score(result.scores)
    passed = not reasons and score >= threshold
    return InspectionDecision(
        overall_score=score,
        passed_auto_filter=passed,
        manual_review_required=True,
        rejection_reasons=reasons if reasons else ([] if passed else ["overall_score_below_threshold"]),
    )


def _image_data_url(image_path: Path) -> str:
    mime_type = mimetypes.guess_type(image_path.name)[0] or "image/png"
    encoded = base64.b64encode(image_path.read_bytes()).decode("ascii")
    return f"data:{mime_type};base64,{encoded}"


async def _inspect_one(
    client: Any,
    semaphore: asyncio.Semaphore,
    image_path: Path,
    settings: Any,
) -> InspectionResult:
    from openai import APIConnectionError, APITimeoutError, InternalServerError, RateLimitError

    retryable_errors = (
        APIConnectionError,
        APITimeoutError,
        InternalServerError,
        RateLimitError,
    )
    image_url = _image_data_url(image_path)

    for attempt in range(settings.max_retries + 1):
        try:
            async with semaphore:
                response = await client.chat.completions.parse(
                    model=settings.vision_model,
                    messages=[
                        {"role": "system", "content": INSPECTION_INSTRUCTIONS},
                        {
                            "role": "user",
                            "content": [
                                {"type": "text", "text": "请按二师兄的固定定妆标准检查这张候选图，并返回结构化评分。"},
                                {"type": "image_url", "image_url": {"url": image_url, "detail": "high"}},
                            ],
                        },
                    ],
                    response_format=InspectionResult,
                    temperature=0.1,
                )

            message = response.choices[0].message
            if message.refusal:
                raise RuntimeError(f"视觉模型拒绝处理图片：{message.refusal}")
            if message.parsed is None:
                raise RuntimeError("视觉模型没有返回符合结构的质检结果。")
            return message.parsed
        except retryable_errors:
            if attempt >= settings.max_retries:
                raise
            delay = min(30.0, (2**attempt) + random.random())
            logger.warning("质检请求暂时失败，%.1f 秒后重试：%s", delay, image_path.name)
            await asyncio.sleep(delay)

    raise RuntimeError("视觉质检重试次数耗尽。")


def _unique_destination(directory: Path, file_name: str) -> Path:
    destination = directory / file_name
    counter = 1
    while destination.exists():
        destination = directory / f"{Path(file_name).stem}_{counter}{Path(file_name).suffix}"
        counter += 1
    return destination


async def inspect_casting(
    run_dir: str | Path,
    threshold: int | None = None,
    concurrency: int | None = None,
) -> dict[str, int]:
    """检查候选图片，并移动至自动通过/淘汰目录。"""
    from src.settings import Settings

    settings = Settings.from_env()
    run_path = Path(run_dir)
    candidates_dir = run_path / "candidates"
    if not candidates_dir.is_dir():
        raise FileNotFoundError(f"候选目录不存在：{candidates_dir}")

    image_paths = sorted(
        path for path in candidates_dir.iterdir()
        if path.is_file() and path.suffix.lower() in {".png", ".jpg", ".jpeg", ".webp"}
    )
    if not image_paths:
        raise FileNotFoundError(f"候选目录中没有图片：{candidates_dir}")

    approved_dir = run_path / "approved"
    rejected_dir = run_path / "rejected"
    reports_dir = run_path / "reports"
    for directory in (approved_dir, rejected_dir, reports_dir):
        directory.mkdir(parents=True, exist_ok=True)

    client = settings.create_vision_client()
    semaphore = asyncio.Semaphore(concurrency or settings.vision_concurrency)
    try:
        results = await asyncio.gather(
            *[
                _inspect_one(client, semaphore, image_path, settings)
                for image_path in image_paths
            ],
            return_exceptions=True,
        )
    finally:
        await client.close()

    score_threshold = settings.auto_approve_threshold if threshold is None else threshold
    summary = {"approved": 0, "rejected": 0, "errors": 0}
    report_records: list[dict[str, Any]] = []

    for image_path, result in zip(image_paths, results):
        if isinstance(result, BaseException):
            summary["errors"] += 1
            report_records.append({
                "file_name": image_path.name,
                "status": "inspection_error",
                "error": f"{type(result).__name__}: {result}",
                "file_path": str(image_path),
                "vision_model": settings.vision_model,
                "inspected_at": datetime.now().astimezone().isoformat(timespec="seconds"),
            })
            continue

        decision = make_decision(result, score_threshold)
        destination_dir = approved_dir if decision.passed_auto_filter else rejected_dir
        label = "pass" if decision.passed_auto_filter else "reject"
        destination_name = f"{decision.overall_score:03d}_{label}_{image_path.name}"
        destination = _unique_destination(destination_dir, destination_name)
        shutil.move(str(image_path), str(destination))

        status = "approved" if decision.passed_auto_filter else "rejected"
        summary[status] += 1
        record = {
            "file_name": image_path.name,
            "status": status,
            "destination": str(destination),
            "overall_score": decision.overall_score,
            "passed_auto_filter": decision.passed_auto_filter,
            "manual_review_required": decision.manual_review_required,
            "rejection_reasons": decision.rejection_reasons,
            "age_appearance": result.age_appearance,
            "age_confidence": result.age_confidence,
            "scores": result.scores.model_dump(),
            "hard_fail_flags": result.hard_fail_flags,
            "strengths": result.strengths,
            "issues": result.issues,
            "summary": result.summary,
            "vision_model": settings.vision_model,
            "score_threshold": score_threshold,
            "inspected_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        }
        report_records.append(record)
        report_file = reports_dir / f"{image_path.stem}.json"
        report_file.write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8")

    report_path = reports_dir / "inspection_results.jsonl"
    with report_path.open("w", encoding="utf-8") as file:
        for record in report_records:
            file.write(json.dumps(record, ensure_ascii=False) + "\n")

    print(
        f"质检完成：自动通过 {summary['approved']} 张，淘汰 {summary['rejected']} 张，"
        f"接口/解析失败 {summary['errors']} 张。"
    )
    print("注意：approved 仅代表通过自动初筛，仍需人工最终定角。")
    print(f"结果目录：{run_path}")
    print(f"质检报告：{report_path}")
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description="使用视觉模型批量质检角色海选图片。")
    parser.add_argument("--run-dir", required=True, help="casting_pipeline 输出的本轮目录。")
    parser.add_argument("--threshold", type=int, default=None, help="自动通过分数线，默认读取 .env。")
    parser.add_argument("--concurrency", type=int, default=None, help="覆盖视觉 API 并发数。")
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    asyncio.run(inspect_casting(args.run_dir, args.threshold, args.concurrency))


if __name__ == "__main__":
    main()
