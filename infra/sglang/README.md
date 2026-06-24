# SGLang + Unlimited-OCR

Separate process that hosts the model. The FastAPI backend talks to it over HTTP
on `http://localhost:10000` using the OpenAI-compatible `/v1/chat/completions`
endpoint.

## One-time setup (per the upstream README)

```bash
uv venv --python 3.12
source .venv/bin/activate

# Use the wheel bundled in the Unlimited-OCR repo (path may differ per release)
uv pip install /path/to/Unlimited-OCR/wheel/sglang-*.whl
uv pip install kernels==0.11.7
uv pip install pymupdf==1.27.2.2
```

## Run

```bash
./start.sh                 # listens on 0.0.0.0:10000
# or override anything
GPU=1 PORT=10001 ./start.sh
```

`MODEL_DIR` accepts a Hugging Face model id (default `baidu/Unlimited-OCR`) or a
local path. Logs are written to `./log/sglang_server.log` by default.

## Health check

```bash
curl -s http://localhost:10000/v1/models | jq
```
