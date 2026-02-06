import csv
import io
import json
from html.parser import HTMLParser
from typing import Optional

import markdown
import pdfplumber
import xmltodict
import yaml
from openpyxl import Workbook, load_workbook
from PIL import Image

from src.logger import get_logger

logger = get_logger(__name__)

MAX_IMAGE_DIMENSION = 10000

SUPPORTED_CONVERSIONS = {
    "png": ["jpg", "webp", "bmp", "gif", "tiff", "ico"],
    "jpg": ["png", "webp", "bmp", "gif", "tiff", "ico"],
    "jpeg": ["png", "webp", "bmp", "gif", "tiff", "ico"],
    "webp": ["png", "jpg", "bmp", "gif", "tiff", "ico"],
    "bmp": ["png", "jpg", "webp", "gif", "tiff", "ico"],
    "gif": ["png", "jpg", "webp", "bmp", "tiff", "ico"],
    "tiff": ["png", "jpg", "webp", "bmp", "gif", "ico"],
    "ico": ["png", "jpg", "webp", "bmp", "gif", "tiff"],
    "csv": ["json", "xlsx", "tsv"],
    "tsv": ["csv", "json", "xlsx"],
    "json": ["csv", "xml", "yaml", "tsv"],
    "xml": ["json"],
    "yaml": ["json", "toml"],
    "yml": ["json", "toml"],
    "toml": ["json", "yaml"],
    "md": ["html", "txt"],
    "html": ["txt"],
    "xlsx": ["csv", "json", "tsv"],
    "pdf": ["txt"],
}

IMAGE_FORMATS = {"png", "jpg", "jpeg", "webp", "bmp", "gif", "tiff", "ico"}


class _HTMLTextExtractor(HTMLParser):
    def __init__(self):
        super().__init__()
        self._parts = []
        self._skip = False

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style"):
            self._skip = True

    def handle_endtag(self, tag):
        if tag in ("script", "style"):
            self._skip = False
        if tag in ("p", "div", "br", "h1", "h2", "h3", "h4", "h5", "h6", "li", "tr"):
            self._parts.append("\n")

    def handle_data(self, data):
        if not self._skip:
            self._parts.append(data)

    def get_text(self):
        return "".join(self._parts).strip()


def get_supported_formats() -> dict:
    return SUPPORTED_CONVERSIONS


def convert(
    input_path: str,
    output_path: str,
    source_format: str,
    target_format: str,
    width: Optional[int] = None,
    height: Optional[int] = None,
    quality: int = 85,
):
    source = source_format.lower().strip(".")
    target = target_format.lower().strip(".")

    if source not in SUPPORTED_CONVERSIONS:
        raise ValueError(f"Unsupported source format: {source}")
    if target not in SUPPORTED_CONVERSIONS.get(source, []):
        raise ValueError(f"Cannot convert {source} to {target}")

    if width is not None and (width <= 0 or width > MAX_IMAGE_DIMENSION):
        raise ValueError(f"Width must be between 1 and {MAX_IMAGE_DIMENSION}")
    if height is not None and (height <= 0 or height > MAX_IMAGE_DIMENSION):
        raise ValueError(f"Height must be between 1 and {MAX_IMAGE_DIMENSION}")

    converters = {
        ("image", "image"): lambda: _convert_image(
            input_path, output_path, target, width, height, quality
        ),
        ("csv", "json"): lambda: _csv_to_json(input_path, output_path),
        ("csv", "xlsx"): lambda: _csv_to_xlsx(input_path, output_path),
        ("csv", "tsv"): lambda: _delimited_convert(input_path, output_path, ",", "\t"),
        ("tsv", "csv"): lambda: _delimited_convert(input_path, output_path, "\t", ","),
        ("tsv", "json"): lambda: _dsv_to_json(input_path, output_path, "\t"),
        ("tsv", "xlsx"): lambda: _dsv_to_xlsx(input_path, output_path, "\t"),
        ("json", "csv"): lambda: _json_to_csv(input_path, output_path),
        ("json", "tsv"): lambda: _json_to_dsv(input_path, output_path, "\t"),
        ("json", "xml"): lambda: _json_to_xml(input_path, output_path),
        ("json", "yaml"): lambda: _json_to_yaml(input_path, output_path),
        ("xml", "json"): lambda: _xml_to_json(input_path, output_path),
        ("yaml", "json"): lambda: _yaml_to_json(input_path, output_path),
        ("yml", "json"): lambda: _yaml_to_json(input_path, output_path),
        ("yaml", "toml"): lambda: _yaml_to_toml(input_path, output_path),
        ("yml", "toml"): lambda: _yaml_to_toml(input_path, output_path),
        ("toml", "json"): lambda: _toml_to_json(input_path, output_path),
        ("toml", "yaml"): lambda: _toml_to_yaml(input_path, output_path),
        ("md", "html"): lambda: _md_to_html(input_path, output_path),
        ("md", "txt"): lambda: _md_to_txt(input_path, output_path),
        ("html", "txt"): lambda: _html_to_txt(input_path, output_path),
        ("xlsx", "csv"): lambda: _xlsx_to_csv(input_path, output_path),
        ("xlsx", "json"): lambda: _xlsx_to_json(input_path, output_path),
        ("xlsx", "tsv"): lambda: _xlsx_to_dsv(input_path, output_path, "\t"),
        ("pdf", "txt"): lambda: _pdf_to_txt(input_path, output_path),
    }

    if source in IMAGE_FORMATS and target in IMAGE_FORMATS:
        key = ("image", "image")
    else:
        key = (source, target)

    handler = converters.get(key)
    if not handler:
        raise ValueError(f"Conversion {source} -> {target} not implemented")

    handler()
    logger.info(f"Converted {source} -> {target}: {output_path}")


