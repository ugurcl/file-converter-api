import os
import tempfile
import time

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from src.database import JobDatabase
from src.storage import FileStorage
from src.tasks import TaskManager


@pytest.fixture
def client():
    fd, db_path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    upload_dir = tempfile.mkdtemp()
    output_dir = tempfile.mkdtemp()

    temp_db = JobDatabase(db_path=db_path)
    temp_storage = FileStorage(upload_dir=upload_dir, output_dir=output_dir)
    temp_task_manager = TaskManager(temp_db, temp_storage)

    from src import api as api_module

    api_module.db = temp_db
    api_module.storage = temp_storage
    api_module.task_manager = temp_task_manager

    yield TestClient(api_module.app), temp_db, temp_storage

    temp_task_manager.shutdown()
    import shutil

    shutil.rmtree(upload_dir, ignore_errors=True)
    shutil.rmtree(output_dir, ignore_errors=True)
    os.unlink(db_path)


def _create_test_png():
    fd, path = tempfile.mkstemp(suffix=".png")
    os.close(fd)
    img = Image.new("RGB", (100, 100), (255, 0, 0))
    img.save(path, "PNG")
    return path


def _create_test_csv():
    fd, path = tempfile.mkstemp(suffix=".csv")
    os.close(fd)
    with open(path, "w", encoding="utf-8") as f:
        f.write("name,age\nAlice,30\nBob,25\n")
    return path


def test_health(client):
    test_client, _, _ = client
    r = test_client.get("/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


def test_formats(client):
    test_client, _, _ = client
    r = test_client.get("/formats")
    assert r.status_code == 200
    data = r.json()
    assert "png" in data
    assert "csv" in data


def test_convert_image(client):
    test_client, db, _ = client
    png_path = _create_test_png()
    with open(png_path, "rb") as f:
        r = test_client.post(
            "/convert?target_format=jpg",
            files={"file": ("test.png", f, "image/png")},
        )
    os.unlink(png_path)
    assert r.status_code == 200
    data = r.json()
    assert data["status"] == "pending"
    assert "job_id" in data

    time.sleep(1)
    job = db.get_job(data["job_id"])
    assert job["status"] == "completed"


def test_convert_csv_to_json(client):
    test_client, db, _ = client
    csv_path = _create_test_csv()
    with open(csv_path, "rb") as f:
        r = test_client.post(
            "/convert?target_format=json",
            files={"file": ("data.csv", f, "text/csv")},
        )
    os.unlink(csv_path)
    assert r.status_code == 200
    data = r.json()
    assert data["target_format"] == "json"

    time.sleep(1)
    job = db.get_job(data["job_id"])
    assert job["status"] == "completed"


def test_convert_unsupported_format(client):
    test_client, _, _ = client
    fd, path = tempfile.mkstemp(suffix=".xyz")
    os.close(fd)
    with open(path, "wb") as f:
        f.write(b"data")
    with open(path, "rb") as f:
        r = test_client.post(
            "/convert?target_format=json",
            files={"file": ("test.xyz", f, "application/octet-stream")},
        )
    os.unlink(path)
    assert r.status_code == 400


def test_convert_invalid_target(client):
    test_client, _, _ = client
    png_path = _create_test_png()
    with open(png_path, "rb") as f:
        r = test_client.post(
            "/convert?target_format=pdf",
            files={"file": ("test.png", f, "image/png")},
        )
    os.unlink(png_path)
    assert r.status_code == 400


def test_get_job(client):
    test_client, db, _ = client
    job_id = db.create_job("test.png", "png", "jpg", 1024)
    r = test_client.get(f"/jobs/{job_id}")
    assert r.status_code == 200
    assert r.json()["filename"] == "test.png"


def test_get_job_not_found(client):
    test_client, _, _ = client
    r = test_client.get("/jobs/nonexistent")
    assert r.status_code == 404


def test_list_jobs(client):
    test_client, db, _ = client
    db.create_job("a.png", "png", "jpg", 100)
    db.create_job("b.csv", "csv", "json", 200)
    r = test_client.get("/jobs")
    assert r.status_code == 200
    assert len(r.json()) == 2


def test_delete_job(client):
    test_client, db, _ = client
    job_id = db.create_job("test.png", "png", "jpg", 1024)
    r = test_client.delete(f"/jobs/{job_id}")
    assert r.status_code == 200
    assert db.get_job(job_id) is None


def test_delete_job_not_found(client):
    test_client, _, _ = client
    r = test_client.delete("/jobs/nonexistent")
    assert r.status_code == 404


def test_download_not_completed(client):
    test_client, db, _ = client
    job_id = db.create_job("test.png", "png", "jpg", 1024)
    r = test_client.get(f"/jobs/{job_id}/download")
    assert r.status_code == 400


def test_download_completed(client):
    test_client, db, storage = client
    job_id = db.create_job("test.png", "png", "jpg", 1024)
    output_path = storage.get_output_path(job_id, "jpg")
    img = Image.new("RGB", (10, 10), (0, 0, 0))
    img.save(output_path, "JPEG")
    db.update_job(job_id, status="completed", output_path=output_path)

    r = test_client.get(f"/jobs/{job_id}/download")
    assert r.status_code == 200
    assert len(r.content) > 0
