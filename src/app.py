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
    """读取指定角色最近一轮海选目录，供外部素材整理流程定位。"""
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


def _read_character_description(description_file: str | None) -> str:
    """从文件或交互式多行输入读取人物描述。"""
    if description_file:
        path = Path(description_file)
        if not path.is_file():
            raise FileNotFoundError(f"找不到人物描述文件：{path}")
        description = path.read_text(encoding="utf-8").strip()
    else:
        print("请描述你想要的人物形象。输入完成后，单独输入 END 并回车：")
        lines: list[str] = []
        while True:
            try:
                line = input()
            except EOFError:
                break
            if line.strip().upper() == "END":
                break
            lines.append(line)
        description = "\n".join(lines).strip()

    if not description:
        raise ValueError("人物描述不能为空。")
    return description


async def _design_character(
    description: str,
    character_id: str | None,
    display_name: str | None,
    overwrite: bool,
) -> None:
    from src.character_designer import design_character_config, save_character_config
    from src.prompt_builder import build_candidate_prompts

    config = await design_character_config(
        description=description,
        character_id=character_id,
        display_name=display_name,
    )
    config_path = save_character_config(
        config,
        PROJECT_ROOT / "config" / "characters",
        overwrite=overwrite,
    )
    preview = build_candidate_prompts(config, 1)[0]

    print(f"角色配置已保存：{config_path}")
    print(f"角色名称：{config['display_name']}")
    print(f"角色 ID：{config['character_id']}")
    if config.get("design_notes"):
        print("\n设计补全说明：")
        for note in config["design_notes"]:
            print(f"- {note}")
    print("\n中文提示词预览：")
    print(preview["prompt"])
    print("\nEnglish prompt preview:")
    print(preview["prompt_en"])
    print("\n下一步：")
    print(f"python -m src.app preview --character {config['character_id']} --count 25")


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


def main() -> None:
    parser = argparse.ArgumentParser(
        description="AI 角色海选工具：预览双语提示词、生成正面定妆候选图。图片审查由外部网页版 AI 按 SPEC.md 执行。"
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    design = subparsers.add_parser(
        "design-character",
        help="用自然语言创建新人物配置，并生成中英文提示词。",
    )
    design.add_argument("--character-id", default=None, help="可选：指定人物文件夹 ID。")
    design.add_argument("--display-name", default=None, help="可选：指定人物显示名称。")
    design.add_argument("--description-file", default=None, help="可选：从 UTF-8 文本文件读取人物描述。")
    design.add_argument("--overwrite", action="store_true", help="确认覆盖同 ID 的已有角色配置。")

    preview = subparsers.add_parser("preview", help="预览中英文提示词，不调用 API、不产生费用。")
    preview.add_argument("--character", default=DEFAULT_CHARACTER)
    preview.add_argument("--count", type=int, default=25)

    cast_test = subparsers.add_parser("cast-test", help="生成 3 张测试候选图。")
    cast_test.add_argument("--character", default=DEFAULT_CHARACTER)
    cast_test.add_argument("--concurrency", type=int, default=1)

    cast_prod = subparsers.add_parser("cast-prod", help="批量生成候选图，默认 25 张。")
    cast_prod.add_argument("--character", default=DEFAULT_CHARACTER)
    cast_prod.add_argument("--count", type=int, default=25)
    cast_prod.add_argument("--concurrency", type=int, default=None)

    args = parser.parse_args()

    if args.command == "design-character":
        description = _read_character_description(args.description_file)
        asyncio.run(
            _design_character(
                description,
                args.character_id,
                args.display_name,
                args.overwrite,
            )
        )
    elif args.command == "preview":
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


if __name__ == "__main__":
    main()
