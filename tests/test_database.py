def test_create_and_get_job(temp_db):
    job_id = temp_db.create_job("test.png", "png", "jpg", 1024)
    job = temp_db.get_job(job_id)
    assert job is not None
    assert job["filename"] == "test.png"
    assert job["status"] == "pending"


def test_update_job_status(temp_db):
    job_id = temp_db.create_job("test.png", "png", "jpg", 1024)
    temp_db.update_job(job_id, status="completed", output_path="/tmp/out.jpg")
    job = temp_db.get_job(job_id)
    assert job["status"] == "completed"
    assert job["completed_at"] is not None
    assert job["output_path"] == "/tmp/out.jpg"


def test_update_job_error(temp_db):
    job_id = temp_db.create_job("test.png", "png", "jpg", 1024)
    temp_db.update_job(job_id, status="failed", error="conversion error")
    job = temp_db.get_job(job_id)
    assert job["status"] == "failed"
    assert job["error"] == "conversion error"


def test_list_jobs(temp_db):
    temp_db.create_job("a.png", "png", "jpg", 100)
    temp_db.create_job("b.csv", "csv", "json", 200)
    temp_db.create_job("c.xml", "xml", "json", 300)
    jobs = temp_db.list_jobs()
    assert len(jobs) == 3


def test_list_jobs_with_status_filter(temp_db):
    id1 = temp_db.create_job("a.png", "png", "jpg", 100)
    temp_db.create_job("b.csv", "csv", "json", 200)
    temp_db.update_job(id1, status="completed")
    jobs = temp_db.list_jobs(status="completed")
    assert len(jobs) == 1
    assert jobs[0]["id"] == id1


def test_list_jobs_pagination(temp_db):
    for i in range(5):
        temp_db.create_job(f"file{i}.png", "png", "jpg", 100)
    page1 = temp_db.list_jobs(limit=2, offset=0)
    page2 = temp_db.list_jobs(limit=2, offset=2)
    assert len(page1) == 2
    assert len(page2) == 2
    assert page1[0]["id"] != page2[0]["id"]


def test_delete_job(temp_db):
    job_id = temp_db.create_job("test.png", "png", "jpg", 1024)
    assert temp_db.delete_job(job_id)
    assert temp_db.get_job(job_id) is None


def test_delete_nonexistent_job(temp_db):
    assert not temp_db.delete_job("nonexistent")


def test_get_job_count(temp_db):
    assert temp_db.get_job_count() == 0
    temp_db.create_job("a.png", "png", "jpg", 100)
    temp_db.create_job("b.csv", "csv", "json", 200)
    assert temp_db.get_job_count() == 2


def test_get_nonexistent_job(temp_db):
    assert temp_db.get_job("nonexistent") is None


def test_reset(temp_db):
    temp_db.create_job("a.png", "png", "jpg", 100)
    temp_db.create_job("b.csv", "csv", "json", 200)
    temp_db.reset()
    assert temp_db.get_job_count() == 0
