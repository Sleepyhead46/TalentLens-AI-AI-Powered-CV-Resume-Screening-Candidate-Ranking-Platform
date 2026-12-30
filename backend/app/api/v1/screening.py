from datetime import datetime, timezone
from typing import List, Optional
import uuid
from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import CurrentContext, require_permission
from app.core.config import settings
from app.core.exceptions import NotFoundException
from app.db.session import get_db
from app.models.candidate import Candidate, Resume
from app.models.job import Job
from app.models.screening import CandidateApplication, ScreeningResult, ScreeningSession
from app.models.system import AIProviderSetting, ActivityLog
from app.schemas.screening import (
    ScreeningOverrideRequest,
    ScreeningResultResponse,
    ScreeningSessionResponse,
    ScreeningStartRequest,
)
from app.services.screening.screener import screen_candidate_for_job

router = APIRouter(prefix="/screening", tags=["AI Screening"])


@router.post("/{job_id}/start", response_model=ScreeningSessionResponse, status_code=status.HTTP_202_ACCEPTED)
async def start_screening(
    job_id: uuid.UUID,
    payload: ScreeningStartRequest,
    ctx: CurrentContext = Depends(require_permission("screening:run")),
    db: AsyncSession = Depends(get_db),
):
    job = (
        await db.execute(
            select(Job).where(
                Job.id == job_id,
                Job.organization_id == ctx.organization_id,
                Job.is_deleted == False,
            )
        )
    ).scalar_one_or_none()
    if not job:
        raise NotFoundException("Job not found")

    ai_cfg = (
        await db.execute(
            select(AIProviderSetting).where(AIProviderSetting.organization_id == ctx.organization_id)
        )
    ).scalar_one_or_none()

    provider_name = ai_cfg.primary_provider if ai_cfg else settings.DEFAULT_LLM_PROVIDER
    model_name = (
        (ai_cfg.pro_model if ai_cfg else settings.GEMINI_PRO_MODEL)
        if payload.use_pro_model
        else (ai_cfg.flash_model if ai_cfg else settings.GEMINI_FLASH_MODEL)
    )

    stmt = select(CandidateApplication).where(
        CandidateApplication.job_id == job.id,
        CandidateApplication.organization_id == ctx.organization_id,
    )
    if payload.candidate_ids:
        stmt = stmt.where(CandidateApplication.candidate_id.in_(payload.candidate_ids))
    apps = (await db.execute(stmt)).scalars().all()

    session = ScreeningSession(
        organization_id=ctx.organization_id,
        job_id=job.id,
        triggered_by_id=ctx.user.id,
        status="pending",
        total_candidates=len(apps),
        ai_provider=provider_name,
        ai_model=model_name,
    )
    db.add(session)
    await db.flush()

    if payload.run_async:
        from app.tasks.screening_tasks import run_screening_session_task

        await db.commit()
        task = run_screening_session_task.delay(str(session.id))
        session.celery_task_id = task.id
        await db.commit()
        await db.refresh(session)
        return session

    # Immediate execution
    session.status = "running"
    processed = 0
    failed = 0
    for app in apps:
        try:
            candidate = (
                await db.execute(select(Candidate).where(Candidate.id == app.candidate_id))
            ).scalar_one()
            resume = (
                await db.execute(
                    select(Resume)
                    .where(Resume.candidate_id == candidate.id, Resume.is_deleted == False)
                    .order_by(Resume.created_at.desc())
                )
            ).scalars().first()
            if not resume:
                failed += 1
                continue

            result, evidences = await screen_candidate_for_job(
                job=job,
                candidate=candidate,
                resume=resume,
                provider_name=provider_name,
                model_name=model_name,
                custom_instructions=ai_cfg.custom_prompt_instructions if ai_cfg else None,
            )
            result.session_id = session.id
            db.add(result)
            await db.flush()
            for ev in evidences:
                ev.screening_result_id = result.id
                db.add(ev)

            if app.stage in ("Applied", "Resume Processing"):
                app.stage = "Screening Completed"
            processed += 1
        except Exception:
            failed += 1

    session.processed_candidates = processed
    session.failed_candidates = failed
    session.status = "completed"
    session.completed_at = datetime.now(timezone.utc)
    db.add(
        ActivityLog(
            organization_id=ctx.organization_id,
            actor_id=ctx.user.id,
            action="screening.completed",
            resource_type="job",
            resource_id=str(job.id),
            details={"processed": processed, "failed": failed},
        )
    )
    await db.commit()
    await db.refresh(session)
    return session


