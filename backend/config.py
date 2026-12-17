"""Application configuration loaded from environment variables."""

import os
from dataclasses import dataclass
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")


@dataclass(frozen=True)
class Settings:
    llm_api_key: str
    llm_base_url: str
    llm_model: str
    stt_api_key: str
    stt_base_url: str
    stt_model: str
    database_path: str
    checkpoint_path: str
    auth_secret: str
    google_client_id: str
    google_client_secret: str
    github_client_id: str
    github_client_secret: str
    oauth_redirect_base: str
    frontend_url: str
    max_upload_bytes: int = 10 * 1024 * 1024


def get_settings() -> Settings:
    """Read current settings from environment variables."""
    llm_key = os.getenv("GROQ_API_KEY") or os.getenv("LLM_API_KEY") or os.getenv("OPENAI_API_KEY") or ""
    stt_key = os.getenv("STT_API_KEY") or llm_key
    data_dir = BASE_DIR.parent / "data"

    return Settings(
        llm_api_key=llm_key,
        llm_base_url=os.getenv("LLM_BASE_URL", "https://api.groq.com/openai/v1"),
        llm_model=os.getenv("LLM_MODEL", "openai/gpt-oss-120b"),
        stt_api_key=stt_key,
        stt_base_url=os.getenv("STT_BASE_URL", "https://api.groq.com/openai/v1"),
        stt_model=os.getenv("STT_MODEL", "whisper-large-v3-turbo"),
        database_path=os.getenv("DATABASE_PATH", str((data_dir / "app.db").resolve())),
        checkpoint_path=os.getenv("CHECKPOINT_PATH", str((data_dir / "checkpoints.db").resolve())),
        auth_secret=os.getenv("AUTH_SECRET", "dev-only-secret-change-me"),
        google_client_id=os.getenv("GOOGLE_CLIENT_ID", ""),
        google_client_secret=os.getenv("GOOGLE_CLIENT_SECRET", ""),
        github_client_id=os.getenv("GITHUB_CLIENT_ID", ""),
        github_client_secret=os.getenv("GITHUB_CLIENT_SECRET", ""),
        oauth_redirect_base=os.getenv("OAUTH_REDIRECT_BASE", "http://localhost:8000"),
        frontend_url=os.getenv("FRONTEND_URL", "http://localhost:5173"),
    )
