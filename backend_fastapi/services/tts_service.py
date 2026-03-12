from __future__ import annotations

import base64
import re
import time
import xml.sax.saxutils as saxutils
from pathlib import Path

import requests


AZURE_TTS_ENDPOINT = "https://{region}.tts.speech.microsoft.com/cognitiveservices/v1"
OUTPUT_FORMAT = "audio-16khz-128kbitrate-mono-mp3"
DEFAULT_VOICE = "en-IN-NeerjaNeural"


def _locale_from_voice(voice: str) -> str:
    """Extract the BCP-47 locale from a voice name, e.g. 'te-IN-ShrutiNeural' → 'te-IN'."""
    parts = voice.split("-")
    if len(parts) >= 2:
        return f"{parts[0]}-{parts[1]}"
    return "en-IN"


def _clean_text(text: str) -> str:
    """Strip markdown and symbols that Azure TTS would read aloud verbatim."""
    # Remove bold/italic markers
    text = re.sub(r"\*{1,3}(.*?)\*{1,3}", r"\1", text)
    # Convert bullet symbols to a natural pause/comma
    text = re.sub(r"^\s*[•▪▸◆\-]\s*", "", text, flags=re.MULTILINE)
    # Remove lines that are only dashes/underscores (dividers)
    text = re.sub(r"^[-_]{3,}\s*$", "", text, flags=re.MULTILINE)
    # Collapse multiple blank lines
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def generate_audio(
    *,
    text: str,
    azure_key: str,
    azure_region: str,
    azure_voice: str,
    uploads_dir: Path,
) -> dict:
    if not azure_key:
        raise ValueError("Azure TTS key is not configured")
    if not azure_region:
        raise ValueError("Azure TTS region is not configured")
    if not text or len(text.strip()) < 5:
        raise ValueError("Text is too short for audio generation")

    voice = azure_voice.strip() if azure_voice else DEFAULT_VOICE
    locale = _locale_from_voice(voice)

    cleaned = _clean_text(text[:5000])
    escaped = saxutils.escape(cleaned)

    ssml = (
        f"<speak version='1.0' xml:lang='{locale}'>"
        f"<voice xml:lang='{locale}' name='{voice}'>{escaped}</voice>"
        f"</speak>"
    )

    url = AZURE_TTS_ENDPOINT.format(region=azure_region.strip())
    resp = requests.post(
        url,
        headers={
            "Ocp-Apim-Subscription-Key": azure_key,
            "Content-Type": "application/ssml+xml",
            "X-Microsoft-OutputFormat": OUTPUT_FORMAT,
        },
        data=ssml.encode("utf-8"),
        timeout=60,
    )

    if not resp.ok:
        raise RuntimeError(
            f"Azure TTS returned {resp.status_code}: {resp.text[:400]}"
        )

    audio_bytes = resp.content
    audio_b64 = base64.b64encode(audio_bytes).decode("utf-8")

    audio_dir = uploads_dir / "audio"
    audio_dir.mkdir(parents=True, exist_ok=True)

    file_name = f"scan_{int(time.time() * 1000)}.mp3"
    (audio_dir / file_name).write_bytes(audio_bytes)

    return {
        "audioBase64": audio_b64,
        "audioPath": f"/uploads/audio/{file_name}",
        "mimeType": "audio/mpeg",
    }
