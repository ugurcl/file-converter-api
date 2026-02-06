import json
import os
import tempfile

import pytest
import yaml
from PIL import Image

from src.converter import convert, get_supported_formats


def test_get_supported_formats():
    formats = get_supported_formats()
    assert "png" in formats
    assert "jpg" in formats["png"]
    assert "csv" in formats
    assert "json" in formats["csv"]
    assert "toml" in formats
    assert "tsv" in formats
    assert "html" in formats


def test_png_to_jpg(sample_png):
    fd, output = tempfile.mkstemp(suffix=".jpg")
    os.close(fd)
    convert(sample_png, output, "png", "jpg")
    assert os.path.exists(output)
    with Image.open(output) as img:
        assert img.format == "JPEG"
    os.unlink(output)


def test_png_to_webp(sample_png):
    fd, output = tempfile.mkstemp(suffix=".webp")
    os.close(fd)
    convert(sample_png, output, "png", "webp")
    assert os.path.exists(output)
    with Image.open(output) as img:
        assert img.format == "WEBP"
    os.unlink(output)


def test_jpg_to_png(sample_jpg):
    fd, output = tempfile.mkstemp(suffix=".png")
    os.close(fd)
    convert(sample_jpg, output, "jpg", "png")
    assert os.path.exists(output)
    with Image.open(output) as img:
        assert img.format == "PNG"
    os.unlink(output)


def test_png_to_bmp(sample_png):
    fd, output = tempfile.mkstemp(suffix=".bmp")
    os.close(fd)
    convert(sample_png, output, "png", "bmp")
    assert os.path.exists(output)
    with Image.open(output) as img:
        assert img.format == "BMP"
    os.unlink(output)


def test_png_to_gif(sample_png):
    fd, output = tempfile.mkstemp(suffix=".gif")
    os.close(fd)
    convert(sample_png, output, "png", "gif")
    assert os.path.exists(output)
    with Image.open(output) as img:
        assert img.format == "GIF"
    os.unlink(output)


def test_image_resize_width(sample_png):
    fd, output = tempfile.mkstemp(suffix=".jpg")
    os.close(fd)
    convert(sample_png, output, "png", "jpg", width=50)
    with Image.open(output) as img:
        assert img.size[0] == 50
    os.unlink(output)


def test_image_resize_height(sample_png):
    fd, output = tempfile.mkstemp(suffix=".jpg")
    os.close(fd)
    convert(sample_png, output, "png", "jpg", height=50)
    with Image.open(output) as img:
        assert img.size[1] == 50
    os.unlink(output)


def test_image_resize_both(sample_png):
    fd, output = tempfile.mkstemp(suffix=".jpg")
    os.close(fd)
    convert(sample_png, output, "png", "jpg", width=60, height=40)
    with Image.open(output) as img:
        assert img.size == (60, 40)
    os.unlink(output)


def test_image_quality(sample_png):
    fd, out_low = tempfile.mkstemp(suffix=".jpg")
    os.close(fd)
    fd2, out_high = tempfile.mkstemp(suffix=".jpg")
    os.close(fd2)
    convert(sample_png, out_low, "png", "jpg", quality=10)
    convert(sample_png, out_high, "png", "jpg", quality=95)
    assert os.path.getsize(out_low) < os.path.getsize(out_high)
    os.unlink(out_low)
    os.unlink(out_high)


def test_image_invalid_width(sample_png):
    with pytest.raises(ValueError, match="Width must be between"):
        convert(sample_png, "out.jpg", "png", "jpg", width=-1)


def test_image_invalid_height(sample_png):
    with pytest.raises(ValueError, match="Height must be between"):
        convert(sample_png, "out.jpg", "png", "jpg", height=20000)


def test_csv_to_json(sample_csv):
    fd, output = tempfile.mkstemp(suffix=".json")
    os.close(fd)
    convert(sample_csv, output, "csv", "json")
    with open(output, "r") as f:
        data = json.load(f)
    assert len(data) == 2
    assert data[0]["name"] == "Alice"
    os.unlink(output)


def test_csv_to_tsv(sample_csv):
    fd, output = tempfile.mkstemp(suffix=".tsv")
    os.close(fd)
    convert(sample_csv, output, "csv", "tsv")
    with open(output, "r") as f:
        content = f.read()
    assert "\t" in content
    os.unlink(output)


def test_tsv_to_csv(sample_tsv):
    fd, output = tempfile.mkstemp(suffix=".csv")
    os.close(fd)
    convert(sample_tsv, output, "tsv", "csv")
    with open(output, "r") as f:
        content = f.read()
    assert "," in content
    os.unlink(output)


def test_tsv_to_json(sample_tsv):
    fd, output = tempfile.mkstemp(suffix=".json")
    os.close(fd)
    convert(sample_tsv, output, "tsv", "json")
    with open(output, "r") as f:
        data = json.load(f)
    assert len(data) == 2
    assert data[0]["name"] == "Alice"
    os.unlink(output)


