from __future__ import annotations

import asyncio
import json
import os
import shutil
import tempfile
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

import httpx
from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles

from .jobs import JobRegistry
from .ocr_client import ensure_clean_job_dir, stream_ocr
from .schemas import HealthResponse
from .settings import settings


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    Path(settings.artifacts_dir).mkdir(parents=True, exist_ok=True)
    app.state.http = httpx.AsyncClient()
    app.state.jobs = JobRegistry(max_concurrent=settings.max_concurrent_jobs)
    try:
        yield
    finally:
        await app.state.http.aclose()


app = FastAPI(title="Unlimited-OCR Web", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health", response_model=HealthResponse)
async def health() -> HealthResponse:
    jobs: JobRegistry = app.state.jobs
    try:
        r = await app.state.http.get(f"{settings.sglang_url}/v1/models", timeout=3.0)
        reachable = r.status_code == 200
    except httpx.HTTPError:
        reachable = False
    return HealthResponse(
        status="ok" if reachable else "degraded",
        sglang_reachable=reachable,
        active_jobs=jobs.active_count(),
        max_concurrent_jobs=settings.max_concurrent_jobs,
    )


@app.post("/api/ocr")
async def ocr(file: UploadFile = File(...)) -> StreamingResponse:
    if file.content_type not in settings.allowed_mime:
        raise HTTPException(
            status_code=415,
            detail=f"Unsupported MIME type: {file.content_type}. "
            f"Allowed: {settings.allowed_mime}",
        )

    jobs: JobRegistry = app.state.jobs
    job = jobs.register()
    job_dir = ensure_clean_job_dir(settings.artifacts_dir, job.job_id)

    tmp_path: str | None = None
    try:
        with tempfile.NamedTemporaryFile(
            delete=False, suffix=Path(file.filename or "").suffix
        ) as tmp:
            shutil.copyfileobj(file.file, tmp)
            tmp_path = tmp.name
    finally:
        await file.close()

    async def event_source() -> AsyncIterator[bytes]:
        try:
            async with jobs.semaphore:
                async for event in stream_ocr(
                    image_path=tmp_path or "",
                    job_id=job.job_id,
                    output_dir=settings.artifacts_dir,
                    client=app.state.http,
                ):
                    yield f"data: {json.dumps(event)}\n\n".encode("utf-8")
        finally:
            jobs.finish(job.job_id)
            if tmp_path and os.path.exists(tmp_path):
                os.unlink(tmp_path)

    return StreamingResponse(
        event_source(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
            "X-Job-Id": job.job_id,
        },
    )


@app.get("/assets/{job_id}/{name}")
async def asset(job_id: str, name: str) -> FileResponse:
    if "/" in job_id or "/" in name or ".." in (job_id + name):
        raise HTTPException(status_code=400, detail="invalid path")
    path = Path(settings.artifacts_dir) / job_id / name
    if not path.is_file():
        raise HTTPException(status_code=404, detail="not found")
    return FileResponse(path)


# Frontend static files (Vite build output)
def _resolve_frontend_dist() -> Path | None:
    if settings.frontend_dist:
        p = Path(settings.frontend_dist)
        return p if p.exists() else None
    candidate = Path(__file__).resolve().parent.parent.parent / "frontend" / "dist"
    return candidate if candidate.exists() else None


if (frontend_dist := _resolve_frontend_dist()) is not None:
    app.mount("/", StaticFiles(directory=str(frontend_dist), html=True), name="frontend")
else:
    @app.get("/")
    async def root() -> dict:
        return {
            "message": "Frontend not built. Run `npm run build` in /frontend, "
            "or use Vite dev server (proxies /api → :8000).",
        }
