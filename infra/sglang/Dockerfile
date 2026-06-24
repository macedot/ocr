# SGLang server hosting baidu/Unlimited-OCR.
#
# Strategy: clone the upstream repo at a pinned ref so we can pip install the
# custom sglang wheel that ships in `wheel/`. The wheel is dev-built and is
# not on PyPI, so this is the most reproducible way to provision the model
# server in a container.
#
# Override the ref with --build-arg UNLIMITED_OCR_REF=<sha-or-tag>.
ARG UNLIMITED_OCR_REF=main
ARG CUDA_IMAGE=nvidia/cuda:12.4.1-cudnn-devel-ubuntu22.04

FROM ${CUDA_IMAGE} AS base

ENV DEBIAN_FRONTEND=noninteractive \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

RUN apt-get update \
 && apt-get install -y --no-install-recommends \
        python3.12 python3.12-venv python3.12-dev python3-pip \
        git curl ca-certificates \
 && rm -rf /var/lib/apt/lists/* \
 && update-alternatives --install /usr/bin/python python /usr/bin/python3.12 1 \
 && update-alternatives --install /usr/bin/python3 python3 /usr/bin/python3.12 1

RUN python -m pip install --upgrade pip uv

ARG UNLIMITED_OCR_REF
RUN git clone --depth 1 --branch "${UNLIMITED_OCR_REF}" \
        https://github.com/baidu/Unlimited-OCR.git /opt/unlimited-ocr

RUN uv venv /opt/venv
ENV PATH="/opt/venv/bin:${PATH}" \
    VIRTUAL_ENV=/opt/venv

# Install the bundled sglang wheel plus its known-good pin set.
RUN uv pip install /opt/unlimited-ocr/wheel/sglang-*.whl \
                    kernels==0.11.7 \
                    pymupdf==1.27.2.2

# Pre-warm torch CUDA init by importing; surfaces missing libs at build time.
RUN python -c "import torch; print('torch', torch.__version__, 'cuda', torch.cuda.is_available())" || true

WORKDIR /opt/unlimited-ocr

EXPOSE 10000

# Healthcheck hits the OpenAI-compatible models endpoint that SGLang exposes
# once the model is loaded.
HEALTHCHECK --interval=30s --timeout=10s --start-period=10m --retries=20 \
    CMD curl -fsS http://127.0.0.1:10000/v1/models || exit 1

ENV SGLANG_MODEL=baidu/Unlimited-OCR \
    SERVED_MODEL_NAME=Unlimited-OCR \
    HOST=0.0.0.0 \
    PORT=10000 \
    MEM_FRACTION=0.8 \
    CONTEXT_LENGTH=32768

CMD ["sh", "-c", "exec python -m sglang.launch_server \
    --model \"$SGLANG_MODEL\" \
    --served-model-name \"$SERVED_MODEL_NAME\" \
    --attention-backend fa3 \
    --page-size 1 \
    --mem-fraction-static \"$MEM_FRACTION\" \
    --context-length \"$CONTEXT_LENGTH\" \
    --enable-custom-logit-processor \
    --disable-overlap-schedule \
    --skip-server-warmup \
    --host \"$HOST\" \
    --port \"$PORT\""]
