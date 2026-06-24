from __future__ import annotations

import base64
import json
import mimetypes
import os
from collections.abc import AsyncIterator
from pathlib import Path

import httpx

from .schemas import ChunkEvent, DoneEvent, ErrorEvent, ImageEvent
from .settings import settings


def _mime_for(path: str) -> str:
    mime, _ = mimetypes.guess_type(path)
    if mime is None:
        ext = Path(path).suffix.lower().lstrip(".")
        mime = "image/jpeg" if ext in {"jpg", "jpeg"} else f"image/{ext or 'png'}"
    return mime


def _encode_data_url(image_path: str) -> str:
    with open(image_path, "rb") as f:
        b64 = base64.b64encode(f.read()).decode("utf-8")
    return f"data:{_mime_for(image_path)};base64,{b64}"


def _custom_logit_processor() -> str:
    # Mirrors the upstream README. The processor must be importable inside SGLang;
    # we just transmit the string and let the server reconstruct it.
    return (
        "sglang.srt.sampling.custom_logit_processor."
        "DeepseekOCRNoRepeatNGramLogitProcessor"
    )


def _build_payload(image_path: str) -> dict:
    return {
        "model": settings.sglang_model,
        "messages": [
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": settings.prompt},
                    {
                        "type": "image_url",
                        "image_url": {"url": _encode_data_url(image_path)},
                    },
                ],
            }
        ],
        "temperature": 0,
        "skip_special_tokens": False,
        "images_config": {"image_mode": settings.image_mode},
        "custom_logit_processor": _custom_logit_processor(),
        "custom_params": {
            "ngram_size": settings.ngram_size,
            "window_size": settings.ngram_window,
        },
        "stream": True,
    }


async def stream_ocr(
    image_path: str,
    job_id: str,
    output_dir: str,
    client: httpx.AsyncClient,
) -> AsyncIterator[dict]:
    """Stream OCR tokens back as schema-shaped events.

    Dispatches to SGLang (GPU) or the transformers worker (CPU / Apple
    Silicon). Both backends emit the same event shapes, so the browser-side
    code doesn't need to know which is in use.
    """
    if settings.ocr_backend == "transformers":
        async for evt in _stream_transformers(image_path, job_id, client):
            yield evt
        return

    async for evt in _stream_sglang(image_path, job_id, output_dir, client):
        yield evt


async def _stream_sglang(
    image_path: str,
    job_id: str,
    output_dir: str,
    client: httpx.AsyncClient,
) -> AsyncIterator[dict]:
    """Stream SGLang tokens back as schema-shaped events."""
    payload = _build_payload(image_path)
    accumulated: list[str] = []

    try:
        async with client.stream(
            "POST",
            f"{settings.sglang_url}/v1/chat/completions",
            json=payload,
            timeout=settings.sglang_timeout,
        ) as resp:
            if resp.status_code != 200:
                body = await resp.aread()
                yield ErrorEvent(
                    message=f"SGLang {resp.status_code}: {body.decode('utf-8', 'replace')[:500]}"
                ).model_dump()
                return
            async for line in resp.aiter_lines():
                if not line or not line.startswith("data: "):
                    continue
                data = line[len("data: "):]
                if data == "[DONE]":
                    break
                try:
                    event = json.loads(data)
                except json.JSONDecodeError:
                    continue
                delta = (event.get("choices") or [{}])[0].get("delta", {}).get("content")
                if not delta:
                    continue
                accumulated.append(delta)
                yield ChunkEvent(text=delta).model_dump()
    except httpx.HTTPError as exc:
        yield ErrorEvent(message=f"Upstream error: {exc}").model_dump()
        return

    full_text = "".join(accumulated)
    markdown_path = _persist_output(output_dir, job_id, full_text)

    for name, url in _list_figure_urls(job_id, output_dir):
        yield ImageEvent(name=name, url=url).model_dump()

    yield DoneEvent(
        job_id=job_id,
        markdown_path=markdown_path,
    ).model_dump()


async def _stream_transformers(
    image_path: str,
    job_id: str,
    client: httpx.AsyncClient,
) -> AsyncIterator[dict]:
    """Stream the transformers worker's SSE response back unchanged.

    The worker (backend/transformers_worker/server.py) speaks the same
    {type:chunk|done|error} event shape we emit to the browser, so we just
    proxy events as-is and persist the final markdown for /assets.
    """
    try:
        with open(image_path, "rb") as f:
            files = {"file": (Path(image_path).name, f, _mime_for(image_path))}
            async with client.stream(
                "POST",
                f"{settings.transformers_url}/infer",
                files=files,
                timeout=settings.transformers_timeout,
            ) as resp:
                if resp.status_code != 200:
                    body = await resp.aread()
                    yield ErrorEvent(
                        message=f"worker {resp.status_code}: {body.decode('utf-8', 'replace')[:500]}"
                    ).model_dump()
                    return
                accumulated: list[str] = []
                async for line in resp.aiter_lines():
                    if not line or not line.startswith("data: "):
                        continue
                    raw = line[len("data: "):].strip()
                    if not raw:
                        continue
                    try:
                        evt = json.loads(raw)
                    except json.JSONDecodeError:
                        continue
                    t = evt.get("type")
                    if t == "chunk":
                        accumulated.append(evt.get("text", ""))
                        yield ChunkEvent(text=evt.get("text", "")).model_dump()
                    elif t == "error":
                        yield ErrorEvent(message=evt.get("message", "worker error")).model_dump()
                        return
                    # Note: we don't re-emit the worker's `done` — the api
                    # emits its own below, after persisting the artifact.
    except httpx.HTTPError as exc:
        yield ErrorEvent(message=f"worker upstream error: {exc}").model_dump()
        return

    # Persist the accumulated markdown so /assets/<job_id>/result.md works.
    # (The transformers path doesn't currently extract figures, but the file
    # is still useful for download/copy.)
    full_text = "".join(accumulated)
    output_dir = settings.artifacts_dir
    markdown_path = _persist_output(output_dir, job_id, full_text)
    yield DoneEvent(job_id=job_id, markdown_path=markdown_path).model_dump()


def _persist_output(output_dir: str, job_id: str, text: str) -> str:
    job_dir = Path(output_dir) / job_id
    job_dir.mkdir(parents=True, exist_ok=True)
    out = job_dir / "result.md"
    out.write_text(text, encoding="utf-8")
    return str(out)


def _list_figure_urls(job_id: str, output_dir: str) -> list[tuple[str, str]]:
    job_dir = Path(output_dir) / job_id
    if not job_dir.exists():
        return []
    results: list[tuple[str, str]] = []
    for path in sorted(job_dir.iterdir()):
        if path.suffix.lower() in {".png", ".jpg", ".jpeg", ".webp", ".gif"}:
            rel = f"/assets/{job_id}/{path.name}"
            results.append((path.name, rel))
    return results


def ensure_clean_job_dir(output_dir: str, job_id: str) -> str:
    job_dir = Path(output_dir) / job_id
    if job_dir.exists():
        for entry in job_dir.iterdir():
            if entry.is_file():
                entry.unlink()
            elif entry.is_dir():
                import shutil

                shutil.rmtree(entry)
    job_dir.mkdir(parents=True, exist_ok=True)
    return str(job_dir)
