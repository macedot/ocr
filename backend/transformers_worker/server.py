"""CPU/Apple-Silicon OCR worker.

Loads baidu/Unlimited-OCR via HuggingFace transformers and exposes a small
HTTP surface compatible with what the FastAPI api service expects:

  GET  /v1/models          → reachability probe
  POST /infer (multipart)  → SSE stream of {type:chunk|text}…{type:done}

The transformers path doesn't natively stream tokens, so we run `model.infer`
in a thread and emit a single chunk event with the full Markdown when the
worker returns, followed by `done`. Keep-alive comments are sent during
inference so the browser's EventSource doesn't time out.
"""
from __future__ import annotations

import asyncio
import json
import os
import shutil
import tempfile
import threading
from contextlib import asynccontextmanager
from pathlib import Path
from typing import AsyncIterator

import torch
from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.responses import StreamingResponse
from transformers import AutoModel, AutoTokenizer

MODEL_NAME = os.environ.get("MODEL_NAME", "baidu/Unlimited-OCR")
DEVICE = os.environ.get("DEVICE", "auto")
TORCH_DTYPE = os.environ.get("TORCH_DTYPE", "auto")

PROMPT = os.environ.get("PROMPT", "<image>document parsing.")
BASE_SIZE = int(os.environ.get("BASE_SIZE", "1024"))
IMAGE_SIZE = int(os.environ.get("IMAGE_SIZE", "640"))
CROP_MODE = os.environ.get("CROP_MODE", "true").lower() == "true"
MAX_LENGTH = int(os.environ.get("MAX_LENGTH", "32768"))
NGRAM_SIZE = int(os.environ.get("NGRAM_SIZE", "35"))
NGRAM_WINDOW = int(os.environ.get("NGRAM_WINDOW", "128"))


def pick_device() -> str:
    if DEVICE != "auto":
        return DEVICE
    if torch.cuda.is_available():
        return "cuda"
    if hasattr(torch.backends, "mps") and torch.backends.mps.is_available():
        return "mps"
    return "cpu"


def pick_dtype(device: str, requested: str) -> torch.dtype:
    if requested == "float32":
        return torch.float32
    if requested == "float16":
        return torch.float16
    if requested in ("bfloat16", "bf16"):
        return torch.bfloat16
    # auto
    if device in ("cuda", "mps"):
        return torch.bfloat16
    return torch.float32  # CPU: float32 is the safe pick


@asynccontextmanager
async def lifespan(app: FastAPI):
    device = pick_device()
    dtype = pick_dtype(device, TORCH_DTYPE)
    print(f"[worker] loading {MODEL_NAME} on device={device} dtype={dtype}", flush=True)
    tokenizer = AutoTokenizer.from_pretrained(MODEL_NAME, trust_remote_code=True)
    model = AutoModel.from_pretrained(
        MODEL_NAME, trust_remote_code=True, use_safetensors=True, torch_dtype=dtype
    )
    model = model.eval().to(device)
    app.state.tokenizer = tokenizer
    app.state.model = model
    app.state.device = device
    print(f"[worker] model ready on {device}", flush=True)
    yield


app = FastAPI(title="Unlimited-OCR (transformers worker)", lifespan=lifespan)


@app.get("/v1/models")
async def models() -> dict:
    return {"data": [{"id": "Unlimited-OCR", "object": "model"}], "object": "list"}


def _run_infer(model, tokenizer, image_path: str, output_dir: str) -> str:
    """Calls model.infer() (blocking) and returns the resulting Markdown text."""
    result = model.infer(
        tokenizer,
        prompt=PROMPT,
        image_file=image_path,
        output_path=output_dir,
        base_size=BASE_SIZE,
        image_size=IMAGE_SIZE,
        crop_mode=CROP_MODE,
        max_length=MAX_LENGTH,
        no_repeat_ngram_size=NGRAM_SIZE,
        ngram_window=NGRAM_WINDOW,
        save_results=True,
    )
    if isinstance(result, str) and result.strip():
        return result
    # Some model.infer() impls only write to disk; read it back.
    md = Path(output_dir) / "result.md"
    if md.is_file():
        return md.read_text(encoding="utf-8")
    return ""


@app.post("/infer")
async def infer(file: UploadFile = File(...)) -> StreamingResponse:
    if not file.content_type or not file.content_type.startswith("image/"):
        raise HTTPException(status_code=415, detail=f"unsupported type: {file.content_type}")

    suffix = Path(file.filename or "").suffix or ".png"
    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
        shutil.copyfileobj(file.file, tmp)
        tmp_path = tmp.name
    await file.close()

    output_dir = tempfile.mkdtemp(prefix="ocr_worker_")
    model = app.state.model
    tokenizer = app.state.tokenizer

    async def gen() -> AsyncIterator[bytes]:
        loop = asyncio.get_running_loop()
        try:
            # Run the blocking infer in a worker thread; emit a keep-alive while
            # we wait so the browser's EventSource stays connected.
            infer_task = loop.run_in_executor(
                None, _run_infer, model, tokenizer, tmp_path, output_dir
            )
            while not infer_task.done():
                yield b": keep-alive\n\n"
                await asyncio.sleep(5)
            text = await infer_task

            if text:
                payload = json.dumps({"type": "chunk", "text": text})
                yield f"data: {payload}\n\n".encode("utf-8")
            yield b"data: {\"type\":\"done\"}\n\n"
        except Exception as exc:
            err = json.dumps({"type": "error", "message": f"worker error: {exc}"})
            yield f"data: {err}\n\n".encode("utf-8")
        finally:
            if os.path.exists(tmp_path):
                os.unlink(tmp_path)
            shutil.rmtree(output_dir, ignore_errors=True)

    return StreamingResponse(
        gen(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
