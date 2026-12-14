from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv
from openai import AsyncOpenAI

load_dotenv()


def _env_int(name: str, default: int, minimum: int = 1) -> int:
    value = int(os.getenv(name, str(default)))
    if value < minimum:
        raise ValueError(f"{name} 必须大于等于 {minimum}")
    return value


def _prompt_language() -> str:
    value = os.getenv("IMAGE_PROMPT_LANGUAGE", "zh").strip().lower()
    if value not in {"zh", "en"}:
        raise ValueError("IMAGE_PROMPT_LANGUAGE 只支持 zh 或 en。")
    return value


@dataclass(frozen=True)
class Settings:
    """从环境变量读取 API、并发和本地素材目录配置。"""

    assets_root: Path
    image_api_key: str
    image_base_url: str | None
    vision_api_key: str
    vision_base_url: str | None
    text_api_key: str
    text_base_url: str | None
    text_model: str
    image_prompt_language: str
    image_model: str
    vision_model: str
    image_size: str
    image_quality: str
    image_concurrency: int
    vision_concurrency: int
    max_retries: int
    request_timeout: float
    auto_approve_threshold: int

    @classmethod
    def from_env(cls) -> "Settings":
        openai_key = os.getenv("OPENAI_API_KEY", "").strip()
        shared_base_url = os.getenv("OPENAI_BASE_URL", "").strip() or None

        return cls(
            assets_root=Path(os.getenv("AI_ASSETS_ROOT", r"D:\AI_Assets")),
            image_api_key=os.getenv("IMAGE_API_KEY", "").strip() or openai_key,
            image_base_url=os.getenv("IMAGE_BASE_URL", "").strip() or shared_base_url,
            vision_api_key=os.getenv("VISION_API_KEY", "").strip() or openai_key,
            vision_base_url=os.getenv("VISION_BASE_URL", "").strip() or shared_base_url,
            text_api_key=os.getenv("TEXT_API_KEY", "").strip() or openai_key,
            text_base_url=os.getenv("TEXT_BASE_URL", "").strip() or shared_base_url,
            text_model=os.getenv("TEXT_MODEL", "gpt-4o").strip(),
            image_prompt_language=_prompt_language(),
            image_model=os.getenv("IMAGE_MODEL", "gpt-image-2.5-flare").strip(),
            vision_model=os.getenv("VISION_MODEL", "gpt-4o").strip(),
            image_size=os.getenv("IMAGE_SIZE", "1024x1536").strip(),
            image_quality=os.getenv("IMAGE_QUALITY", "high").strip(),
            image_concurrency=_env_int("IMAGE_CONCURRENCY", 3),
            vision_concurrency=_env_int("VISION_CONCURRENCY", 5),
            max_retries=_env_int("MAX_RETRIES", 3, minimum=0),
            request_timeout=float(os.getenv("REQUEST_TIMEOUT", "180")),
            auto_approve_threshold=_env_int("AUTO_APPROVE_THRESHOLD", 78, minimum=0),
        )

    def create_image_client(self) -> AsyncOpenAI:
        if not self.image_api_key:
            raise RuntimeError("缺少 IMAGE_API_KEY 或 OPENAI_API_KEY，请先配置 .env。")
        return AsyncOpenAI(
            api_key=self.image_api_key,
            base_url=self.image_base_url,
            timeout=self.request_timeout,
            max_retries=0,
        )

    def create_vision_client(self) -> AsyncOpenAI:
        if not self.vision_api_key:
            raise RuntimeError("缺少 VISION_API_KEY 或 OPENAI_API_KEY，请先配置 .env。")
        return AsyncOpenAI(
            api_key=self.vision_api_key,
            base_url=self.vision_base_url,
            timeout=self.request_timeout,
            max_retries=0,
        )

    def create_text_client(self) -> AsyncOpenAI:
        if not self.text_api_key:
            raise RuntimeError("缺少 TEXT_API_KEY 或 OPENAI_API_KEY，请先配置 .env。")
        return AsyncOpenAI(
            api_key=self.text_api_key,
            base_url=self.text_base_url,
            timeout=self.request_timeout,
            max_retries=0,
        )