def test_json_to_csv(sample_json):
    fd, output = tempfile.mkstemp(suffix=".csv")
    os.close(fd)
    convert(sample_json, output, "json", "csv")
    with open(output, "r") as f:
        lines = f.readlines()
    assert len(lines) == 3
    os.unlink(output)


def test_json_to_tsv(sample_json):
    fd, output = tempfile.mkstemp(suffix=".tsv")
    os.close(fd)
    convert(sample_json, output, "json", "tsv")
    with open(output, "r") as f:
        content = f.read()
    assert "\t" in content
    os.unlink(output)


def test_json_to_xml(sample_json):
    fd, output = tempfile.mkstemp(suffix=".xml")
    os.close(fd)
    convert(sample_json, output, "json", "xml")
    with open(output, "r") as f:
        content = f.read()
    assert "<root>" in content
    os.unlink(output)


def test_json_to_yaml(sample_json):
    fd, output = tempfile.mkstemp(suffix=".yaml")
    os.close(fd)
    convert(sample_json, output, "json", "yaml")
    with open(output, "r") as f:
        data = yaml.safe_load(f)
    assert len(data) == 2
    os.unlink(output)


def test_xml_to_json(sample_xml):
    fd, output = tempfile.mkstemp(suffix=".json")
    os.close(fd)
    convert(sample_xml, output, "xml", "json")
    with open(output, "r") as f:
        data = json.load(f)
    assert "root" in data
    os.unlink(output)


def test_yaml_to_json(sample_yaml):
    fd, output = tempfile.mkstemp(suffix=".json")
    os.close(fd)
    convert(sample_yaml, output, "yaml", "json")
    with open(output, "r") as f:
        data = json.load(f)
    assert data["name"] == "Alice"
    os.unlink(output)


def test_yaml_to_toml(sample_yaml):
    fd, output = tempfile.mkstemp(suffix=".toml")
    os.close(fd)
    convert(sample_yaml, output, "yaml", "toml")
    with open(output, "r") as f:
        content = f.read()
    assert "Alice" in content
    os.unlink(output)


def test_toml_to_json(sample_toml):
    fd, output = tempfile.mkstemp(suffix=".json")
    os.close(fd)
    convert(sample_toml, output, "toml", "json")
    with open(output, "r") as f:
        data = json.load(f)
    assert data["name"] == "Alice"
    os.unlink(output)


def test_toml_to_yaml(sample_toml):
    fd, output = tempfile.mkstemp(suffix=".yaml")
    os.close(fd)
    convert(sample_toml, output, "toml", "yaml")
    with open(output, "r") as f:
        data = yaml.safe_load(f)
    assert data["name"] == "Alice"
    os.unlink(output)


def test_md_to_html(sample_md):
    fd, output = tempfile.mkstemp(suffix=".html")
    os.close(fd)
    convert(sample_md, output, "md", "html")
    with open(output, "r") as f:
        content = f.read()
    assert "<h1>" in content
    assert "<strong>" in content
    os.unlink(output)


def test_md_to_txt(sample_md):
    fd, output = tempfile.mkstemp(suffix=".txt")
    os.close(fd)
    convert(sample_md, output, "md", "txt")
    with open(output, "r") as f:
        content = f.read()
    assert "Hello" in content
    assert "bold" in content
    os.unlink(output)


def test_html_to_txt(sample_html):
    fd, output = tempfile.mkstemp(suffix=".txt")
    os.close(fd)
    convert(sample_html, output, "html", "txt")
    with open(output, "r") as f:
        content = f.read()
    assert "Title" in content
    assert "Paragraph" in content
    assert "alert" not in content
    os.unlink(output)


def test_csv_to_xlsx(sample_csv):
    fd, output = tempfile.mkstemp(suffix=".xlsx")
    os.close(fd)
    convert(sample_csv, output, "csv", "xlsx")
    assert os.path.exists(output)
    assert os.path.getsize(output) > 0
    os.unlink(output)


def test_empty_json_array():
    fd, input_path = tempfile.mkstemp(suffix=".json")
    os.close(fd)
    with open(input_path, "w") as f:
        json.dump([], f)
    fd2, output = tempfile.mkstemp(suffix=".csv")
    os.close(fd2)
    with pytest.raises(ValueError, match="non-empty"):
        convert(input_path, output, "json", "csv")
    os.unlink(input_path)
    os.unlink(output)


def test_unsupported_source():
    with pytest.raises(ValueError, match="Unsupported source format"):
        convert("input.xyz", "output.json", "xyz", "json")


def test_unsupported_target(sample_png):
    with pytest.raises(ValueError, match="Cannot convert"):
        convert(sample_png, "output.pdf", "png", "pdf")
