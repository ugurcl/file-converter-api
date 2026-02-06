import csv
import json
import os
import sys
import tempfile

import pytest
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.database import JobDatabase
from src.storage import FileStorage


@pytest.fixture
def temp_db():
    fd, path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    db = JobDatabase(db_path=path)
    yield db
    os.unlink(path)


@pytest.fixture
def temp_storage():
    upload_dir = tempfile.mkdtemp()
    output_dir = tempfile.mkdtemp()
    storage = FileStorage(upload_dir=upload_dir, output_dir=output_dir)
    yield storage
    import shutil

    shutil.rmtree(upload_dir, ignore_errors=True)
    shutil.rmtree(output_dir, ignore_errors=True)


@pytest.fixture
def sample_png():
    fd, path = tempfile.mkstemp(suffix=".png")
    os.close(fd)
    img = Image.new("RGBA", (100, 100), (255, 0, 0, 255))
    img.save(path, "PNG")
    yield path
    if os.path.exists(path):
        os.unlink(path)


@pytest.fixture
def sample_jpg():
    fd, path = tempfile.mkstemp(suffix=".jpg")
    os.close(fd)
    img = Image.new("RGB", (200, 150), (0, 255, 0))
    img.save(path, "JPEG")
    yield path
    if os.path.exists(path):
        os.unlink(path)


@pytest.fixture
def sample_csv():
    fd, path = tempfile.mkstemp(suffix=".csv")
    os.close(fd)
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["name", "age", "city"])
        writer.writerow(["Alice", "30", "New York"])
        writer.writerow(["Bob", "25", "London"])
    yield path
    if os.path.exists(path):
        os.unlink(path)


@pytest.fixture
def sample_tsv():
    fd, path = tempfile.mkstemp(suffix=".tsv")
    os.close(fd)
    with open(path, "w", encoding="utf-8") as f:
        f.write("name\tage\tcity\n")
        f.write("Alice\t30\tNew York\n")
        f.write("Bob\t25\tLondon\n")
    yield path
    if os.path.exists(path):
        os.unlink(path)


@pytest.fixture
def sample_json():
    fd, path = tempfile.mkstemp(suffix=".json")
    os.close(fd)
    data = [
        {"name": "Alice", "age": 30, "city": "New York"},
        {"name": "Bob", "age": 25, "city": "London"},
    ]
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f)
    yield path
    if os.path.exists(path):
        os.unlink(path)


@pytest.fixture
def sample_yaml():
    fd, path = tempfile.mkstemp(suffix=".yaml")
    os.close(fd)
    with open(path, "w", encoding="utf-8") as f:
        f.write("name: Alice\nage: 30\ncity: New York\n")
    yield path
    if os.path.exists(path):
        os.unlink(path)


@pytest.fixture
def sample_toml():
    fd, path = tempfile.mkstemp(suffix=".toml")
    os.close(fd)
    with open(path, "w", encoding="utf-8") as f:
        f.write('name = "Alice"\nage = 30\ncity = "New York"\n')
    yield path
    if os.path.exists(path):
        os.unlink(path)


@pytest.fixture
def sample_xml():
    fd, path = tempfile.mkstemp(suffix=".xml")
    os.close(fd)
    with open(path, "w", encoding="utf-8") as f:
        f.write(
            '<?xml version="1.0" encoding="utf-8"?>\n'
            "<root><name>Alice</name><age>30</age></root>"
        )
    yield path
    if os.path.exists(path):
        os.unlink(path)


@pytest.fixture
def sample_md():
    fd, path = tempfile.mkstemp(suffix=".md")
    os.close(fd)
    with open(path, "w", encoding="utf-8") as f:
        f.write("# Hello\n\nThis is **bold** text.\n\n- Item 1\n- Item 2\n")
    yield path
    if os.path.exists(path):
        os.unlink(path)


@pytest.fixture
def sample_html():
    fd, path = tempfile.mkstemp(suffix=".html")
    os.close(fd)
    with open(path, "w", encoding="utf-8") as f:
        f.write(
            "<html><body><h1>Title</h1><p>Paragraph text.</p>"
            "<script>alert('x')</script></body></html>"
        )
    yield path
    if os.path.exists(path):
        os.unlink(path)
