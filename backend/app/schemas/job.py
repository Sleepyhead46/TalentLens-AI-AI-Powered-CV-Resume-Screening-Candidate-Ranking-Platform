from datetime import datetime
from typing import Dict, List, Optional
import uuid
from pydantic import BaseModel, Field, model_validator


class JobRequirementItem(BaseModel):
    id: Optional[uuid.UUID] = None
    category: str = Field(
        pattern="^(technical_skill|soft_skill|experience|education|certification|responsibility)$"
    )
    priority: str = Field(default="mandatory", pattern="^(mandatory|preferred|optional)$")
    label: str = Field(min_length=1, max_length=255)
    description: Optional[str] = None
    weight: float = Field(default=1.0, ge=0.0, le=10.0)
    is_ai_generated: bool = False


class JobCreate(BaseModel):
    title: str = Field(min_length=2, max_length=200)
    department: Optional[str] = None
    employment_type: str = Field(default="full_time")
    seniority_level: str = Field(default="mid")
    status: str = Field(default="open", pattern="^(draft|open|paused|closed)$")
    description: str = Field(min_length=10)
    required_skills: List[str] = Field(default_factory=list)
    preferred_skills: List[str] = Field(default_factory=list)
    technical_requirements: List[str] = Field(default_factory=list)
    soft_skills: List[str] = Field(default_factory=list)
    education_requirements: List[str] = Field(default_factory=list)
    certifications: List[str] = Field(default_factory=list)
    custom_criteria: List[str] = Field(default_factory=list)
    min_experience_years: float = Field(default=0.0, ge=0.0, le=50.0)
    max_experience_years: Optional[float] = Field(default=None, ge=0.0, le=50.0)
    salary_min: Optional[int] = Field(default=None, ge=0)
    salary_max: Optional[int] = Field(default=None, ge=0)
    salary_currency: str = Field(default="USD", max_length=10)
    scoring_weights: Optional[Dict[str, float]] = None
    score_thresholds: Optional[Dict[str, float]] = None
    requirements: List[JobRequirementItem] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_weights(self):
        if self.scoring_weights:
            total = sum(self.scoring_weights.values())
            if abs(total - 100.0) > 0.5:
                raise ValueError(f"scoring_weights must sum to 100 (got {total})")
        return self


class JobUpdate(BaseModel):
    title: Optional[str] = Field(default=None, min_length=2, max_length=200)
    department: Optional[str] = None
    employment_type: Optional[str] = None
    seniority_level: Optional[str] = None
    status: Optional[str] = Field(default=None, pattern="^(draft|open|paused|closed)$")
    description: Optional[str] = None
    required_skills: Optional[List[str]] = None
    preferred_skills: Optional[List[str]] = None
    technical_requirements: Optional[List[str]] = None
    soft_skills: Optional[List[str]] = None
    education_requirements: Optional[List[str]] = None
    certifications: Optional[List[str]] = None
    custom_criteria: Optional[List[str]] = None
    min_experience_years: Optional[float] = Field(default=None, ge=0.0, le=50.0)
    max_experience_years: Optional[float] = Field(default=None, ge=0.0, le=50.0)
    salary_min: Optional[int] = Field(default=None, ge=0)
    salary_max: Optional[int] = Field(default=None, ge=0)
    salary_currency: Optional[str] = None
    scoring_weights: Optional[Dict[str, float]] = None
    score_thresholds: Optional[Dict[str, float]] = None
    requirements: Optional[List[JobRequirementItem]] = None

    @model_validator(mode="after")
    def validate_weights(self):
        if self.scoring_weights:
            total = sum(self.scoring_weights.values())
            if abs(total - 100.0) > 0.5:
                raise ValueError(f"scoring_weights must sum to 100 (got {total})")
        return self


class JobRequirementResponse(JobRequirementItem):
    id: uuid.UUID
    model_config = {"from_attributes": True}


class JobResponse(BaseModel):
    id: uuid.UUID
    organization_id: uuid.UUID
    title: str
    department: Optional[str]
    employment_type: str
    seniority_level: str
    status: str
    description: str
    required_skills: List[str]
    preferred_skills: List[str]
    technical_requirements: List[str]
    soft_skills: List[str]
    education_requirements: List[str]
    certifications: List[str]
    custom_criteria: List[str]
    min_experience_years: float
    max_experience_years: Optional[float]
    salary_min: Optional[int]
    salary_max: Optional[int]
    salary_currency: str
    scoring_weights: Dict[str, float]
    score_thresholds: Dict[str, float]
    requirements: List[JobRequirementResponse] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class JobListResponse(BaseModel):
    items: List[JobResponse]
    total: int
    page: int
    page_size: int


class GenerateJobFromPromptRequest(BaseModel):
    natural_language_description: str = Field(min_length=20, max_length=10000)


class GeneratedJobStructure(BaseModel):
    title: str
    department: Optional[str] = None
    seniority_level: str = "mid"
    employment_type: str = "full_time"
    min_experience_years: float = 0.0
    max_experience_years: Optional[float] = None
    required_skills: List[str] = Field(default_factory=list)
    preferred_skills: List[str] = Field(default_factory=list)
    technical_requirements: List[str] = Field(default_factory=list)
    soft_skills: List[str] = Field(default_factory=list)
    education_requirements: List[str] = Field(default_factory=list)
    certifications: List[str] = Field(default_factory=list)
    requirements: List[JobRequirementItem] = Field(default_factory=list)
