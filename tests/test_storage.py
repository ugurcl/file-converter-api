import os


def test_save_upload(temp_storage):
    content = b"hello world"
    path, name = temp_storage.save_upload(content, "test.txt")
    assert os.path.exists(path)
    assert name.endswith(".txt")
    with open(path, "rb") as f:
        assert f.read() == content


def test_get_output_path(temp_storage):
    path = temp_storage.get_output_path("abc123", "png")
    assert path.endswith("abc123.png")


def test_delete_files(temp_storage):
    content = b"test data"
    path, _ = temp_storage.save_upload(content, "delete_me.txt")
    assert os.path.exists(path)
    temp_storage.delete_files(path)
    assert not os.path.exists(path)


def test_get_file_size(temp_storage):
    content = b"12345"
    path, _ = temp_storage.save_upload(content, "size.txt")
    assert temp_storage.get_file_size(path) == 5


def test_file_exists(temp_storage):
    content = b"exists"
    path, _ = temp_storage.save_upload(content, "exists.txt")
    assert temp_storage.file_exists(path)
    assert not temp_storage.file_exists("/nonexistent/path.txt")


def test_delete_nonexistent(temp_storage):
    temp_storage.delete_files("/nonexistent/file.txt")
