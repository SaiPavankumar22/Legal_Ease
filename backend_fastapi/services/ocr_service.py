import base64
from dataclasses import dataclass
from typing import List, Optional

import fitz  # PyMuPDF
from openai import OpenAI

from backend_fastapi import settings


@dataclass
class OCRResult:
    text: str
    method: str


def _openai_client() -> OpenAI:
    if not settings.OPENAI_API_KEY:
        raise RuntimeError("OpenAI API key is not configured for image/PDF OCR.")
    return OpenAI(api_key=settings.OPENAI_API_KEY, base_url=settings.OPENAI_BASE_URL)


def _vision_extract_text(image_bytes: bytes) -> str:
    """
    Use OpenAI Vision (gpt-4o) to read text from an image.
    """
    client = _openai_client()
    b64 = base64.b64encode(image_bytes).decode("utf-8")
    data_url = f"data:image/png;base64,{b64}"

    resp = client.chat.completions.create(
        model=settings.OPENAI_MODEL,
        messages=[
            {
                "role": "system",
                "content": "You are an OCR engine. Extract all readable text from the image. Return only the text, no commentary.",
            },
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": "Extract all text from this legal document image."},
                    {"type": "image_url", "image_url": {"url": data_url}},
                ],
            },
        ],
        max_tokens=2048,
    )
    content = resp.choices[0].message.content or ""
    if isinstance(content, str):
        return content.strip()
    if isinstance(content, list):
        return "".join(part.get("text", "") for part in content if isinstance(part, dict)).strip()
    return str(content).strip()


def extract_text(*, file_bytes: bytes, mime_type: str, original_name: Optional[str]) -> OCRResult:
    """
    Extract text from a PDF or image.

    - For PDFs: use PyMuPDF to read the embedded text layer; if empty, fall back to OpenAI Vision per page.
    - For images: use OpenAI Vision OCR.
    """
    if not file_bytes:
        raise ValueError("Empty file received")

    is_pdf = mime_type == "application/pdf" or (original_name or "").lower().endswith(".pdf")
    if is_pdf:
        return _extract_from_pdf(file_bytes)

    # Treat all non-PDF uploads as images and run OpenAI Vision OCR
    text = _vision_extract_text(file_bytes).strip()
    if not text:
        raise ValueError("No readable text found in image.")
    return OCRResult(text=text, method="openai-vision-image")


def _extract_from_pdf(pdf_bytes: bytes) -> OCRResult:
    # Use PyMuPDF to extract text from each page
    doc = fitz.open(stream=pdf_bytes, filetype="pdf")
    texts: List[str] = []
    for page in doc:
        page_text = page.get_text("text") or ""
        if page_text:
            texts.append(page_text)
    text = "\n".join(texts).strip()
    if text:
        return OCRResult(text=text, method="pymupdf-text-layer")

    # If no text layer, fall back to OpenAI Vision on each page (rendered as image)
    vision_texts: List[str] = []
    for page in doc:
        pix = page.get_pixmap(dpi=144)
        image_bytes = pix.tobytes("png")
        page_text = _vision_extract_text(image_bytes)
        if page_text:
            vision_texts.append(page_text)

    combined = "\n\n".join(t.strip() for t in vision_texts if t and t.strip()).strip()
    if not combined:
        raise ValueError("No readable text found in PDF (text layer or image).")
    return OCRResult(text=combined, method="openai-vision-pdf")

