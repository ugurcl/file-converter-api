from concurrent.futures import ThreadPoolExecutor
from typing import Optional

from src.config import MAX_WORKERS
from src.converter import convert
from src.database import JobDatabase
from src.logger import get_logger
from src.storage import FileStorage

logger = get_logger(__name__)


class TaskManager:
    def __init__(self, db: JobDatabase, storage: FileStorage):
        self.db = db
        self.storage = storage
        self.executor = ThreadPoolExecutor(max_workers=MAX_WORKERS)
        self._listeners: dict[str, list] = {}

    def submit_conversion(
        self,
        job_id: str,
        input_path: str,
        target_format: str,
        source_format: str,
        width: Optional[int] = None,
        height: Optional[int] = None,
        quality: int = 85,
    ):
        self.executor.submit(
            self._run_conversion,
            job_id,
            input_path,
            target_format,
            source_format,
            width,
            height,
            quality,
        )

    def _run_conversion(
        self,
        job_id: str,
        input_path: str,
        target_format: str,
        source_format: str,
        width: Optional[int],
        height: Optional[int],
        quality: int,
    ):
        self.db.update_job(job_id, status="processing")
        self._notify(job_id, "processing")

        output_path = self.storage.get_output_path(job_id, target_format)

        try:
            convert(
                input_path=input_path,
                output_path=output_path,
                source_format=source_format,
                target_format=target_format,
                width=width,
                height=height,
                quality=quality,
            )
            self.db.update_job(job_id, status="completed", output_path=output_path)
            self._notify(job_id, "completed")
            logger.info(f"Job {job_id} completed")
        except Exception as e:
            self.db.update_job(job_id, status="failed", error=str(e))
            self._notify(job_id, "failed")
            logger.error(f"Job {job_id} failed: {e}")
        finally:
            self.storage.delete_files(input_path)

    def add_listener(self, job_id: str, callback):
        if job_id not in self._listeners:
            self._listeners[job_id] = []
        self._listeners[job_id].append(callback)

    def remove_listener(self, job_id: str, callback):
        if job_id in self._listeners:
            self._listeners[job_id] = [c for c in self._listeners[job_id] if c != callback]
            if not self._listeners[job_id]:
                del self._listeners[job_id]

    def _notify(self, job_id: str, status: str):
        for callback in self._listeners.get(job_id, []):
            try:
                callback(status)
            except Exception:
                pass

    def shutdown(self):
        self.executor.shutdown(wait=False)
