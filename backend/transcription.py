"""Speech-to-text adapter with temporary file cleanup."""

import os
import tempfile
from pathlib import Path
from typing import Callable, Optional

from openai import OpenAI

from config import get_settings


def transcribe_audio_bytes(
    audio_bytes: bytes,
    filename: str = "recording.webm",
    transcriber: Optional[Callable[[Path], str]] = None,
) -> str:
    """Write audio bytes to a temp file, transcribe, and always delete the temp file."""
    suffix = Path(filename).suffix or ".webm"
    tmp_path: Optional[Path] = None
    try:
        with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
            tmp.write(audio_bytes)
            tmp_path = Path(tmp.name)

        if transcriber is not None:
            return transcriber(tmp_path)

        settings = get_settings()
        client = OpenAI(
            api_key=settings.stt_api_key or "not-set",
            base_url=settings.stt_base_url,
        )
        with open(tmp_path, "rb") as audio_file:
            result = client.audio.transcriptions.create(
                model=settings.stt_model,
                file=audio_file,
            )
        return result.text
    finally:
        if tmp_path and tmp_path.exists():
            os.unlink(tmp_path)
