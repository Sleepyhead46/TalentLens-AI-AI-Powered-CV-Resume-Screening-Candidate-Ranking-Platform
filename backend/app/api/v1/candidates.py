from datetime import datetime, timezone
from typing import List, Optional
import uuid
from fastapi import APIRouter, Depends, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import CurrentContext, require_permission
from app.core.exceptions import NotFoundException, ValidationException
from app.db.session import get_db
from app.models.candidate import Candidate
from app.models.screening import (
    CandidateApplication,
    InterviewRecord,
    PIPELINE_STAGES,
    RecruiterNote,
    ScreeningResult,
)
from app.models.system import ActivityLog

router = APIRouter(prefix="/candidates", tags=["Candidates & Pipeline"])


class CandidateUpdateRequest(BaseModel):
    full_name: Optional[str] = None
    phone: Optional[str] = None
    location: Optional[str] = None
    current_title: Optional[str] = None
    total_experience_years: Optional[float] = None
    linkedin_url: Optional[str] = None
    github_url: Optional[str] = None
    portfolio_url: Optional[str] = None


class ShortlistRequest(BaseModel):
    job_id: uuid.UUID


class RejectRequest(BaseModel):
    job_id: uuid.UUID
    reason: str = Field(min_length=5, max_length=2000)


class StageMoveRequest(BaseModel):
    job_id: uuid.UUID
    stage: str


class NoteCreateRequest(BaseModel):
    job_id: Optional[uuid.UUID] = None
    content: str = Field(min_length=1, max_length=5000)


class InterviewCreateRequest(BaseModel):
    application_id: uuid.UUID
    scheduled_at: datetime
    interview_type: str = Field(default="technical")


@router.get("")
async def list_candidates(
    search: Optional[str] = Query(default=None),
    min_experience: Optional[float] = Query(default=None, ge=0),
    skill: Optional[str] = Query(default=None),
    job_id: Optional[uuid.UUID] = Query(default=None),
    stage: Optional[str] = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    ctx: CurrentContext = Depends(require_permission("candidate:read")),
    db: AsyncSession = Depends(get_db),
):
    stmt = select(Candidate).where(
        Candidate.organization_id == ctx.organization_id,
        Candidate.is_deleted == False,
    )
    if search:
        stmt = stmt.where(Candidate.full_name.ilike(f"%{search}%"))
    if min_experience is not None:
        stmt = stmt.where(Candidate.total_experience_years >= min_experience)

    candidates = (await db.execute(stmt.order_by(Candidate.created_at.desc()).limit(limit))).scalars().all()

    results = []
    for c in candidates:
        cand_skills = [s.name for s in c.skills]
        if skill and not any(skill.lower() in s.lower() for s in cand_skills):
            continue

        app_stmt = select(CandidateApplication).where(
            CandidateApplication.candidate_id == c.id,
            CandidateApplication.organization_id == ctx.organization_id,
        )
        if job_id:
            app_stmt = app_stmt.where(CandidateApplication.job_id == job_id)
        apps = (await db.execute(app_stmt)).scalars().all()
        if stage and not any(a.stage == stage for a in apps):
            continue

        results.append(
            {
                "id": c.id,
                "full_name": c.full_name,
                "email": c.email,
                "phone": c.phone,
                "location": c.location,
                "current_title": c.current_title,
                "total_experience_years": c.total_experience_years,
                "skills": cand_skills,
                "applications": [
                    {
                        "id": a.id,
                        "job_id": a.job_id,
                        "resume_id": a.resume_id,
                        "stage": a.stage,
                        "rejection_reason": a.rejection_reason,
                    }
                    for a in apps
                ],
                "created_at": c.created_at,
            }
        )
    return results


@router.get("/compare")
async def compare_candidates(
    job_id: uuid.UUID = Query(...),
    candidate_ids: str = Query(..., description="Comma-separated candidate UUIDs (max 5)"),
    ctx: CurrentContext = Depends(require_permission("candidate:read")),
    db: AsyncSession = Depends(get_db),
):
    raw_ids = [s.strip() for s in candidate_ids.split(",") if s.strip()]
    if len(raw_ids) < 2 or len(raw_ids) > 5:
        raise ValidationException("Select between 2 and 5 candidates to compare")

    uuids = [uuid.UUID(i) for i in raw_ids]
    compared = []
    for cid in uuids:
        cand = (
            await db.execute(
                select(Candidate).where(
                    Candidate.id == cid,
                    Candidate.organization_id == ctx.organization_id,
                    Candidate.is_deleted == False,
                )
            )
        ).scalar_one_or_none()
        if not cand:
            continue

        sr = (
            await db.execute(
                select(ScreeningResult)
                .where(
                    ScreeningResult.job_id == job_id,
                    ScreeningResult.candidate_id == cid,
                    ScreeningResult.organization_id == ctx.organization_id,
                )
                .order_by(ScreeningResult.created_at.desc())
            )
        ).scalars().first()

        compared.append(
            {
                "candidate_id": cand.id,
                "full_name": cand.full_name,
                "email": cand.email,
                "total_experience_years": cand.total_experience_years,
                "skills": [s.name for s in cand.skills],
                "educations": [{"degree": e.degree, "institution": e.institution} for e in cand.educations],
                "certifications": [cert.name for cert in cand.certifications],
                "projects": cand.projects,
                "screening": {
                    "overall_score": sr.overall_score if sr else None,
                    "category_scores": sr.category_scores if sr else {},
                    "match_tier": sr.match_tier if sr else None,
                    "recommendation": sr.recommendation if sr else None,
                    "matched_skills": sr.matched_skills if sr else [],
                    "missing_required_skills": sr.missing_required_skills if sr else [],
                    "explanation": sr.explanation if sr else "",
                },
            }
        )
    return {"job_id": job_id, "candidates": compared}


