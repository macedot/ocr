# FastAPI backend with the Vite/Svelte SPA pre-built and served from /.
#
# Stage 1: build the frontend (node + npm ci + vite build).
# Stage 2: slim Python runtime with the api + the built dist/.

ARG PYTHON_IMAGE=python:3.12-slim
ARG NODE_IMAGE=node:22-alpine

FROM ${NODE_IMAGE} AS web-build
WORKDIR /web

COPY frontend/package.json frontend/package-lock.json* ./
RUN npm ci || npm install

COPY frontend/ ./
RUN npm run build

# ---

FROM ${PYTHON_IMAGE} AS api

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

COPY backend/requirements.txt ./requirements.txt
RUN pip install --upgrade pip \
 && pip install -r requirements.txt

COPY backend/app ./app

# Bundle the built SPA. The api process reads FRONTEND_DIST to know where to
# mount it as static files.
COPY --from=web-build /web/dist /app/frontend-dist
ENV FRONTEND_DIST=/app/frontend-dist

# Persist extracted Markdown + figure crops across restarts.
RUN mkdir -p /artifacts
ENV ARTIFACTS_DIR=/artifacts
VOLUME ["/artifacts"]

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=5 \
    CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/api/health',timeout=3).status==200 else 1)"

# `probe` detects which backend is up (sglang vs transformers) and runs uvicorn.
CMD ["python", "-m", "app.probe"]
