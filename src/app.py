from __future__ import annotations

import argparse
import asyncio
import json
from pathlib import Path

from src.casting_pipeline import generate_casting

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CHARACTER = "er_shixiong"


def _character_config_path(character_id: str) -> Path:
    path = PROJECT_ROOT / "config" / "characters" / f"{character_id}.json"
    if not path.is_file():
        raise FileNotFoundError(f"找不到角色配置：{path}")
    return path


def resolve_latest_run_dir(assets_root: str | Path, character_id: str) -> Path:
    """读取指定角色最近一轮海选目录。"""
    latest_file = (
        Path(assets_root)
        / "characters"
        / character_id
        / "casting"
        / "latest_run.json"
    )
    if not latest_file.is_file():
        raise FileNotFoundError(
            f"还没有找到 {character_id} 的海选记录。请先运行 cast-test 或 cast-prod。"
        )

    record = json.loads(latest_file.read_text(encoding="utf-8"))
    run_dir = Path(record["run_dir"])
    if not run_dir.is_dir():
        raise FileNotFoundError(f"最近一轮素材目录不存在：{run_dir}")
    return run_dir


async def _inspect_run(
    run_dir: Path,
    threshold: int | None = None,
    concurrency: int | None = None,
) -> dict[str, int]:
    # 只有真正执行质检时才加载视觉 API 依赖和配置。
    from src.auto_inspector import inspect_casting

    return await inspect_casting(
        run_dir=run_dir,
        threshold=threshold,
        concurrency=concurrency,
    )


async def _cast(
    character_id: str,
    count: int,
    concurrency: int | None,
) -> Path | None:
    return await generate_casting(
        character_config_path=_character_config_path(character_id),
        count=count,
        concurrency=concurrency,
        dry_run=False,
    )


async def _inspect_latest(
    character_id: str,
    threshold: int | None,
    concurrency: int | None,
) -> dict[str, int]:
    from src.settings import Settings

    settings = Settings.from_env()
    run_dir = resolve_latest_run_dir(settings.assets_root, character_id)
    print(f"正在质检最近一轮：{run_dir}")
    return await _inspect_run(run_dir, threshold, concurrency)


async def _test_flow(
    character_id: str,
    concurrency: int | None,
    threshold: int | None,
) -> None:
    run_dir = await _cast(character_id, count=3, concurrency=concurrency)
    if run_dir is None:
        return

    candidate_dir = run_dir / "candidates"
    image_count = sum(
        path.is_file() and path.suffix.lower() in {".png", ".jpg", ".jpeg", ".webp"}
        for path in candidate_dir.iterdir()
    )
    if image_count == 0:
        print("本轮没有成功生成图片，已保留错误记录，跳过视觉质检。")
        return

    await _inspect_run(run_dir, threshold, concurrency)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="AI 角色海选工具：预览提示词、生成候选图、自动质检。"
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    preview = subparsers.add_parser("preview", help="预览提示词，不调用 API、不产生费用。")
    preview.add_argument("--character", default=DEFAULT_CHARACTER)
    preview.add_argument("--count", type=int, default=25)

    cast_test = subparsers.add_parser("cast-test", help="生成 3 张测试候选图。")
    cast_test.add_argument("--character", default=DEFAULT_CHARACTER)
    cast_test.add_argument("--concurrency", type=int, default=1)

    cast_prod = subparsers.add_parser("cast-prod", help="批量生成候选图，默认 25 张。")
    cast_prod.add_argument("--character", default=DEFAULT_CHARACTER)
    cast_prod.add_argument("--count", type=int, default=25)
    cast_prod.add_argument("--concurrency", type=int, default=None)

    inspect_latest = subparsers.add_parser("inspect-latest", help="自动质检最近一轮候选图。")
    inspect_latest.add_argument("--character", default=DEFAULT_CHARACTER)
    inspect_latest.add_argument("--threshold", type=int, default=None)
    inspect_latest.add_argument("--concurrency", type=int, default=None)

    test_flow = subparsers.add_parser("test-flow", help="生成 3 张测试图并自动质检。")
    test_flow.add_argument("--character", default=DEFAULT_CHARACTER)
    test_flow.add_argument("--concurrency", type=int, default=1)
    test_flow.add_argument("--threshold", type=int, default=None)

    args = parser.parse_args()

    if args.command == "preview":
        asyncio.run(
            generate_casting(
                _character_config_path(args.character),
                count=args.count,
                dry_run=True,
            )
        )
    elif args.command == "cast-test":
        asyncio.run(_cast(args.character, count=3, concurrency=args.concurrency))
    elif args.command == "cast-prod":
        asyncio.run(
            _cast(args.character, count=args.count, concurrency=args.concurrency)
        )
    elif args.command == "inspect-latest":
        asyncio.run(
            _inspect_latest(args.character, args.threshold, args.concurrency)
        )
    elif args.command == "test-flow":
        asyncio.run(
            _test_flow(args.character, args.concurrency, args.threshold)
        )


if __name__ == "__main__":
    main()
