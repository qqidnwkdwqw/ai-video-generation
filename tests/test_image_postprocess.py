from pathlib import Path

from PIL import Image

from src.image_postprocess import export_center_crop_9x16


def test_export_creates_exact_9x16_copy_without_overwriting_original(tmp_path: Path):
    source_dir = tmp_path / "candidates"
    export_dir = tmp_path / "exports" / "9x16"
    source_dir.mkdir(parents=True)
    source = source_dir / "candidate_001.png"
    Image.new("RGB", (1024, 1536), "white").save(source)

    output = export_center_crop_9x16(source, export_dir)

    assert source.is_file()
    assert output.is_file()
    assert output.parent == export_dir
    with Image.open(output) as image:
        assert image.size == (864, 1536)
        assert image.width * 16 == image.height * 9


def test_export_rejects_too_small_images(tmp_path: Path):
    source = tmp_path / "tiny.png"
    Image.new("RGB", (8, 8), "white").save(source)

    try:
        export_center_crop_9x16(source)
    except ValueError as exc:
        assert "尺寸过小" in str(exc)
    else:
        raise AssertionError("尺寸过小的图片应当报错。")