@router.get("/{candidate_id}")
async def get_candidate_detail(
    candidate_id: uuid.UUID,
    ctx: CurrentContext = Depends(require_permission("candidate:read")),
    db: AsyncSession = Depends(get_db),
):
    cand = (
        await db.execute(
            select(Candidate).where(
                Candidate.id == candidate_id,
                Candidate.organization_id == ctx.organization_id,
                Candidate.is_deleted == False,
            )
        )
    ).scalar_one_or_none()
    if not cand:
        raise NotFoundException("Candidate not found")

    apps = (
        await db.execute(
            select(CandidateApplication).where(
                CandidateApplication.candidate_id == cand.id,
                CandidateApplication.organization_id == ctx.organization_id,
            )
        )
    ).scalars().all()

    notes = (
        await db.execute(
            select(RecruiterNote)
            .where(
                RecruiterNote.candidate_id == cand.id,
                RecruiterNote.organization_id == ctx.organization_id,
            )
            .order_by(RecruiterNote.created_at.desc())
        )
    ).scalars().all()

    screenings = (
        await db.execute(
            select(ScreeningResult)
            .where(
                ScreeningResult.candidate_id == cand.id,
                ScreeningResult.organization_id == ctx.organization_id,
            )
            .order_by(ScreeningResult.created_at.desc())
        )
    ).scalars().all()

    return {
        "id": cand.id,
        "full_name": cand.full_name,
        "email": cand.email,
        "phone": cand.phone,
        "location": cand.location,
        "professional_summary": cand.professional_summary,
        "total_experience_years": cand.total_experience_years,
        "current_title": cand.current_title,
        "linkedin_url": cand.linkedin_url,
        "github_url": cand.github_url,
        "portfolio_url": cand.portfolio_url,
        "skills": [{"name": s.name, "category": s.category} for s in cand.skills],
        "experiences": [
            {
                "job_title": e.job_title,
                "company": e.company,
                "start_date": e.start_date,
                "end_date": e.end_date,
                "description": e.description,
            }
            for e in cand.experiences
        ],
        "educations": [
            {"degree": ed.degree, "field_of_study": ed.field_of_study, "institution": ed.institution}
            for ed in cand.educations
        ],
        "certifications": [{"name": c.name, "issuer": c.issuer} for c in cand.certifications],
        "applications": [
            {"id": a.id, "job_id": a.job_id, "resume_id": a.resume_id, "stage": a.stage, "rejection_reason": a.rejection_reason}
            for a in apps
        ],
        "notes": [{"id": n.id, "content": n.content, "created_at": n.created_at} for n in notes],
        "screening_results": [
            {
                "id": s.id,
                "job_id": s.job_id,
                "overall_score": s.overall_score,
                "match_tier": s.match_tier,
                "recommendation": s.recommendation,
                "human_override_recommendation": s.human_override_recommendation,
                "explanation": s.explanation,
                "category_scores": s.category_scores,
                "matched_skills": s.matched_skills,
                "missing_required_skills": s.missing_required_skills,
                "created_at": s.created_at,
            }
            for s in screenings
        ],
    }


@router.put("/{candidate_id}")
async def update_candidate(
    candidate_id: uuid.UUID,
    payload: CandidateUpdateRequest,
    ctx: CurrentContext = Depends(require_permission("candidate:update")),
    db: AsyncSession = Depends(get_db),
):
    cand = (
        await db.execute(
            select(Candidate).where(
                Candidate.id == candidate_id,
                Candidate.organization_id == ctx.organization_id,
                Candidate.is_deleted == False,
            )
        )
    ).scalar_one_or_none()
    if not cand:
        raise NotFoundException("Candidate not found")

    for field, val in payload.model_dump(exclude_unset=True).items():
        setattr(cand, field, val)
    await db.commit()
    return {"id": cand.id, "full_name": cand.full_name, "updated": True}


