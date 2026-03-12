from __future__ import annotations

import base64
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from backend_fastapi import settings
from backend_fastapi.services.openai_llm_service import generate_chat_reply, summarize_legal_text
from backend_fastapi.services.ocr_service import extract_text
from backend_fastapi.services.tts_service import generate_audio


APP_DIR = Path(__file__).resolve().parent
UPLOADS_DIR = APP_DIR / "uploads"
UPLOADS_AUDIO_DIR = UPLOADS_DIR / "audio"
UPLOADS_AUDIO_DIR.mkdir(parents=True, exist_ok=True)

app = FastAPI(title="LegalEase FastAPI Backend")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["GET", "POST", "PUT"],
    allow_headers=["Content-Type"],
)

app.mount("/uploads/audio", StaticFiles(directory=str(UPLOADS_AUDIO_DIR)), name="uploads-audio")


class ChatRequest(BaseModel):
    message: str
    history: Optional[List[Dict[str, Any]]] = None


LANGUAGE_VOICE_MAP = {
    "english": "en-IN-NeerjaNeural",
    "hindi":   "hi-IN-SwaraNeural",
    "telugu":  "te-IN-ShrutiNeural",
}
_DEFAULT_VOICE = LANGUAGE_VOICE_MAP["english"]

def _voice_for(language: Optional[str]) -> str:
    """Return the Azure TTS voice for the given language string."""
    return LANGUAGE_VOICE_MAP.get((language or "english").strip().lower(), _DEFAULT_VOICE)

class TTSRequest(BaseModel):
    text: str
    language: Optional[str] = "English"


def _status_from_error(msg: str) -> int:
    m = msg.lower()
    if "api key" in m:
        return 401
    if "429" in m or "quota" in m:
        return 429
    if "too large" in m or "payload" in m:
        return 413
    if "safety" in m:
        return 400
    return 500


@app.get("/api/health")
def health() -> dict:
    return {
        "status": "OK",
        "timestamp": __import__("datetime").datetime.utcnow().isoformat() + "Z",
        "openaiKeyLoaded": bool(settings.OPENAI_API_KEY),
        "modelId": settings.OPENAI_MODEL,
        "endpoints": ["/api/chat", "/api/scan", "/api/health"],
    }


@app.post("/api/chat")
def chat(req: ChatRequest) -> dict:
    if not req.message or not isinstance(req.message, str):
        raise HTTPException(status_code=400, detail="Invalid message format")
    try:
        reply = generate_chat_reply(message=req.message, history=req.history)
        return {"reply": reply}
    except Exception as e:
        msg = str(e)
        status = _status_from_error(msg)
        error_message = "Failed to process request"
        if "api key" in msg.lower():
            error_message = "Invalid or missing API Key"
        raise HTTPException(status_code=status, detail={"error": error_message, "details": msg})


@app.post("/api/generate-audio")
def tts(req: TTSRequest) -> dict:
    if not settings.AZURE_TTS_KEY:
        raise HTTPException(
            status_code=401,
            detail={"error": "Azure TTS key (AZURE_TTS_KEY) is missing from server configuration."},
        )
    if not req.text or not isinstance(req.text, str):
        raise HTTPException(status_code=400, detail={"error": "Text is required for speech generation."})
    voice = _voice_for(req.language)
    try:
        audio = generate_audio(
            text=req.text,
            azure_key=settings.AZURE_TTS_KEY,
            azure_region=settings.AZURE_TTS_REGION or "eastus",
            azure_voice=voice,
            uploads_dir=UPLOADS_DIR,
        )
        return {"audioBase64": audio["audioBase64"], "mimeType": audio["mimeType"]}
    except RuntimeError as e:
        msg = str(e)
        status = 401 if ("401" in msg or "403" in msg or "unauthorized" in msg.lower()) else 500
        raise HTTPException(status_code=status, detail={"error": msg})
    except Exception as e:
        raise HTTPException(status_code=500, detail={"error": "Failed to generate speech", "details": str(e)})


@app.post("/api/scan")
async def scan(document: UploadFile = File(...)) -> dict:
    start = time.time()
    if not document:
        raise HTTPException(
            status_code=400,
            detail={"success": False, "error": "No file uploaded. Please upload a PDF or image file."},
        )

    if document.content_type not in settings.ALLOWED_MIME_TYPES:
        raise HTTPException(
            status_code=400,
            detail={
                "success": False,
                "error": f"Invalid file type: {document.content_type}. Allowed: PDF, PNG, JPG, WebP, BMP, TIFF",
            },
        )

    file_bytes = await document.read()
    if len(file_bytes) > settings.MAX_FILE_SIZE_BYTES:
        raise HTTPException(
            status_code=413,
            detail={"success": False, "error": "File too large. Maximum size is 10 MB."},
        )

    try:
        ocr = extract_text(
            file_bytes=file_bytes,
            mime_type=document.content_type or "",
            original_name=document.filename,
        )

        if not ocr.text or len(ocr.text) < 10:
            raise HTTPException(
                status_code=422,
                detail={
                    "success": False,
                    "error": "Could not extract readable text from the document.",
                    "extractedText": ocr.text or "",
                },
            )

        summary_text = summarize_legal_text(ocr.text)

        audio_result: Optional[Dict[str, Any]] = None
        if settings.AZURE_TTS_KEY:
            try:
                audio_result = generate_audio(
                    text=summary_text,
                    azure_key=settings.AZURE_TTS_KEY,
                    azure_region=settings.AZURE_TTS_REGION or "eastus",
                    azure_voice=_DEFAULT_VOICE,
                    uploads_dir=UPLOADS_DIR,
                )
            except Exception:
                audio_result = None

        elapsed = f"{(time.time() - start):.1f}s"
        return {
            "success": True,
            "extractedText": ocr.text,
            "ocrMethod": ocr.method,
            "summary": summary_text,
            "model": settings.OPENAI_MODEL,
            "audioBase64": (audio_result or {}).get("audioBase64"),
            "audioPath": (audio_result or {}).get("audioPath"),
            "mimeType": (audio_result or {}).get("mimeType"),
            "fileName": document.filename,
            "processingTime": elapsed,
        }
    except HTTPException:
        raise
    except Exception as e:
        elapsed = f"{(time.time() - start):.1f}s"
        msg = str(e)
        raise HTTPException(
            status_code=_status_from_error(msg),
            detail={"success": False, "error": msg, "processingTime": elapsed},
        )


