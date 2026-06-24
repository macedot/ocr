"""API entrypoint: detect which OCR backend is reachable, then run uvicorn.

Probing SGLANG_URL and TRANSFORMERS_URL keeps the compose UX trivial — flip
profiles on/off and the API auto-routes. `OCR_BACKEND=auto` (default) probes;
set it explicitly to `sglang` or `transformers` to skip the probe and force
a specific backend (useful when one is intentionally down for debugging).
"""
from __future__ import annotations

import os
import sys

import httpx
import uvicorn


def probe() -> str:
    sglang_url = os.environ.get("SGLANG_URL", "").rstrip("/")
    transformers_url = os.environ.get("TRANSFORMERS_URL", "").rstrip("/")

    reachable: list[str] = []
    for name, url in (("sglang", sglang_url), ("transformers", transformers_url)):
        if not url:
            continue
        try:
            r = httpx.get(f"{url}/v1/models", timeout=3.0)
            if r.status_code == 200:
                reachable.append(name)
        except httpx.HTTPError:
            pass

    if "sglang" in reachable:
        return "sglang"
    if "transformers" in reachable:
        return "transformers"

    # Nothing reachable — fall back to the explicitly requested one, or sglang.
    forced = os.environ.get("OCR_BACKEND", "").strip().lower()
    if forced in ("sglang", "transformers"):
        return forced
    return "sglang"


def main() -> None:
    requested = os.environ.get("OCR_BACKEND", "auto").strip().lower()
    if requested == "auto":
        chosen = probe()
    elif requested in ("sglang", "transformers"):
        chosen = requested
    else:
        print(f"[probe] unknown OCR_BACKEND={requested!r}, defaulting to sglang", file=sys.stderr)
        chosen = "sglang"

    os.environ["OCR_BACKEND"] = chosen
    print(f"[probe] OCR_BACKEND={chosen}", flush=True)

    host = os.environ.get("API_HOST", "0.0.0.0")
    port = int(os.environ.get("API_PORT", "8000"))
    uvicorn.run("app.main:app", host=host, port=port, workers=1)


if __name__ == "__main__":
    main()
