#!/usr/bin/env bash
# Launch the SGLang server hosting baidu/Unlimited-OCR.
# Follow the env setup in the upstream README (uv-managed venv + local wheel).
set -euo pipefail

MODEL_DIR="${MODEL_DIR:-baidu/Unlimited-OCR}"
HOST="${HOST:-0.0.0.0}"
PORT="${PORT:-10000}"
GPU="${GPU:-0}"
MEM_FRACTION="${MEM_FRACTION:-0.8}"
CONTEXT_LENGTH="${CONTEXT_LENGTH:-32768}"
SERVER_LOG="${SERVER_LOG:-./log/sglang_server.log}"

mkdir -p "$(dirname "$SERVER_LOG")"

if [[ -n "${VIRTUAL_ENV:-}" ]]; then
  PY="$VIRTUAL_ENV/bin/python"
else
  PY="$(command -v python3)"
fi

CUDA_VISIBLE_DEVICES="$GPU" "$PY" -m sglang.launch_server \
  --model "$MODEL_DIR" \
  --served-model-name Unlimited-OCR \
  --attention-backend fa3 \
  --page-size 1 \
  --mem-fraction-static "$MEM_FRACTION" \
  --context-length "$CONTEXT_LENGTH" \
  --enable-custom-logit-processor \
  --disable-overlap-schedule \
  --skip-server-warmup \
  --host "$HOST" \
  --port "$PORT" \
  2>&1 | tee -a "$SERVER_LOG"
