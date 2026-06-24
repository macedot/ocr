#!/usr/bin/env bash
# Smoke test the full stack (SGLang + API). Exits non-zero on any failure.
set -euo pipefail

API="${API:-http://127.0.0.1:8000}"
IMG="${1:?usage: $0 <image-file>}"

echo "→ /api/health"
curl -fsS "$API/api/health" | python3 -m json.tool

echo "→ /api/ocr round trip"
curl -fsS -N -X POST "$API/api/ocr" \
  -F "file=@${IMG};type=image/png" \
  | python3 -c '
import json, sys
chunks, images, done, errors = 0, 0, 0, 0
buf = ""
for line in sys.stdin:
    if not line.startswith("data: "): continue
    e = json.loads(line[6:])
    if e["type"] == "chunk":
        buf += e["text"]; chunks += 1
    elif e["type"] == "image":
        images += 1
    elif e["type"] == "done":
        done = 1
    elif e["type"] == "error":
        errors += 1; print("ERROR:", e["message"])
assert errors == 0, "stream contained errors"
assert done, "no done event"
print(f"ok · chunks={chunks} images={images} chars={len(buf)}")
print("---")
print(buf[:500] + ("..." if len(buf) > 500 else ""))
'
