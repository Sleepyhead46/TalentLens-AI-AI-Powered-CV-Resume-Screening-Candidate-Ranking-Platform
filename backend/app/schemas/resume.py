from datetime import datetime
from typing import Any, Dict, List, Optional
import uuid
from pydantic import BaseModel, Field


class ResumeResponse(BaseModel):
    id: uuid.UUID
    organization_id: uuid.UUID
    candidate_id: Optional[uuid.UUID]
    original_filename: str
    file_type: str
    file_size_bytes: int
    file_hash: str
    processing_status: str
    extraction_method: Optional[str]
    parsed_data: Dict[str, Any] = Field(default_factory=dict)
    error_message: Optional[str]
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class ResumeUploadResponse(BaseModel):
    resume: ResumeResponse
    is_duplicate: bool = False
    candidate_id: Optional[uuid.UUID] = None
    message: str


class BulkResumeUploadResponse(BaseModel):
    uploaded: List[ResumeUploadResponse]
    failed: List[Dict[str, str]]
    total_uploaded: int
    total_failed: int
