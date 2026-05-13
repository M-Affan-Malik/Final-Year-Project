from __future__ import annotations

import io
import os


def transcribe_media_bytes(*, data: bytes, filename: str = "answer.webm") -> str:
    """
    Transcribe uploaded interview media using Groq's OpenAI-compatible STT API.
    Expects:
      - GROQ_API_KEY in environment
      - optional GROQ_STT_MODEL in environment
    """
    api_key = os.getenv("GROQ_API_KEY")
    if not api_key:
        raise RuntimeError("GROQ_API_KEY is not set (required for Groq transcription)")

    model = os.getenv("GROQ_STT_MODEL", "whisper-large-v3-turbo")

    try:
        from openai import OpenAI
    except ImportError as e:
        raise RuntimeError(
            "openai package is not installed. Install it with: pip install openai"
        ) from e

    client = OpenAI(
        api_key=api_key,
        base_url="https://api.groq.com/openai/v1",
    )

    file_obj = io.BytesIO(data)
    file_obj.name = filename or "answer.webm"

    try:
        result = client.audio.transcriptions.create(
            model=model,
            file=file_obj,
            language="en",
        )
    except Exception as e:
        raise RuntimeError(f"Groq transcription failed: {e}") from e

    text = getattr(result, "text", None)
    if not text:
        raise RuntimeError("Groq transcription returned no text")

    return text.strip()