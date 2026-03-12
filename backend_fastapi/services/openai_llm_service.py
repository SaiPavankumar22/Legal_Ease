from pathlib import Path
from typing import Any, Dict, List, Optional

import faiss
import numpy as np
from openai import OpenAI

from backend_fastapi import settings


# ---------------------------------------------------------------------------
# RAG / FAISS configuration
# ---------------------------------------------------------------------------
EMBEDDING_MODEL = "text-embedding-3-small"
EMBEDDING_DIM = 1536

BASE_DIR = Path(__file__).resolve().parents[2]
FAISS_INDEX_PATH = BASE_DIR / "legal_faiss.index"
TEXTS_PATH = BASE_DIR / "legal_texts.npy"

_FAISS_INDEX: Optional[faiss.Index] = None
_LEGAL_TEXTS: List[str] = []

# System prompt used for legal Q&A (RAG path)
RAG_SYSTEM_PROMPT = (
    "You are an Indian legal assistant. "
    "Use ONLY the provided legal context. "
    "Cite section numbers clearly. "
    "Explain in simple language for common citizens. "
    "Add a short disclaimer that this is not legal advice."
)

# Prompt prefix used when summarizing a scanned document
LEGAL_SUMMARY_PROMPT = """You are an expert legal document analyst. Summarize the following legal document into concise bullet points.

RULES:
- Use simple, easy-to-understand language
- Highlight key legal obligations
- Highlight important dates and deadlines
- Highlight penalties, fines, or consequences
- Highlight actions required by each party
- Keep each bullet point to 1-2 sentences maximum
- Use bullet points (•) for formatting
- If the document is not legal, still summarize it clearly.
"""


# ---------------------------------------------------------------------------
# OpenAI client helper
# ---------------------------------------------------------------------------
def _client() -> OpenAI:
    if not settings.OPENAI_API_KEY:
        raise RuntimeError("OpenAI API key is not configured")
    return OpenAI(
        api_key=settings.OPENAI_API_KEY,
        base_url=settings.OPENAI_BASE_URL,
    )


# ---------------------------------------------------------------------------
# FAISS vector store – loaded once at module import
# ---------------------------------------------------------------------------
def _load_vector_store() -> None:
    global _FAISS_INDEX, _LEGAL_TEXTS

    if _FAISS_INDEX is not None and _LEGAL_TEXTS:
        return

    if not FAISS_INDEX_PATH.exists() or not TEXTS_PATH.exists():
        return

    index = faiss.read_index(str(FAISS_INDEX_PATH))
    if index.d != EMBEDDING_DIM:
        raise RuntimeError(
            f"FAISS index dimension {index.d} does not match expected {EMBEDDING_DIM}"
        )

    texts = np.load(str(TEXTS_PATH), allow_pickle=True).tolist()
    if not isinstance(texts, list):
        raise RuntimeError("legal_texts.npy must contain a list of text chunks")

    _FAISS_INDEX = index
    _LEGAL_TEXTS = texts


_load_vector_store()


# ---------------------------------------------------------------------------
# RAG retrieval
# ---------------------------------------------------------------------------
def retrieve_context(query: str, top_k: int = 3) -> str:
    """Embed the query with text-embedding-3-small, search FAISS, return top-k chunks."""
    if not query or _FAISS_INDEX is None or not _LEGAL_TEXTS:
        return ""

    client = _client()
    emb_resp = client.embeddings.create(model=EMBEDDING_MODEL, input=query)
    vector = np.array(emb_resp.data[0].embedding, dtype="float32")

    if vector.shape[0] != EMBEDDING_DIM:
        raise RuntimeError(
            f"Embedding dimension {vector.shape[0]} does not match expected {EMBEDDING_DIM}"
        )

    vector = np.expand_dims(vector, axis=0)
    _, indices = _FAISS_INDEX.search(vector, top_k)

    chunks: List[str] = []
    for idx in indices[0]:
        if 0 <= idx < len(_LEGAL_TEXTS):
            text = _LEGAL_TEXTS[idx]
            if isinstance(text, str) and text.strip():
                chunks.append(text.strip())

    return "\n\n---\n\n".join(chunks) if chunks else ""


