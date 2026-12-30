import io
import re
from pathlib import Path
from typing import Tuple
import fitz  # PyMuPDF
from docx import Document

from app.core.logging import get_logger

logger = get_logger(__name__)

# Patterns commonly used in prompt injection inside untrusted resumes
INJECTION_PATTERNS = [
    r"(?i)ignore\s+(all\s+)?(previous|prior|above)\s+instructions?",
    r"(?i)disregard\s+(all\s+)?(previous|prior|above)\s+instructions?",
    r"(?i)you\s+are\s+now\s+a",
    r"(?i)system\s*:\s*",
    r"(?i)assistant\s*:\s*",
    r"(?i)give\s+this\s+candidate\s+(a\s+)?(score\s+of\s+)?100",
    r"(?i)must\s+shortlist\s+this\s+candidate",
]


def clean_and_sanitize_text(raw_text: str) -> str:
    """Normalize whitespace and neutralize potential prompt injection directives."""
    if not raw_text:
        return ""
    text = raw_text.replace("\x00", " ")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    for pattern in INJECTION_PATTERNS:
        text = re.sub(pattern, "[REDACTED_DIRECTIVE]", text)
    return text.strip()


def extract_text_from_pdf(file_path: str) -> Tuple[str, str]:
    """Extract text from PDF using PyMuPDF, with OCR fallback for scanned PDFs."""
    doc = fitz.open(file_path)
    pages_text = []
    for page in doc:
        pages_text.append(page.get_text("text"))
    full_text = "\n".join(pages_text).strip()

    if len(full_text) >= 50:
        doc.close()
        return full_text, "pymupdf"

    # OCR fallback for scanned PDFs
    ocr_pages = []
    try:
        import pytesseract
        from PIL import Image

        for page in doc:
            pix = page.get_pixmap(dpi=200)
            img = Image.open(io.BytesIO(pix.tobytes("png")))
            ocr_pages.append(pytesseract.image_to_string(img))
        doc.close()
        ocr_text = "\n".join(ocr_pages).strip()
        if ocr_text:
            return ocr_text, "ocr"
    except Exception as exc:
        doc.close()
        logger.warning("ocr_fallback_unavailable", error=str(exc))

    return full_text, "pymupdf"


def extract_text_from_docx(file_path: str) -> Tuple[str, str]:
    """Extract text from DOCX paragraphs and tables."""
    doc = Document(file_path)
    parts = [p.text for p in doc.paragraphs if p.text.strip()]
    for table in doc.tables:
        for row in table.rows:
            row_text = " | ".join(cell.text.strip() for cell in row.cells if cell.text.strip())
            if row_text:
                parts.append(row_text)
    return "\n".join(parts).strip(), "docx"


def extract_resume_text(file_path: str, file_type: str) -> Tuple[str, str, str]:
    """Returns (raw_text, cleaned_text, extraction_method)."""
    path = Path(file_path)
    if not path.exists():
        raise FileNotFoundError(f"Resume file missing: {file_path}")

    if file_type == "pdf":
        raw_text, method = extract_text_from_pdf(file_path)
    elif file_type == "docx":
        raw_text, method = extract_text_from_docx(file_path)
    else:
        raise ValueError(f"Unsupported file type: {file_type}")

    cleaned = clean_and_sanitize_text(raw_text)
    return raw_text, cleaned, method
