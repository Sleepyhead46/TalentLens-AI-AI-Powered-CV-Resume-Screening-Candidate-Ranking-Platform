from datetime import datetime
from typing import Any, Dict, List, Optional
import uuid
from pydantic import BaseModel, Field


class EvidenceItem(BaseModel):
    criterion: str
    claim: str
    quote_from_resume: str
    is_verified: bool = True


class AIScreeningOutput(BaseModel):
    matched_skills: List[str] = Field(default_factory=list)
    missing_required_skills: List[str] = Field(default_factory=list)
    matched_preferred_skills: List[str] = Field(default_factory=list)
    estimated_experience_years: float = Field(default=0.0, ge=0.0, le=60.0)
    experience_assessment: str = "Insufficient information"
    education_analysis: str = "Not specified"
    responsibilities_match_score: float = Field(default=50.0, ge=0.0, le=100.0)
    education_match_score: float = Field(default=50.0, ge=0.0, le=100.0)
    certification_match_score: float = Field(default=0.0, ge=0.0, le=100.0)
    strengths: List[str] = Field(default_factory=list)
    skill_gaps: List[str] = Field(default_factory=list)
    concerns: List[str] = Field(default_factory=list)
    missing_information: List[str] = Field(default_factory=list)
    evidence: List[EvidenceItem] = Field(default_factory=list)
    explanation: str = ""
    confidence: float = Field(default=0.75, ge=0.0, le=1.0)


class ScreeningStartRequest(BaseModel):
    candidate_ids: Optional[List[uuid.UUID]] = None
    use_pro_model: bool = False
    run_async: bool = False


class ScreeningOverrideRequest(BaseModel):
    recommendation: str = Field(pattern="^(Shortlist|Review|Hold|Reject)$")
    reason: Optional[str] = None


class ScreeningSessionResponse(BaseModel):
    id: uuid.UUID
    job_id: uuid.UUID
    status: str
    total_candidates: int
    processed_candidates: int
    failed_candidates: int
    ai_provider: str
    ai_model: str
    created_at: datetime
    completed_at: Optional[datetime]

    model_config = {"from_attributes": True}


class ScreeningEvidenceResponse(BaseModel):
    id: uuid.UUID
    criterion: str
    claim: str
    quote_from_resume: str
    is_verified: bool

    model_config = {"from_attributes": True}


class ScreeningResultResponse(BaseModel):
    id: uuid.UUID
    job_id: uuid.UUID
    candidate_id: uuid.UUID
    candidate_name: Optional[str] = None
    candidate_email: Optional[str] = None
    resume_id: Optional[uuid.UUID]
    overall_score: float
    category_scores: Dict[str, float]
    match_tier: str
    recommendation: str
    human_override_recommendation: Optional[str]
    matched_skills: List[str]
    missing_required_skills: List[str]
    matched_preferred_skills: List[str]
    experience_analysis: Dict[str, Any]
    education_analysis: str
    strengths: List[str]
    skill_gaps: List[str]
    concerns: List[str]
    missing_information: List[str]
    explanation: str
    confidence: float
    ai_provider: str
    ai_model: str
    latency_ms: Optional[int]
    token_usage: Dict[str, Any]
    estimated_cost_usd: float
    evidences: List[ScreeningEvidenceResponse] = Field(default_factory=list)
    created_at: datetime

    model_config = {"from_attributes": True}
