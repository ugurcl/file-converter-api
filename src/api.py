import asyncio
import os
import re
import sys
import threading
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from fastapi import Depends, FastAPI, File, HTTPException, Query, Request, Security, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.security import APIKeyHeader
from slowapi import Limiter
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_remote_address
from starlette.responses import JSONResponse
from starlette.websockets import WebSocket, WebSocketDisconnect

from src.config import API_HOST, API_KEY, API_PORT, MAX_FILE_SIZE, RATE_LIMIT
from src.converter import SUPPORTED_CONVERSIONS, get_supported_formats
from src.database import JobDatabase
from src.logger import get_logger
from src.storage import FileStorage
from src.tasks import TaskManager

logger = get_logger(__name__)

app = FastAPI(
    title="File Converter API",
    description="Convert files between 20+ formats with async processing and real-time status updates",
    version="1.0.0",
)

limiter = Limiter(key_func=get_remote_address)
app.state.limiter = limiter

ALLOWED_ORIGINS = os.getenv("ALLOWED_ORIGINS", "").split(",")
ALLOWED_ORIGINS = [o.strip() for o in ALLOWED_ORIGINS if o.strip()]

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS or ["*"],
    allow_methods=["GET", "POST", "DELETE"],
    allow_headers=["X-API-Key", "Content-Type"],
)


@app.exception_handler(RateLimitExceeded)
async def rate_limit_handler(request: Request, exc: RateLimitExceeded):
    return JSONResponse(
        status_code=429,
        content={"detail": "Rate limit exceeded", "retry_after": str(exc.detail)},
    )


api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)


async def verify_api_key(key: str = Security(api_key_header)):
    if not API_KEY:
        return
    if key != API_KEY:
        raise HTTPException(status_code=401, detail="Invalid API key")


db = JobDatabase()
storage = FileStorage()
task_manager = TaskManager(db, storage)

FILENAME_RE = re.compile(r"[^\w\s\-.]", re.UNICODE)


def _sanitize_filename(name: str) -> str:
    name = os.path.basename(name)
    name = FILENAME_RE.sub("_", name)
    return name[:255] if name else "unknown"


def _cleanup_expired_jobs():
    while True:
        try:
            expired = db.delete_expired_jobs(hours=24)
            for job in expired:
                if job.get("output_path"):
                    storage.delete_files(job["output_path"])
            if expired:
                logger.info(f"Cleaned up {len(expired)} expired jobs")
        except Exception as e:
            logger.error(f"Cleanup error: {e}")
        time.sleep(3600)


_cleanup_thread = threading.Thread(target=_cleanup_expired_jobs, daemon=True)
_cleanup_thread.start()


@app.get("/health")
def health():
    return {
        "status": "ok",
        "jobs": db.get_job_count(),
        "supported_formats": len(SUPPORTED_CONVERSIONS),
    }


@app.get("/formats", dependencies=[Depends(verify_api_key)])
def formats():
    return get_supported_formats()


@app.post("/convert", dependencies=[Depends(verify_api_key)])
@limiter.limit(RATE_LIMIT)
async def convert_file(
    request: Request,
    file: UploadFile = File(...),
    target_format: str = Query(..., description="Target format (e.g. jpg, png, json)"),
    width: int = Query(None, gt=0, le=10000, description="Resize width (images only)"),
    height: int = Query(None, gt=0, le=10000, description="Resize height (images only)"),
    quality: int = Query(85, ge=1, le=100, description="Quality 1-100 (images only)"),
):
    content = await file.read()
    if len(content) == 0:
        raise HTTPException(status_code=400, detail="Empty file")
    if len(content) > MAX_FILE_SIZE:
        raise HTTPException(
            status_code=413,
            detail=f"File too large. Maximum size: {MAX_FILE_SIZE // 1048576}MB",
        )

    filename = _sanitize_filename(file.filename or "unknown")
    ext = os.path.splitext(filename)[1].lower().strip(".")

    if not ext:
        raise HTTPException(status_code=400, detail="Cannot determine file format")

    target = target_format.lower().strip(".")

    if ext not in SUPPORTED_CONVERSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported source format: {ext}. Supported: {', '.join(sorted(SUPPORTED_CONVERSIONS.keys()))}",
        )
    if target not in SUPPORTED_CONVERSIONS.get(ext, []):
        raise HTTPException(
            status_code=400,
            detail=f"Cannot convert {ext} to {target}. Supported targets: {', '.join(SUPPORTED_CONVERSIONS[ext])}",
        )

    upload_path, _ = storage.save_upload(content, filename)

    job_id = db.create_job(
        filename=filename,
        source_format=ext,
        target_format=target,
        file_size=len(content),
        options=f"width={width},height={height},quality={quality}",
    )

    task_manager.submit_conversion(
        job_id=job_id,
        input_path=upload_path,
        target_format=target,
        source_format=ext,
        width=width,
        height=height,
        quality=quality,
    )

    return {"job_id": job_id, "status": "pending", "filename": filename, "target_format": target}


