import uuid
from typing import List, Optional
from sqlalchemy import Boolean, Float, ForeignKey, Index, Integer, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, GUID, SoftDeleteMixin, TimestampMixin


DEFAULT_WEIGHTS = {
    "required_technical_skills": 30,
    "relevant_experience": 25,
    "job_responsibilities_match": 20,
    "education": 10,
    "preferred_skills": 10,
    "certifications": 5,
}

DEFAULT_THRESHOLDS = {
    "excellent": 90,
    "strong": 75,
    "moderate": 60,
}


class Job(Base, TimestampMixin, SoftDeleteMixin):
    __tablename__ = "jobs"
    __table_args__ = (
        Index("ix_jobs_org_status", "organization_id", "status"),
    )

    id: Mapped[uuid.UUID] = mapped_column(GUID(), primary_key=True, default=uuid.uuid4)
    organization_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    created_by_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        GUID(), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )

    title: Mapped[str] = mapped_column(String(200), nullable=False, index=True)
    department: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    employment_type: Mapped[str] = mapped_column(String(50), default="full_time", nullable=False)
    seniority_level: Mapped[str] = mapped_column(String(50), default="mid", nullable=False)
    status: Mapped[str] = mapped_column(String(40), default="open", nullable=False, index=True)

    description: Mapped[str] = mapped_column(Text, nullable=False)
    required_skills: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    preferred_skills: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    technical_requirements: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    soft_skills: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    education_requirements: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    certifications: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    custom_criteria: Mapped[list] = mapped_column(JSON, default=list, nullable=False)

    min_experience_years: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    max_experience_years: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    salary_min: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    salary_max: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    salary_currency: Mapped[str] = mapped_column(String(10), default="USD", nullable=False)

    scoring_weights: Mapped[dict] = mapped_column(JSON, default=lambda: dict(DEFAULT_WEIGHTS), nullable=False)
    score_thresholds: Mapped[dict] = mapped_column(JSON, default=lambda: dict(DEFAULT_THRESHOLDS), nullable=False)

    requirements: Mapped[List["JobRequirement"]] = relationship(
        back_populates="job", cascade="all, delete-orphan", lazy="selectin"
    )


class JobRequirement(Base, TimestampMixin):
    __tablename__ = "job_requirements"
    __table_args__ = (
        Index("ix_job_req_job_priority", "job_id", "priority"),
    )

    id: Mapped[uuid.UUID] = mapped_column(GUID(), primary_key=True, default=uuid.uuid4)
    job_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), ForeignKey("jobs.id", ondelete="CASCADE"), nullable=False, index=True
    )
    category: Mapped[str] = mapped_column(
        String(60), nullable=False
    )  # technical_skill, soft_skill, experience, education, certification, responsibility
    priority: Mapped[str] = mapped_column(
        String(30), default="mandatory", nullable=False
    )  # mandatory, preferred, optional
    label: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    weight: Mapped[float] = mapped_column(Float, default=1.0, nullable=False)
    is_ai_generated: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    job: Mapped["Job"] = relationship(back_populates="requirements")