@router.get("/sessions/{session_id}", response_model=ScreeningSessionResponse)
async def get_screening_session(
    session_id: uuid.UUID,
    ctx: CurrentContext = Depends(require_permission("screening:read")),
    db: AsyncSession = Depends(get_db),
):
    session = (
        await db.execute(
            select(ScreeningSession).where(
                ScreeningSession.id == session_id,
                ScreeningSession.organization_id == ctx.organization_id,
            )
        )
    ).scalar_one_or_none()
    if not session:
        raise NotFoundException("Screening session not found")
    return session


@router.get("/{job_id}/results", response_model=List[ScreeningResultResponse])
async def get_screening_results(
    job_id: uuid.UUID,
    min_score: Optional[float] = Query(default=None, ge=0, le=100),
    max_score: Optional[float] = Query(default=None, ge=0, le=100),
    match_tier: Optional[str] = Query(default=None),
    skill: Optional[str] = Query(default=None),
    search: Optional[str] = Query(default=None),
    ctx: CurrentContext = Depends(require_permission("screening:read")),
    db: AsyncSession = Depends(get_db),
):
    stmt = (
        select(ScreeningResult, Candidate)
        .join(Candidate, ScreeningResult.candidate_id == Candidate.id)
        .where(
            ScreeningResult.job_id == job_id,
            ScreeningResult.organization_id == ctx.organization_id,
        )
        .order_by(ScreeningResult.overall_score.desc(), ScreeningResult.created_at.desc())
    )
    if min_score is not None:
        stmt = stmt.where(ScreeningResult.overall_score >= min_score)
    if max_score is not None:
        stmt = stmt.where(ScreeningResult.overall_score <= max_score)
    if match_tier:
        stmt = stmt.where(ScreeningResult.match_tier == match_tier)
    if search:
        stmt = stmt.where(Candidate.full_name.ilike(f"%{search}%"))

    rows = (await db.execute(stmt)).all()

    # Deduplicate to latest result per candidate
    seen_candidates = set()
    output: List[ScreeningResultResponse] = []
    for res, cand in rows:
        if cand.id in seen_candidates:
            continue
        if skill and not any(skill.lower() in s.lower() for s in (res.matched_skills or [])):
            continue
        seen_candidates.add(cand.id)
        item = ScreeningResultResponse.model_validate(res)
        item.candidate_name = cand.full_name
        item.candidate_email = cand.email
        output.append(item)
    return output


@router.get("/{job_id}/results/{candidate_id}", response_model=ScreeningResultResponse)
async def get_candidate_screening_result(
    job_id: uuid.UUID,
    candidate_id: uuid.UUID,
    ctx: CurrentContext = Depends(require_permission("screening:read")),
    db: AsyncSession = Depends(get_db),
):
    row = (
        await db.execute(
            select(ScreeningResult, Candidate)
            .join(Candidate, ScreeningResult.candidate_id == Candidate.id)
            .where(
                ScreeningResult.job_id == job_id,
                ScreeningResult.candidate_id == candidate_id,
                ScreeningResult.organization_id == ctx.organization_id,
            )
            .order_by(ScreeningResult.created_at.desc())
        )
    ).first()
    if not row:
        raise NotFoundException("Screening result not found")
    res, cand = row
    item = ScreeningResultResponse.model_validate(res)
    item.candidate_name = cand.full_name
    item.candidate_email = cand.email
    return item


@router.post("/{job_id}/rerun", response_model=ScreeningSessionResponse, status_code=status.HTTP_202_ACCEPTED)
async def rerun_screening(
    job_id: uuid.UUID,
    payload: ScreeningStartRequest = ScreeningStartRequest(),
    ctx: CurrentContext = Depends(require_permission("screening:run")),
    db: AsyncSession = Depends(get_db),
):
    return await start_screening(job_id=job_id, payload=payload, ctx=ctx, db=db)


@router.post("/results/{result_id}/override", response_model=ScreeningResultResponse)
async def override_screening_recommendation(
    result_id: uuid.UUID,
    payload: ScreeningOverrideRequest,
    ctx: CurrentContext = Depends(require_permission("screening:override")),
    db: AsyncSession = Depends(get_db),
):
    res = (
        await db.execute(
            select(ScreeningResult).where(
                ScreeningResult.id == result_id,
                ScreeningResult.organization_id == ctx.organization_id,
            )
        )
    ).scalar_one_or_none()
    if not res:
        raise NotFoundException("Screening result not found")

    res.human_override_recommendation = payload.recommendation
    res.overridden_by_id = ctx.user.id
    db.add(
        ActivityLog(
            organization_id=ctx.organization_id,
            actor_id=ctx.user.id,
            action="screening.overridden",
            resource_type="screening_result",
            resource_id=str(res.id),
            details={"override": payload.recommendation, "reason": payload.reason},
        )
    )
    await db.commit()
    await db.refresh(res)
    return ScreeningResultResponse.model_validate(res)