@app.get("/jobs", dependencies=[Depends(verify_api_key)])
@limiter.limit(RATE_LIMIT)
def list_jobs(
    request: Request,
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    status: str = Query(None, description="Filter by status"),
):
    if status and status not in ("pending", "processing", "completed", "failed"):
        raise HTTPException(status_code=400, detail="Invalid status filter")
    return db.list_jobs(limit=limit, offset=offset, status=status)


@app.get("/jobs/{job_id}", dependencies=[Depends(verify_api_key)])
@limiter.limit(RATE_LIMIT)
def get_job(request: Request, job_id: str):
    job = db.get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    result = dict(job)
    result.pop("output_path", None)
    return result


@app.get("/jobs/{job_id}/download", dependencies=[Depends(verify_api_key)])
def download_job(job_id: str):
    job = db.get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    if job["status"] != "completed":
        raise HTTPException(status_code=400, detail=f"Job status: {job['status']}")
    if not job["output_path"] or not storage.file_exists(job["output_path"]):
        raise HTTPException(status_code=404, detail="Output file not found")

    output_real = os.path.realpath(job["output_path"])
    output_dir_real = os.path.realpath(storage.output_dir)
    if not output_real.startswith(output_dir_real):
        raise HTTPException(status_code=403, detail="Access denied")

    out_filename = f"{os.path.splitext(job['filename'])[0]}.{job['target_format']}"
    return FileResponse(
        path=job["output_path"],
        filename=out_filename,
        media_type="application/octet-stream",
    )


@app.delete("/jobs/{job_id}", dependencies=[Depends(verify_api_key)])
def delete_job(job_id: str):
    job = db.get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    if job.get("output_path"):
        storage.delete_files(job["output_path"])
    db.delete_job(job_id)
    return {"detail": "Job deleted"}


@app.websocket("/ws/{job_id}")
async def websocket_job_status(websocket: WebSocket, job_id: str):
    await websocket.accept()

    job = db.get_job(job_id)
    if not job:
        await websocket.send_json({"error": "Job not found"})
        await websocket.close()
        return

    if job["status"] in ("completed", "failed"):
        await websocket.send_json({"job_id": job_id, "status": job["status"]})
        await websocket.close()
        return

    queue = asyncio.Queue()
    loop = asyncio.get_event_loop()

    def on_status_change(status):
        loop.call_soon_threadsafe(queue.put_nowait, status)

    task_manager.add_listener(job_id, on_status_change)

    try:
        await websocket.send_json({"job_id": job_id, "status": job["status"]})
        while True:
            status = await asyncio.wait_for(queue.get(), timeout=120)
            await websocket.send_json({"job_id": job_id, "status": status})
            if status in ("completed", "failed"):
                break
    except (WebSocketDisconnect, asyncio.TimeoutError):
        pass
    finally:
        task_manager.remove_listener(job_id, on_status_change)
        try:
            await websocket.close()
        except Exception:
            pass


if __name__ == "__main__":
    import uvicorn

    logger.info(f"Starting API at {API_HOST}:{API_PORT}")
    uvicorn.run(app, host=API_HOST, port=API_PORT)
