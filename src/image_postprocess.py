from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageOps


def export_center_crop_9x16(
    image_path: str | Path,
    output_dir: str | Path | None = None,
) -> Path:
    """居中裁切为严格 9:16 PNG，不覆盖原始图片。"""
    source_path = Path(image_path)
    if not source_path.is_file():
        raise FileNotFoundError(f"找不到待处理图片：{source_path}")

    with Image.open(source_path) as source:
        image = ImageOps.exif_transpose(source).convert("RGB")
        width, height = image.size

        # 使用 9×16 的整数倍，保证输出比例严格为 9:16。
        unit = min(width // 9, height // 16)
        if unit < 1:
            raise ValueError(f"图片尺寸过小，无法裁切为 9:16：{width}×{height}")

        crop_width = unit * 9
        crop_height = unit * 16
        left = (width - crop_width) // 2
        top = (height - crop_height) // 2
        cropped = image.crop((left, top, left + crop_width, top + crop_height))

    destination_dir = Path(output_dir) if output_dir else source_path.parent
    destination_dir.mkdir(parents=True, exist_ok=True)
    output_path = destination_dir / f"{source_path.stem}_9x16.png"
    cropped.save(output_path, format="PNG", optimize=True)
    return output_path