def _convert_image(
    input_path: str,
    output_path: str,
    target: str,
    width: Optional[int],
    height: Optional[int],
    quality: int,
):
    try:
        img = Image.open(input_path)
    except Exception as e:
        raise ValueError(f"Cannot open image: {e}")

    if img.mode == "RGBA" and target in ("jpg", "jpeg", "bmp", "ico"):
        bg = Image.new("RGB", img.size, (255, 255, 255))
        bg.paste(img, mask=img.split()[3])
        img = bg
    elif img.mode not in ("RGB", "RGBA"):
        img = img.convert("RGB")

    if width or height:
        orig_w, orig_h = img.size
        if width and height:
            img = img.resize((width, height), Image.LANCZOS)
        elif width:
            ratio = width / orig_w
            img = img.resize((width, int(orig_h * ratio)), Image.LANCZOS)
        else:
            ratio = height / orig_h
            img = img.resize((int(orig_w * ratio), height), Image.LANCZOS)

    save_format = target.upper()
    if save_format == "JPG":
        save_format = "JPEG"

    save_kwargs = {"format": save_format}
    if save_format in ("JPEG", "WEBP"):
        save_kwargs["quality"] = quality

    img.save(output_path, **save_kwargs)
    img.close()


def _read_text(path: str) -> str:
    for encoding in ("utf-8-sig", "utf-8", "latin-1"):
        try:
            with open(path, "r", encoding=encoding) as f:
                return f.read()
        except (UnicodeDecodeError, UnicodeError):
            continue
    raise ValueError("Cannot decode file: unsupported encoding")


def _csv_to_json(input_path: str, output_path: str):
    text = _read_text(input_path)
    reader = csv.DictReader(io.StringIO(text))
    rows = list(reader)
    if not rows:
        raise ValueError("CSV file is empty or has no data rows")
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(rows, f, indent=2, ensure_ascii=False)


def _dsv_to_json(input_path: str, output_path: str, delimiter: str):
    text = _read_text(input_path)
    reader = csv.DictReader(io.StringIO(text), delimiter=delimiter)
    rows = list(reader)
    if not rows:
        raise ValueError("File is empty or has no data rows")
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(rows, f, indent=2, ensure_ascii=False)


def _json_to_csv(input_path: str, output_path: str):
    text = _read_text(input_path)
    data = json.loads(text)
    if not isinstance(data, list) or len(data) == 0:
        raise ValueError("JSON must be a non-empty array of objects")
    fieldnames = list(data[0].keys())
    with open(output_path, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(data)


def _json_to_dsv(input_path: str, output_path: str, delimiter: str):
    text = _read_text(input_path)
    data = json.loads(text)
    if not isinstance(data, list) or len(data) == 0:
        raise ValueError("JSON must be a non-empty array of objects")
    fieldnames = list(data[0].keys())
    with open(output_path, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(
            f, fieldnames=fieldnames, delimiter=delimiter, extrasaction="ignore"
        )
        writer.writeheader()
        writer.writerows(data)


def _json_to_xml(input_path: str, output_path: str):
    text = _read_text(input_path)
    data = json.loads(text)
    wrapped = {"root": {"item": data}} if isinstance(data, list) else data
    xml_str = xmltodict.unparse(wrapped, pretty=True)
    with open(output_path, "w", encoding="utf-8") as f:
        f.write(xml_str)


def _json_to_yaml(input_path: str, output_path: str):
    text = _read_text(input_path)
    data = json.loads(text)
    with open(output_path, "w", encoding="utf-8") as f:
        yaml.dump(data, f, default_flow_style=False, allow_unicode=True)


def _xml_to_json(input_path: str, output_path: str):
    text = _read_text(input_path)
    try:
        data = xmltodict.parse(text)
    except Exception as e:
        raise ValueError(f"Invalid XML: {e}")
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)


def _yaml_to_json(input_path: str, output_path: str):
    text = _read_text(input_path)
    try:
        data = yaml.safe_load(text)
    except yaml.YAMLError as e:
        raise ValueError(f"Invalid YAML: {e}")
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)


