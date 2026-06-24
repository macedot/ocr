from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    sglang_url: str = "http://127.0.0.1:10000"
    sglang_model: str = "Unlimited-OCR"
    sglang_timeout: float = 1200.0

    transformers_url: str = "http://127.0.0.1:10001"
    transformers_timeout: float = 1200.0

    # auto | sglang | transformers — set by backend/app/probe.py at startup.
    ocr_backend: str = "auto"

    max_upload_mb: int = 20
    allowed_mime: tuple[str, ...] = ("image/png", "image/jpeg", "image/webp")
    max_concurrent_jobs: int = 4

    image_mode: str = "gundam"  # "gundam" or "base"
    ngram_window: int = 128     # 128 for gundam, 1024 for base
    prompt: str = "document parsing."
    max_length: int = 32768
    ngram_size: int = 35

    artifacts_dir: str = "./artifacts"
    public_base_url: str = "http://localhost:8000"

    # Override only for containerized deployments; empty means auto-detect.
    frontend_dist: str = ""


settings = Settings()
