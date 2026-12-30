import hashlib
import os
from pathlib import Path
import uuid
from app.core.config import settings
from app.core.exceptions import ValidationException


PDF_MAGIC = b"%PDF-"
DOCX_MAGIC = b"PK\x03\x04"


def validate_and_hash_upload(filename: str, content: bytes) -> tuple[str, str]:
    """Validate file extension, size, and magic bytes. Returns (file_type, sha256_hash)."""
    if not filename:
        raise ValidationException("Filename is required")

    ext = Path(filename).suffix.lower().lstrip(".")
    if ext not in settings.allowed_extensions_list:
        raise ValidationException(
            f"Unsupported file type '.{ext}'. Allowed: {', '.join(settings.allowed_extensions_list)}"
        )

    if len(content) == 0:
        raise ValidationException("Uploaded file is empty")

    if len(content) > settings.max_upload_bytes:
        raise ValidationException(
            f"File size exceeds maximum allowed limit of {settings.MAX_UPLOAD_SIZE_MB} MB"
        )

    if ext == "pdf" and not content.startswith(PDF_MAGIC):
        raise ValidationException("Invalid PDF file signature")
    if ext == "docx" and not content.startswith(DOCX_MAGIC):
        raise ValidationException("Invalid DOCX file signature")

    file_hash = hashlib.sha256(content).hexdigest()
    return ext, file_hash


def save_resume_file(organization_id: uuid.UUID, file_type: str, content: bytes) -> str:
    """Save file to isolated organization directory using a random UUID filename."""
    base_dir = Path(settings.LOCAL_STORAGE_PATH).resolve()
    org_dir = base_dir / str(organization_id)
    org_dir.mkdir(parents=True, exist_ok=True)
    safe_name = f"{uuid.uuid4()}.{file_type}"
    target_path = (org_dir / safe_name).resolve()
    if not str(target_path).startswith(str(org_dir)):
        raise ValidationException("Invalid storage path")
    target_path.write_bytes(content)
    return str(target_path)
