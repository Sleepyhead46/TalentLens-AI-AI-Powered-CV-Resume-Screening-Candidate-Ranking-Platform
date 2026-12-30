from typing import Optional
import uuid
from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import CurrentContext, require_permission
from app.core.exceptions import NotFoundException
from app.db.session import get_db
from app.models.job import DEFAULT_THRESHOLDS, DEFAULT_WEIGHTS, Job, JobRequirement
from app.models.system import ActivityLog
from app.schemas.job import (
    GenerateJobFromPromptRequest,
    GeneratedJobStructure,
    JobCreate,
    JobListResponse,
    JobResponse,
    JobUpdate,
)
from app.services.ai.job_generator import generate_structured_job

router = APIRouter(prefix="/jobs", tags=["Jobs"])


@router.post("/generate-structure", response_model=GeneratedJobStructure)
async def generate_job_structure(
    payload: GenerateJobFromPromptRequest,
    ctx: CurrentContext = Depends(require_permission("job:create")),
):
    return await generate_structured_job(payload.natural_language_description)


@router.post("", response_model=JobResponse, status_code=status.HTTP_201_CREATED)
async def create_job(
    payload: JobCreate,
    ctx: CurrentContext = Depends(require_permission("job:create")),
    db: AsyncSession = Depends(get_db),
):
    job = Job(
        organization_id=ctx.organization_id,
        created_by_id=ctx.user.id,
        title=payload.title,
        department=payload.department,
        employment_type=payload.employment_type,
        seniority_level=payload.seniority_level,
        status=payload.status,
        description=payload.description,
        required_skills=payload.required_skills,
        preferred_skills=payload.preferred_skills,
        technical_requirements=payload.technical_requirements,
        soft_skills=payload.soft_skills,
        education_requirements=payload.education_requirements,
        certifications=payload.certifications,
        custom_criteria=payload.custom_criteria,
        min_experience_years=payload.min_experience_years,
        max_experience_years=payload.max_experience_years,
        salary_min=payload.salary_min,
        salary_max=payload.salary_max,
        salary_currency=payload.salary_currency,
        scoring_weights=payload.scoring_weights or dict(DEFAULT_WEIGHTS),
        score_thresholds=payload.score_thresholds or dict(DEFAULT_THRESHOLDS),
    )
    db.add(job)
    await db.flush()

    for req_item in payload.requirements:
        db.add(
            JobRequirement(
                job_id=job.id,
                category=req_item.category,
                priority=req_item.priority,
                label=req_item.label,
                description=req_item.description,
                weight=req_item.weight,
                is_ai_generated=req_item.is_ai_generated,
            )
        )

    db.add(
        ActivityLog(
            organization_id=ctx.organization_id,
            actor_id=ctx.user.id,
            action="job.created",
            resource_type="job",
            resource_id=str(job.id),
            details={"title": job.title},
        )
    )
    await db.commit()
    await db.refresh(job)
    return job


@router.get("", response_model=JobListResponse)
async def list_jobs(
    status_filter: Optional[str] = Query(default=None, alias="status"),
    search: Optional[str] = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    ctx: CurrentContext = Depends(require_permission("job:read")),
    db: AsyncSession = Depends(get_db),
):
    stmt = select(Job).where(Job.organization_id == ctx.organization_id, Job.is_deleted == False)
    if status_filter:
        stmt = stmt.where(Job.status == status_filter)
    if search:
        stmt = stmt.where(Job.title.ilike(f"%{search}%"))

    total = (
        await db.execute(select(func.count()).select_from(stmt.subquery()))
    ).scalar_one()

    jobs = (
        await db.execute(
            stmt.order_by(Job.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    ).scalars().all()

    return JobListResponse(items=list(jobs), total=total, page=page, page_size=page_size)


@router.get("/{job_id}", response_model=JobResponse)
async def get_job(
    job_id: uuid.UUID,
    ctx: CurrentContext = Depends(require_permission("job:read")),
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
    return job


@router.put("/{job_id}", response_model=JobResponse)
async def update_job(
    job_id: uuid.UUID,
    payload: JobUpdate,
    ctx: CurrentContext = Depends(require_permission("job:update")),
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

    update_data = payload.model_dump(exclude_unset=True, exclude={"requirements"})
    for field, val in update_data.items():
        setattr(job, field, val)

    if payload.requirements is not None:
        for existing_req in list(job.requirements):
            await db.delete(existing_req)
        await db.flush()
        for req_item in payload.requirements:
            db.add(
                JobRequirement(
                    job_id=job.id,
                    category=req_item.category,
                    priority=req_item.priority,
                    label=req_item.label,
                    description=req_item.description,
                    weight=req_item.weight,
                    is_ai_generated=req_item.is_ai_generated,
                )
            )

    db.add(
        ActivityLog(
            organization_id=ctx.organization_id,
            actor_id=ctx.user.id,
            action="job.updated",
            resource_type="job",
            resource_id=str(job.id),
        )
    )
    await db.commit()
    await db.refresh(job)
    return job


@router.delete("/{job_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_job(
    job_id: uuid.UUID,
    ctx: CurrentContext = Depends(require_permission("job:delete")),
    db: AsyncSession = Depends(get_db),
):
    from datetime import datetime, timezone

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

    job.is_deleted = True
    job.deleted_at = datetime.now(timezone.utc)
    await db.commit()
