# Backend (FastAPI)

Thin proxy that streams images to the SGLang server and pipes Markdown back to
the browser over Server-Sent Events.

## Setup

```bash
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
```

## Run

```bash
uvicorn app.main:app --reload --port 8000
```

Make sure the SGLang server from `../infra/sglang` is running first.

### Environment

| Var | Default | Notes |
|---|---|---|
| `SGLANG_URL` | `http://127.0.0.1:10000` | Where SGLang listens |
| `SGLANG_MODEL` | `Unlimited-OCR` | Served model name on SGLang |
| `MAX_UPLOAD_MB` | `20` | Reject larger files early |
| `MAX_CONCURRENT_JOBS` | `4` | asyncio.Semaphore limit |
| `IMAGE_MODE` | `gundam` | `gundam` (1024/640, crop) or `base` (1024/1024) |
| `NGRAM_WINDOW` | `128` | `128` for gundam, `1024` for base |
| `ARTIFACTS_DIR` | `./artifacts` | Where Markdown + figures are persisted |

## Endpoints

- `POST /api/ocr` — multipart `file=…`, returns SSE stream:
  - `{"type":"chunk","text":"…"}` repeated
  - `{"type":"image","url":"/assets/<job_id>/<file>","name":"…"}` per extracted figure
  - `{"type":"done","job_id":"…","markdown_path":"…"}` final
  - `{"type":"error","message":"…"}` on failure
- `GET /api/health` — `{status, sglang_reachable, active_jobs, max_concurrent_jobs}`
- `GET /assets/{job_id}/{name}` — extracted figure crop