@router.post("/{candidate_id}/shortlist")
async def shortlist_candidate(
    candidate_id: uuid.UUID,
    payload: ShortlistRequest,
    ctx: CurrentContext = Depends(require_permission("candidate:shortlist")),
    db: AsyncSession = Depends(get_db),
):
    app = (
        await db.execute(
            select(CandidateApplication).where(
                CandidateApplication.candidate_id == candidate_id,
                CandidateApplication.job_id == payload.job_id,
                CandidateApplication.organization_id == ctx.organization_id,
            )
        )
    ).scalar_one_or_none()
    if not app:
        raise NotFoundException("Candidate application not found")

    app.stage = "Shortlisted"
    app.shortlisted_at = datetime.now(timezone.utc)
    db.add(
        ActivityLog(
            organization_id=ctx.organization_id,
            actor_id=ctx.user.id,
            action="candidate.shortlisted",
            resource_type="candidate",
            resource_id=str(candidate_id),
            details={"job_id": str(payload.job_id)},
        )
    )
    await db.commit()
    return {"candidate_id": candidate_id, "job_id": payload.job_id, "stage": app.stage}


@router.post("/{candidate_id}/reject")
async def reject_candidate(
    candidate_id: uuid.UUID,
    payload: RejectRequest,
    ctx: CurrentContext = Depends(require_permission("candidate:reject")),
    db: AsyncSession = Depends(get_db),
):
    app = (
        await db.execute(
            select(CandidateApplication).where(
                CandidateApplication.candidate_id == candidate_id,
                CandidateApplication.job_id == payload.job_id,
                CandidateApplication.organization_id == ctx.organization_id,
            )
        )
    ).scalar_one_or_none()
    if not app:
        raise NotFoundException("Candidate application not found")

    app.stage = "Rejected"
    app.rejection_reason = payload.reason
    app.rejected_by_id = ctx.user.id
    db.add(
        ActivityLog(
            organization_id=ctx.organization_id,
            actor_id=ctx.user.id,
            action="candidate.rejected",
            resource_type="candidate",
            resource_id=str(candidate_id),
            details={"job_id": str(payload.job_id), "reason": payload.reason},
        )
    )
    await db.commit()
    return {"candidate_id": candidate_id, "job_id": payload.job_id, "stage": app.stage}


@router.post("/{candidate_id}/stage")
async def move_candidate_stage(
    candidate_id: uuid.UUID,
    payload: StageMoveRequest,
    ctx: CurrentContext = Depends(require_permission("candidate:update")),
    db: AsyncSession = Depends(get_db),
):
    if payload.stage not in PIPELINE_STAGES:
        raise ValidationException(f"Invalid stage. Must be one of: {', '.join(PIPELINE_STAGES)}")

    app = (
        await db.execute(
            select(CandidateApplication).where(
                CandidateApplication.candidate_id == candidate_id,
                CandidateApplication.job_id == payload.job_id,
                CandidateApplication.organization_id == ctx.organization_id,
            )
        )
    ).scalar_one_or_none()
    if not app:
        raise NotFoundException("Candidate application not found")

    old_stage = app.stage
    app.stage = payload.stage
    db.add(
        ActivityLog(
            organization_id=ctx.organization_id,
            actor_id=ctx.user.id,
            action="candidate.stage_changed",
            resource_type="candidate",
            resource_id=str(candidate_id),
            details={"from": old_stage, "to": payload.stage, "job_id": str(payload.job_id)},
        )
    )
    await db.commit()
    return {"candidate_id": candidate_id, "job_id": payload.job_id, "stage": app.stage}


@router.post("/{candidate_id}/notes", status_code=status.HTTP_201_CREATED)
async def add_recruiter_note(
    candidate_id: uuid.UUID,
    payload: NoteCreateRequest,
    ctx: CurrentContext = Depends(require_permission("candidate:update")),
    db: AsyncSession = Depends(get_db),
):
    note = RecruiterNote(
        organization_id=ctx.organization_id,
        candidate_id=candidate_id,
        job_id=payload.job_id,
        author_id=ctx.user.id,
        content=payload.content,
    )
    db.add(note)
    await db.commit()
    await db.refresh(note)
    return {"id": note.id, "content": note.content, "created_at": note.created_at}


@router.post("/{candidate_id}/interviews", status_code=status.HTTP_201_CREATED)
async def schedule_interview(
    candidate_id: uuid.UUID,
    payload: InterviewCreateRequest,
    ctx: CurrentContext = Depends(require_permission("candidate:update")),
    db: AsyncSession = Depends(get_db),
):
    interview = InterviewRecord(
        organization_id=ctx.organization_id,
        application_id=payload.application_id,
        interviewer_id=ctx.user.id,
        scheduled_at=payload.scheduled_at,
        interview_type=payload.interview_type,
    )
    db.add(interview)
    await db.commit()
    await db.refresh(interview)
    return {"id": interview.id, "status": interview.status, "scheduled_at": interview.scheduled_at}
