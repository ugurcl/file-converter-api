import os
import uuid

from src.config import OUTPUT_DIR, UPLOAD_DIR
from src.logger import get_logger

logger = get_logger(__name__)


class FileStorage:
    def __init__(self, upload_dir: str = UPLOAD_DIR, output_dir: str = OUTPUT_DIR):
        self.upload_dir = upload_dir
        self.output_dir = output_dir
        os.makedirs(self.upload_dir, exist_ok=True)
        os.makedirs(self.output_dir, exist_ok=True)

    def save_upload(self, content: bytes, original_filename: str) -> tuple[str, str]:
        ext = os.path.splitext(original_filename)[1].lower()
        unique_name = f"{uuid.uuid4().hex[:16]}{ext}"
        path = os.path.join(self.upload_dir, unique_name)
        with open(path, "wb") as f:
            f.write(content)
        logger.info(f"Saved upload: {path} ({len(content)} bytes)")
        return path, unique_name

    def get_output_path(self, job_id: str, target_format: str) -> str:
        filename = f"{job_id}.{target_format}"
        return os.path.join(self.output_dir, filename)

    def delete_files(self, *paths: str):
        for path in paths:
            if path and os.path.exists(path):
                os.remove(path)
                logger.info(f"Deleted: {path}")

    def get_file_size(self, path: str) -> int:
        if path and os.path.exists(path):
            return os.path.getsize(path)
        return 0

    def file_exists(self, path: str) -> bool:
        return path is not None and os.path.exists(path)
