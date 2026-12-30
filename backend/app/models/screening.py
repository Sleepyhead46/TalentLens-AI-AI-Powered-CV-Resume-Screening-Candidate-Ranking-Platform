import uuid
from datetime import datetime
from typing import List, Optional
from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Index, Integer, JSON, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, GUID, TimestampMixin


PIPELINE_STAGES = [
    "Applied",
    "Resume Processing",
    "Screening Completed",
    "Under Review",
    "Shortlisted",
    "Interview Scheduled",
    "Interview Completed",
    "Selected",
    "Rejected",
]


class ScreeningSession(Base, TimestampMixin):
    __tablename__ = "screening_sessions"

    id: Mapped[uuid.UUID] = mapped_column(GUID(), primary_key=True, default=uuid.uuid4)
    organization_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    job_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), ForeignKey("jobs.id", ondelete="CASCADE"), nullable=False, index=True
    )
    triggered_by_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        GUID(), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    status: Mapped[str] = mapped_column(
        String(40), default="pending", nullable=False
    )  # pending, running, completed, failed
    total_candidates: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    processed_candidates: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    failed_candidates: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    ai_provider: Mapped[str] = mapped_column(String(50), default="gemini", nullable=False)
    ai_model: Mapped[str] = mapped_column(String(100), default="gemini-2.5-flash", nullable=False)
    celery_task_id: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)


class ScreeningResult(Base, TimestampMixin):
    __tablename__ = "screening_results"
    __table_args__ = (
        Index("ix_screening_results_job_score", "job_id", "overall_score"),
        Index("ix_screening_results_org_job", "organization_id", "job_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(GUID(), primary_key=True, default=uuid.uuid4)
    organization_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    session_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        GUID(), ForeignKey("screening_sessions.id", ondelete="SET NULL"), nullable=True, index=True
    )
    job_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), ForeignKey("jobs.id", ondelete="CASCADE"), nullable=False, index=True
    )
    candidate_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), ForeignKey("candidates.id", ondelete="CASCADE"), nullable=False, index=True
    )
    resume_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        GUID(), ForeignKey("resumes.id", ondelete="SET NULL"), nullable=True
    )

    overall_score: Mapped[float] = mapped_column(Float, nullable=False, index=True)
    category_scores: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    match_tier: Mapped[str] = mapped_column(String(40), nullable=False)  # Excellent Match, Strong Match, Moderate Match, Requires Review
    recommendation: Mapped[str] = mapped_column(String(50), nullable=False)  # Shortlist, Review, Hold, Reject Recommendation
    human_override_recommendation: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    overridden_by_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        GUID(), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )

    matched_skills: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    missing_required_skills: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    matched_preferred_skills: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    experience_analysis: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    education_analysis: Mapped[str] = mapped_column(Text, default="", nullable=False)
    strengths: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    skill_gaps: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    concerns: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    missing_information: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    explanation: Mapped[str] = mapped_column(Text, default="", nullable=False)
    confidence: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)

    ai_provider: Mapped[str] = mapped_column(String(50), default="gemini", nullable=False)
    ai_model: Mapped[str] = mapped_column(String(100), default="gemini-2.5-flash", nullable=False)
    latency_ms: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    token_usage: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    estimated_cost_usd: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)

    evidences: Mapped[List["ScreeningEvidence"]] = relationship(
        back_populates="screening_result", cascade="all, delete-orphan", lazy="selectin"
    )


class ScreeningEvidence(Base, TimestampMixin):
    __tablename__ = "screening_evidence"

    id: Mapped[uuid.UUID] = mapped_column(GUID(), primary_key=True, default=uuid.uuid4)
    screening_result_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), ForeignKey("screening_results.id", ondelete="CASCADE"), nullable=False, index=True
    )
    criterion: Mapped[str] = mapped_column(String(150), nullable=False)
    claim: Mapped[str] = mapped_column(Text, nullable=False)
    quote_from_resume: Mapped[str] = mapped_column(Text, nullable=False)
    is_verified: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    screening_result: Mapped["ScreeningResult"] = relationship(back_populates="evidences")


class CandidateApplication(Base, TimestampMixin):
    __tablename__ = "candidate_applications"
    __table_args__ = (
        UniqueConstraint("job_id", "candidate_id", name="uq_job_candidate_app"),
        Index("ix_app_org_stage", "organization_id", "stage"),
    )

    id: Mapped[uuid.UUID] = mapped_column(GUID(), primary_key=True, default=uuid.uuid4)
    organization_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    job_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), ForeignKey("jobs.id", ondelete="CASCADE"), nullable=False, index=True
    )
    candidate_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), ForeignKey("candidates.id", ondelete="CASCADE"), nullable=False, index=True
    )
    resume_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        GUID(), ForeignKey("resumes.id", ondelete="SET NULL"), nullable=True
    )
    stage: Mapped[str] = mapped_column(String(50), default="Applied", nullable=False, index=True)
    rejection_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    rejected_by_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        GUID(), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    shortlisted_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)


class RecruiterNote(Base, TimestampMixin):
    __tablename__ = "recruiter_notes"

    id: Mapped[uuid.UUID] = mapped_column(GUID(), primary_key=True, default=uuid.uuid4)
    organization_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    candidate_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), ForeignKey("candidates.id", ondelete="CASCADE"), nullable=False, index=True
    )
    job_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        GUID(), ForeignKey("jobs.id", ondelete="SET NULL"), nullable=True
    )
    author_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    content: Mapped[str] = mapped_column(Text, nullable=False)


class InterviewRecord(Base, TimestampMixin):
    __tablename__ = "interview_records"

    id: Mapped[uuid.UUID] = mapped_column(GUID(), primary_key=True, default=uuid.uuid4)
    organization_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    application_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), ForeignKey("candidate_applications.id", ondelete="CASCADE"), nullable=False, index=True
    )
    interviewer_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        GUID(), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    scheduled_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    interview_type: Mapped[str] = mapped_column(String(50), default="technical", nullable=False)
    status: Mapped[str] = mapped_column(String(40), default="scheduled", nullable=False)
    feedback: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    rating: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
