# OCR

**Web UI for [Baidu Unlimited-OCR](https://github.com/baidu/Unlimited-OCR) — runs on GPU, CPU, and Apple Silicon**

[![License](https://img.shields.io/github/license/macedot/ocr?color=blue)](https://github.com/macedot/ocr/blob/main/LICENSE) [![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)](https://www.python.org/) [![FastAPI](https://img.shields.io/badge/FastAPI-0.115-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/) [![Svelte](https://img.shields.io/badge/Svelte-5-FF3E00?logo=svelte&logoColor=white)](https://svelte.dev/) [![Docker](https://img.shields.io/badge/Docker_Compose-profiles-2496ED?logo=docker&logoColor=white)](https://docs.docker.com/compose/)

---

**OCR** wraps the [Baidu Unlimited-OCR](https://github.com/baidu/Unlimited-OCR) vision-language model behind a drag-and-drop web app: drop an image, get Markdown back in real time. A FastAPI service streams tokens from the model server to the browser over Server-Sent Events; a Vite + Svelte 5 SPA renders the result live. A single `docker compose` stack with **three profiles** — `gpu` (SGLang on NVIDIA), `cpu` (HuggingFace transformers), and `apple` (same, multi-arch) — covers every deployment target.

## Features

- **Drag-and-drop or paste** — drop a PNG/JPEG/WebP, paste from the clipboard, or click to choose a file
- **Live streaming** — Markdown renders token-by-token as the model decodes
- **Three backends, one UI** — SGLang (CUDA GPU), HuggingFace transformers (CPU), Apple Silicon (multi-arch transformers)
- **Auto-detected backend** — API container probes `SGLANG_URL` and `TRANSFORMERS_URL` at startup and routes automatically
- **Multi-arch images** — `linux/amd64` + `linux/arm64` for API and CPU worker; `linux/amd64` for the CUDA SGLang image
- **Dark mode** — respects `prefers-color-scheme` with a manual toggle and View Transitions
- **Copy & download** — extract the Markdown to clipboard or as `result.md`
- **Figure gallery** — extracted images surfaced alongside the text (SGLang path)
- **Health + readiness** — `/api/health` reports model reachability and active job count
- **Concurrency capped** — `asyncio.Semaphore` keeps the model server from being melted
- **No external CDN** — entire frontend is ~40 KB gzipped, no runtime dependencies

## Quick Start

```bash
# GPU box (NVIDIA + NVIDIA Container Toolkit)
docker compose --profile gpu up --build

# CPU only (any Linux server, or Apple Silicon via Docker Desktop)
docker compose --profile cpu up --build

# Apple Silicon (alias of cpu; documented separately because MPS is not
# exposed to Linux containers)
docker compose --profile apple up --build
```

Open [http://localhost:8000](http://localhost:8000).

### Pre-built images (from GitHub release)

```bash
GHCR_OWNER=macedot IMAGE_TAG=latest docker compose --profile gpu up
```

The `docker-compose.yml` resolves `ocr-webapp/api`, `ocr-webapp/sglang`, and `ocr-webapp/transformers` from GHCR when those images are present in your local registry.

## Configuration

### API

| Variable | Default | Description |
|---|---|---|
| `OCR_BACKEND` | `auto` | `auto` probes SGLANG_URL + TRANSFORMERS_URL; force `sglang` or `transformers` to skip |
| `SGLANG_URL` | `http://sglang:10000` | SGLang OpenAI-compatible endpoint |
| `TRANSFORMERS_URL` | `http://transformers:10001` | CPU worker `/infer` endpoint |
| `SGLANG_MODEL` | `Unlimited-OCR` | `--served-model-name` value expected on SGLang |
| `MAX_UPLOAD_MB` | `20` | Early reject threshold |
| `MAX_CONCURRENT_JOBS` | `4` | `asyncio.Semaphore` limit on in-flight OCRs |
| `IMAGE_MODE` | `gundam` | `gundam` (1024/640, crop) or `base` (1024/1024) |
| `NGRAM_WINDOW` | `128` | `128` for gundam, `1024` for base |
| `NGRAM_SIZE` | `35` | Anti-repetition n-gram size passed to the model |
| `ARTIFACTS_DIR` | `/artifacts` | Where Markdown + figure crops are persisted (named volume in compose) |
| `FRONTEND_DIST` | *(auto)* | Override the SPA bundle path (set by the api Dockerfile) |
| `API_HOST_PORT` | `8000` | Host port for the API + bundled UI |
| `API_PLATFORM` | `linux/amd64` | Set to `linux/arm64` on Apple Silicon |

### SGLang (profile: `gpu`)

| Variable | Default | Description |
|---|---|---|
| `UNLIMITED_OCR_REF` | `main` | baidu/Unlimited-OCR ref to clone. Pin a commit SHA in CI |
| `NVIDIA_VISIBLE_DEVICES` | `all` | Standard NVIDIA env |
| `GPU_COUNT` | `1` | GPUs reserved for the SGLang container |
| `SGLANG_HOST_PORT` | `10000` | Host port for the SGLang debug endpoint |
| `MEM_FRACTION` | `0.8` | `--mem-fraction-static` |
| `CONTEXT_LENGTH` | `32768` | `--context-length` |

### Transformers worker (profile: `cpu` / `apple`)

| Variable | Default | Description |
|---|---|---|
| `MODEL_NAME` | `baidu/Unlimited-OCR` | HF model id (or local path) |
| `DEVICE` | `auto` | `auto` picks `cuda` → `mps` → `cpu`; force one explicitly for tests |
| `TORCH_DTYPE` | `auto` | `auto`/`float32`/`float16`/`bfloat16` |
| `PROMPT` | `<image>document parsing.` | Prompt passed to `model.infer` |
| `BASE_SIZE` | `1024` | gundam/base tile size |
| `IMAGE_SIZE` | `640` | `640` for gundam, `1024` for base |
| `CROP_MODE` | `true` | gundam only |
| `MAX_LENGTH` | `32768` | Decoder max length |
| `NGRAM_SIZE` / `NGRAM_WINDOW` | `35` / `128` | Anti-repetition knobs |
| `TRANSFORMERS_HOST_PORT` | `10001` | Host port for the worker debug endpoint |
| `TRANSFORMERS_PLATFORM` | `linux/amd64` | Set to `linux/arm64` on Apple Silicon |

### Docker Compose

| Variable | Default | Description |
|---|---|---|
| `GHCR_OWNER` | `macedot` | GHCR image namespace |
| `IMAGE_TAG` | `latest` | Image tag for all three services |

## API

### `GET /api/health`

Returns reachability for the model server plus the active job count.

**Response (200):**

```json
{
  "status": "ok",
  "sglang_reachable": true,
  "active_jobs": 0,
  "max_concurrent_jobs": 4
}
```

`status` is `"ok"` when the chosen backend is reachable, `"degraded"` otherwise.

### `POST /api/ocr`

Accepts a single image, streams back the parsed Markdown as Server-Sent Events.

**Request:** `multipart/form-data` with a single `file` field (PNG, JPEG, or WebP, ≤ `MAX_UPLOAD_MB`).

**Response:** `text/event-stream` with one or more frames per line:

```
data: {"type":"chunk","text":"# Title\n\n…"}

data: {"type":"image","url":"/assets/<job_id>/<file>","name":"<file>"}

data: {"type":"done","job_id":"<id>","markdown_path":"/artifacts/<id>/result.md"}
```

Errors are emitted as:

```
data: {"type":"error","message":"…"}
```

The `X-Job-Id` response header carries the same id as the final `done` event.

### `GET /assets/{job_id}/{name}`

Serves an extracted figure crop written to `ARTIFACTS_DIR`. The API persists figures only on the SGLang path; the transformers path returns text only.

## Architecture

```
┌──────────────────────────────────────────────────────────────────────────┐
│ Browser (Vite/Svelte 5 SPA, ~40 KB gzip)                                │
│   drop / paste → fetch + EventSource                                      │
└──────────────────────────────────┬───────────────────────────────────────┘
                                   │ HTTP + SSE
                                   ▼
┌──────────────────────────────────────────────────────────────────────────┐
│ FastAPI (api container, multi-arch)                                      │
│  ┌────────────────────────────────────────────────────────────────────┐  │
│  │  /api/health   ──▶  active jobs, backend reachability              │  │
│  │  /api/ocr      ──▶  validate → probe → semaphore → stream          │  │
│  │  /assets/…     ──▶  FileResponse from /artifacts volume            │  │
│  └────────────────────────────────────────────────────────────────────┘  │
│  probe.py: at startup, GET /v1/models on SGLANG_URL and                 │
│            TRANSFORMERS_URL; pick the first that answers, log            │
│            "[probe] OCR_BACKEND=…" and exec uvicorn.                     │
│  ocr_client.py: one async generator per backend, identical              │
│                {type:chunk|done|error} event shape.                      │
└────────────────────┬────────────────────────┬───────────────────────────┘
                     │ HTTP                   │ HTTP (multipart)
                     ▼                        ▼
       ┌────────────────────────┐  ┌──────────────────────────────────┐
       │  sglang  (profile:gpu) │  │  transformers  (profile:cpu/apple)│
       │  --model …Unlimited-OCR│  │  AutoTokenizer + AutoModel       │
       │  /v1/chat/completions  │  │  device: cuda → mps → cpu        │
       │  Deepseek-OCR no-      │  │  model.infer() in a thread        │
       │  repeat n-gram logit   │  │  + keep-alive SSE comments       │
       │  processor             │  │                                   │
       └────────────────────────┘  └──────────────────────────────────┘
                │                                 │
                └──────────────┬──────────────────┘
                               ▼
                  ┌────────────────────────────┐
                  │  artifacts  (named volume) │
                  │  /<job_id>/result.md + figs│
                  └────────────────────────────┘
```

**How it works:**

1. **Upload** — the browser POSTs a single `file` to `/api/ocr`
2. **Validation** — MIME (`image/png|jpeg|webp`) and size checks reject bad input before any model work
3. **Probe** — at API startup, both backend URLs are probed; the first reachable one wins, with `OCR_BACKEND` overriding for debugging
4. **Concurrency** — `asyncio.Semaphore(MAX_CONCURRENT_JOBS)` caps in-flight requests; over-limit requests wait, not fail
5. **SGLang path** — the API sends a base64-encoded image to `/v1/chat/completions` with the `DeepseekOCRNoRepeatNGramLogitProcessor`; tokens are streamed back as `data: {"type":"chunk",…}` frames
6. **Transformers path** — the API uploads the image to `/infer`; the worker runs `model.infer()` in a thread pool and emits keep-alive SSE comments every 5 s, then a single `chunk` with the full result, then `done`
7. **Persistence** — accumulated text is written to `ARTIFACTS_DIR/<job_id>/result.md`; figure files written by SGLang are listed and surfaced as `image` events
8. **Render** — the browser concatenates `chunk.text` into a Svelte 5 `$state` and re-renders via `marked` + `DOMPurify`; `image` events populate a thumbnail gallery

## Deployment

The project ships as a multi-service Docker stack. Each service is built from a dedicated `Dockerfile`.

| Service | Base | Platforms | Notes |
|---|---|---|---|
| `api` | `python:3.12-slim` | `linux/amd64`, `linux/arm64` | Multi-stage: builds the Vite/Svelte SPA and bundles the `dist/` into the same image so `http://<host>:8000` serves both UI and API. Non-root, read-only rootfs, single uvicorn worker. |
| `sglang` | `nvidia/cuda:12.4.1-cudnn-devel-ubuntu22.04` | `linux/amd64` | Clones the upstream `baidu/Unlimited-OCR` repo, installs the bundled `sglang-*.whl` + `kernels==0.11.7` + `pymupdf`. Launches `sglang.launch_server` with the same flags as the upstream `start.sh`. Reserved via `deploy.resources.reservations.devices`. |
| `transformers` | `python:3.12-slim` | `linux/amd64`, `linux/arm64` | CPU-only torch wheels (saves ~2 GB on amd64) so the same image runs on Intel/AMD servers and Apple Silicon. Model loaded once at startup; `model.infer()` runs in a worker thread. |

### Security

- **Backend isolation** — the model server runs in its own container with no ingress from the host other than the API. SGLang additionally requires `--disable-overlap-schedule` and `--skip-server-warmup` to keep the custom logit processor predictable.
- **Upload validation** — MIME + size enforced in the API; oversized or wrong-typed files are rejected with 413/415 before any model work.
- **No auth by default** — bound to `127.0.0.1` in dev. For public exposure, put a TLS-terminating reverse proxy (Caddy, Traefik, nginx) in front and add `ADMIN_TOKEN`-style auth in the API.
- **Resource caps** — `MAX_CONCURRENT_JOBS` keeps the model server from being melted; the `transformers` worker is CPU-bound and benefits from `deploy.resources.limits.memory` (left commented so the compose works on small boxes).
- **Hardened paths** — the API image uses `--workers 1` (avoids the lifespan model state being forked), `pydantic-settings` for env validation, and a `Path.is_file()` check before serving `/assets/`.

### A note on Apple Silicon + MPS

The `transformers` worker is multi-arch (`linux/amd64` + `linux/arm64`), so it runs natively on Apple Silicon via Docker Desktop. **MPS is not exposed to Linux containers** even on Mac hardware, so the worker runs on CPU inside the container. For real MPS acceleration, run the worker natively on the host:

```bash
cd backend
uv venv .venv && source .venv/bin/activate
uv pip install -r transformers_worker/requirements.txt
uvicorn transformers_worker.server:app --host 127.0.0.1 --port 10001

# then point the api at it (in another terminal, from the repo root)
TRANSFORMERS_URL=http://host.docker.internal:10001 \
  uvicorn app.main:app --host 0.0.0.0 --port 8000
```

The CPU path is functionally complete; expect tens of seconds per image instead of the GPU's seconds.

## Development

### Prerequisites

- Python 3.12
- Node.js 22+
- `uv` recommended (or `pip`)
- Docker + NVIDIA Container Toolkit for the compose path

### Local development

```bash
# Terminal 1 — API (the probe picks whichever backend is up)
cd backend
uv venv .venv && source .venv/bin/activate
uv pip install -r requirements.txt
python -m app.probe                                   # → :8000

# Terminal 2 — CPU model server (skip on a GPU box; SGLang takes its place)
cd backend && source .venv/bin/activate
uv pip install -r transformers_worker/requirements.txt
uvicorn transformers_worker.server:app --port 10001   # → :10001

# Terminal 2 (alt) — GPU model server
./infra/sglang/start.sh                               # → :10000

# Terminal 3 — Frontend (Vite dev server with HMR, proxies /api → :8000)
cd frontend
npm install
npm run dev                                           # → :5173
```

### Testing

```bash
# Backend
cd backend && source .venv/bin/activate && python -m pytest

# Frontend
cd frontend && npm test

# End-to-end (requires a running stack)
./scripts/smoke.sh /path/to/sample.png
```

## CI/CD

GitHub Actions builds and pushes Docker images to GHCR on every published release (prereleases excluded). Images are tagged with both the release version and `latest`.

## License

This project is licensed under the [GNU Affero General Public License v3.0](https://github.com/macedot/ocr/blob/main/LICENSE).