def _yaml_to_toml(input_path: str, output_path: str):
    text = _read_text(input_path)
    try:
        data = yaml.safe_load(text)
    except yaml.YAMLError as e:
        raise ValueError(f"Invalid YAML: {e}")
    if not isinstance(data, dict):
        raise ValueError("TOML requires a top-level mapping/object")
    import tomli_w

    with open(output_path, "wb") as f:
        tomli_w.dump(data, f)


def _toml_to_json(input_path: str, output_path: str):
    try:
        import tomllib
    except ImportError:
        import tomli as tomllib
    with open(input_path, "rb") as f:
        try:
            data = tomllib.load(f)
        except Exception as e:
            raise ValueError(f"Invalid TOML: {e}")
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)


def _toml_to_yaml(input_path: str, output_path: str):
    try:
        import tomllib
    except ImportError:
        import tomli as tomllib
    with open(input_path, "rb") as f:
        try:
            data = tomllib.load(f)
        except Exception as e:
            raise ValueError(f"Invalid TOML: {e}")
    with open(output_path, "w", encoding="utf-8") as f:
        yaml.dump(data, f, default_flow_style=False, allow_unicode=True)


def _md_to_html(input_path: str, output_path: str):
    text = _read_text(input_path)
    html = markdown.markdown(text, extensions=["tables", "fenced_code"])
    with open(output_path, "w", encoding="utf-8") as f:
        f.write(html)


def _md_to_txt(input_path: str, output_path: str):
    text = _read_text(input_path)
    html = markdown.markdown(text)
    extractor = _HTMLTextExtractor()
    extractor.feed(html)
    with open(output_path, "w", encoding="utf-8") as f:
        f.write(extractor.get_text())


def _html_to_txt(input_path: str, output_path: str):
    text = _read_text(input_path)
    extractor = _HTMLTextExtractor()
    extractor.feed(text)
    with open(output_path, "w", encoding="utf-8") as f:
        f.write(extractor.get_text())


def _delimited_convert(
    input_path: str, output_path: str, in_delim: str, out_delim: str
):
    text = _read_text(input_path)
    reader = csv.reader(io.StringIO(text), delimiter=in_delim)
    with open(output_path, "w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f, delimiter=out_delim)
        for row in reader:
            writer.writerow(row)


def _csv_to_xlsx(input_path: str, output_path: str):
    text = _read_text(input_path)
    wb = Workbook()
    ws = wb.active
    reader = csv.reader(io.StringIO(text))
    for row in reader:
        ws.append(row)
    wb.save(output_path)
    wb.close()


def _dsv_to_xlsx(input_path: str, output_path: str, delimiter: str):
    text = _read_text(input_path)
    wb = Workbook()
    ws = wb.active
    reader = csv.reader(io.StringIO(text), delimiter=delimiter)
    for row in reader:
        ws.append(row)
    wb.save(output_path)
    wb.close()


def _xlsx_to_csv(input_path: str, output_path: str):
    wb = load_workbook(input_path, read_only=True)
    ws = wb.active
    with open(output_path, "w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)
        for row in ws.iter_rows(values_only=True):
            writer.writerow(row)
    wb.close()


def _xlsx_to_dsv(input_path: str, output_path: str, delimiter: str):
    wb = load_workbook(input_path, read_only=True)
    ws = wb.active
    with open(output_path, "w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f, delimiter=delimiter)
        for row in ws.iter_rows(values_only=True):
            writer.writerow(row)
    wb.close()


def _xlsx_to_json(input_path: str, output_path: str):
    wb = load_workbook(input_path, read_only=True)
    ws = wb.active
    rows = list(ws.iter_rows(values_only=True))
    wb.close()

    if len(rows) < 2:
        raise ValueError("XLSX must have at least a header row and one data row")

    headers = [str(h) if h else f"col_{i}" for i, h in enumerate(rows[0])]
    data = []
    for row in rows[1:]:
        data.append(dict(zip(headers, [v if v is not None else "" for v in row])))

    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False, default=str)


def _pdf_to_txt(input_path: str, output_path: str):
    text_parts = []
    try:
        with pdfplumber.open(input_path) as pdf:
            for page in pdf.pages:
                text = page.extract_text()
                if text:
                    text_parts.append(text)
    except Exception as e:
        raise ValueError(f"Cannot read PDF: {e}")

    if not text_parts:
        raise ValueError("Could not extract text from PDF")

    with open(output_path, "w", encoding="utf-8") as f:
        f.write("\n\n".join(text_parts))
