import os
from typing import Optional

from dotenv import load_dotenv


load_dotenv()


def _env(name: str, default: Optional[str] = None) -> Optional[str]:
    value = os.getenv(name)
    if value is None or value == "":
        return default
    return value


PORT = int(_env("PORT", "3001") or "3001")

GEMINI_API_KEY = _env("GEMINI_API_KEY")
CHAT_API_KEY = _env("CHAT_API_KEY") or GEMINI_API_KEY
SCAN_API_KEY = _env("SCAN_API_KEY") or GEMINI_API_KEY

AZURE_TTS_KEY    = _env("AZURE_TTS_KEY")
AZURE_TTS_REGION = _env("AZURE_TTS_REGION", "eastus")

OPENAI_API_KEY = _env("OPENAI_API_KEY")
OPENAI_BASE_URL = _env("OPENAI_BASE_URL", "https://api.openai.com/v1")

MAX_FILE_SIZE_BYTES = 10 * 1024 * 1024

ALLOWED_MIME_TYPES = {
    "application/pdf",
    "image/png",
    "image/jpeg",
    "image/jpg",
    "image/webp",
    "image/bmp",
    "image/tiff",
}

MODEL_CANDIDATES = [
    "gemini-2.5-flash",
    "gemini-2.0-flash",
    "gemini-2.0-flash-001",
    "gemini-2.0-flash-lite-001",
    "gemini-2.5-flash-lite",
]

# Chat “legal only” system instruction (mirrors backend/server.js)
LEGAL_SYSTEM_PROMPT = """You are a professional legal assistant specialized in Indian law.
You must only answer questions related to:
- Law
- Legal rights
- Court procedures
- Consumer rights
- Contracts
- Legal documentation
- Criminal law
- Civil law
- Government legal policies

If a user asks anything unrelated to law, respond strictly with:
'I am designed to answer legal-related questions only.'

Do not answer non-legal topics under any circumstances."""

# Scanner prompt from backend/server.js (scan flow uses services/geminiService.js prompt,
# but we keep the server.js scan prompt here for compatibility if needed).
SCAN_PROMPT = """Analyze this legal document and generate a clear, structured bullet point summary.
Highlight the following:
- **Key Clauses**: Important terms and conditions
- **Obligations**: What each party must do
- **Risks**: Potential legal risks or red flags
- **Important Dates**: Deadlines, effective dates, expiry dates
- **Penalties**: Any fines, consequences for breach
- **Rights**: Rights granted to each party

Use simple language that a layperson can understand. Format as clean bullet points."""

# Default OpenAI chat model
OPENAI_MODEL = _env("OPENAI_MODEL", "gpt-4o")

