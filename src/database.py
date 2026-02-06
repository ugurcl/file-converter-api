import sqlite3
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from typing import Optional

from src.config import DB_PATH
from src.logger import get_logger

logger = get_logger(__name__)


class JobDatabase:
    def __init__(self, db_path: str = DB_PATH):
        self.db_path = db_path
        self._init_db()

    @contextmanager
    def _connect(self):
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
        finally:
            conn.close()

    def _init_db(self):
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS jobs (
                    id TEXT PRIMARY KEY,
                    filename TEXT NOT NULL,
                    source_format TEXT NOT NULL,
                    target_format TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'pending',
                    created_at TEXT NOT NULL,
                    completed_at TEXT,
                    output_path TEXT,
                    error TEXT,
                    file_size INTEGER DEFAULT 0,
                    options TEXT
                )
                """
            )
            conn.execute("CREATE INDEX IF NOT EXISTS idx_jobs_status ON jobs(status)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_jobs_created ON jobs(created_at)")
            conn.commit()
        logger.info(f"Database initialized at {self.db_path}")

    def create_job(
        self,
        filename: str,
        source_format: str,
        target_format: str,
        file_size: int = 0,
        options: str = "",
    ) -> str:
        job_id = uuid.uuid4().hex[:12]
        now = datetime.now(timezone.utc).isoformat()
        with self._connect() as conn:
            conn.execute(
                "INSERT INTO jobs (id, filename, source_format, target_format, status, "
                "created_at, file_size, options) VALUES (?, ?, ?, ?, 'pending', ?, ?, ?)",
                (job_id, filename, source_format, target_format, now, file_size, options),
            )
            conn.commit()
        return job_id

    def update_job(
        self,
        job_id: str,
        status: Optional[str] = None,
        output_path: Optional[str] = None,
        error: Optional[str] = None,
    ):
        updates = []
        params = []

        if status:
            updates.append("status = ?")
            params.append(status)
            if status in ("completed", "failed"):
                updates.append("completed_at = ?")
                params.append(datetime.now(timezone.utc).isoformat())

        if output_path:
            updates.append("output_path = ?")
            params.append(output_path)

        if error:
            updates.append("error = ?")
            params.append(error)

        if updates:
            params.append(job_id)
            with self._connect() as conn:
                conn.execute(
                    f"UPDATE jobs SET {', '.join(updates)} WHERE id = ?", params
                )
                conn.commit()

    def get_job(self, job_id: str) -> Optional[dict]:
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM jobs WHERE id = ?", (job_id,)).fetchone()
        if row:
            return dict(row)
        return None

    def list_jobs(
        self,
        limit: int = 20,
        offset: int = 0,
        status: Optional[str] = None,
    ) -> list[dict]:
        query = "SELECT * FROM jobs"
        params: list = []
        if status:
            query += " WHERE status = ?"
            params.append(status)
        query += " ORDER BY created_at DESC LIMIT ? OFFSET ?"
        params.extend([limit, offset])
        with self._connect() as conn:
            rows = conn.execute(query, params).fetchall()
        return [dict(r) for r in rows]

    def get_job_count(self) -> int:
        with self._connect() as conn:
            count = conn.execute("SELECT COUNT(*) FROM jobs").fetchone()[0]
        return count

    def delete_job(self, job_id: str) -> bool:
        with self._connect() as conn:
            cursor = conn.execute("DELETE FROM jobs WHERE id = ?", (job_id,))
            conn.commit()
        return cursor.rowcount > 0

    def delete_expired_jobs(self, hours: int = 24) -> list[dict]:
        cutoff = datetime.now(timezone.utc)
        cutoff_str = cutoff.isoformat()
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM jobs WHERE completed_at IS NOT NULL "
                "AND completed_at < datetime(?, '-' || ? || ' hours')",
                (cutoff_str, hours),
            ).fetchall()
            expired = [dict(r) for r in rows]
            if expired:
                ids = [j["id"] for j in expired]
                placeholders = ",".join(["?"] * len(ids))
                conn.execute(f"DELETE FROM jobs WHERE id IN ({placeholders})", ids)
                conn.commit()
        return expired

    def reset(self):
        with self._connect() as conn:
            conn.execute("DELETE FROM jobs")
            conn.commit()
