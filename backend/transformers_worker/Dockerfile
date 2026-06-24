# CPU/Apple-Silicon worker for baidu/Unlimited-OCR.
#
# Multi-arch (linux/amd64 + linux/arm64) so the same image runs on Intel/AMD
# servers and Apple Silicon (Docker Desktop). MPS is NOT available inside a
# Linux container even on Mac hardware — see README for the native-MPS path.

ARG PYTHON_IMAGE=python:3.12-slim

FROM ${PYTHON_IMAGE}

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    HF_HOME=/cache/huggingface \
    TRANSFORMERS_CACHE=/cache/huggingface \
    # CPU-friendly defaults; override in compose.
    DEVICE=auto \
    TORCH_DTYPE=auto \
    MODEL_NAME=baidu/Unlimited-OCR \
    PROMPT="<image>document parsing." \
    IMAGE_SIZE=640 \
    BASE_SIZE=1024 \
    CROP_MODE=true \
    MAX_LENGTH=32768 \
    NGRAM_SIZE=35 \
    NGRAM_WINDOW=128

WORKDIR /app

# Install CPU-only torch first to avoid pulling CUDA wheels (saves ~2GB on amd64).
# On arm64 this resolves to the arm64 CPU build; MPS is not available in Linux.
RUN pip install --upgrade pip \
 && pip install --extra-index-url https://download.pytorch.org/whl/cpu \
        torch torchvision

COPY transformers_worker/requirements.txt ./worker-requirements.txt
RUN pip install -r worker-requirements.txt

COPY transformers_worker/server.py ./server.py

RUN mkdir -p /cache/huggingface
VOLUME ["/cache/huggingface"]

EXPOSE 10001

HEALTHCHECK --interval=30s --timeout=5s --start-period=15m --retries=20 \
    CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:10001/v1/models',timeout=3).status==200 else 1)"

CMD ["uvicorn", "server:app", "--host", "0.0.0.0", "--port", "10001", "--workers", "1"]
