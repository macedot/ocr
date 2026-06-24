from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class HealthResponse(BaseModel):
    status: Literal["ok", "degraded"]
    sglang_reachable: bool
    active_jobs: int
    max_concurrent_jobs: int


class ChunkEvent(BaseModel):
    type: Literal["chunk"] = "chunk"
    text: str


class ImageEvent(BaseModel):
    type: Literal["image"] = "image"
    url: str
    name: str


class DoneEvent(BaseModel):
    type: Literal["done"] = "done"
    job_id: str
    markdown_path: str | None = None


class ErrorEvent(BaseModel):
    type: Literal["error"] = "error"
    message: str = Field(..., max_length=2000)