# ---------------------------------------------------------------------------
# Chat history normalisation (Gemini format → OpenAI format)
# ---------------------------------------------------------------------------
def _history_to_messages(history: Optional[List[Dict[str, Any]]]) -> List[Dict[str, str]]:
    out: List[Dict[str, str]] = []
    for h in (history or []):
        role = h.get("role")
        if role not in ("user", "model"):
            continue
        openai_role = "assistant" if role == "model" else "user"
        text = ""
        parts = h.get("parts")
        if isinstance(parts, list) and parts and isinstance(parts[0], dict):
            text = parts[0].get("text", "") or ""
        elif isinstance(h.get("text"), str):
            text = h["text"]
        if text:
            out.append({"role": openai_role, "content": text})
    return out


# ---------------------------------------------------------------------------
# generate_chat_reply  –  used by  POST /api/chat
# Three paths:
#   1. Translation request (SmartScanner language toggle) → pure GPT-4o translation
#   2. Legal Q&A with FAISS context → RAG + GPT-4o
#   3. No FAISS context found → fixed "insufficient information" reply
# ---------------------------------------------------------------------------
def _extract_content(choice) -> str:
    content = choice.message.content or ""
    if isinstance(content, str):
        return content.strip()
    if isinstance(content, list):
        return "".join(p.get("text", "") for p in content if isinstance(p, dict)).strip()
    return str(content).strip()


def generate_chat_reply(*, message: str, history: Optional[List[Dict[str, Any]]]) -> str:
    if not message or not isinstance(message, str):
        raise ValueError("Invalid message")

    client = _client()

    # ── Path 1: Translation (SmartScanner language toggle) ─────────────────
    # translateText() in gemini.js always starts the prompt with this prefix.
    if "Translate the following text into" in message:
        resp = client.chat.completions.create(
            model=settings.OPENAI_MODEL,
            messages=[
                {
                    "role": "system",
                    "content": (
                        "You are a translation assistant. "
                        "Translate the provided text into the language the user requests. "
                        "Preserve bullet points, bold markers (**), and all formatting exactly. "
                        "Return only the translated text with no extra commentary."
                    ),
                },
                {"role": "user", "content": message},
            ],
            max_tokens=1500,
        )
        return _extract_content(resp.choices[0])

    # ── Path 2 & 3: Legal Q&A with RAG ─────────────────────────────────────
    context = retrieve_context(message, top_k=3)
    if not context.strip():
        return "I do not have sufficient legal information to answer this question."

    messages: List[Dict[str, str]] = [{"role": "system", "content": RAG_SYSTEM_PROMPT}]
    messages.extend(_history_to_messages(history))
    messages.append(
        {
            "role": "user",
            "content": (
                "Use ONLY the following legal context to answer the question.\n\n"
                f"LEGAL CONTEXT:\n{context}\n\n"
                f"USER QUESTION:\n{message}"
            ),
        }
    )

    resp = client.chat.completions.create(
        model=settings.OPENAI_MODEL,
        messages=messages,
        max_tokens=1000,
    )
    return _extract_content(resp.choices[0])


# ---------------------------------------------------------------------------
# summarize_legal_text  –  used by  POST /api/scan
# ---------------------------------------------------------------------------
def summarize_legal_text(extracted_text: str) -> str:
    if not extracted_text or len(extracted_text.strip()) < 10:
        raise ValueError("Extracted text is too short to summarize")

    max_chars = 50000
    truncated = (
        extracted_text[:max_chars] + "\n\n[Document truncated due to length...]"
        if len(extracted_text) > max_chars
        else extracted_text
    )

    client = _client()
    prompt = f"{LEGAL_SUMMARY_PROMPT}\n\nDOCUMENT TEXT:\n{truncated}\n\nSummary:\n"

    resp = client.chat.completions.create(
        model=settings.OPENAI_MODEL,
        messages=[
            {"role": "system", "content": "You are a professional legal assistant."},
            {"role": "user", "content": prompt},
        ],
        max_tokens=800,
    )
    return _extract_content(resp.choices[0])
