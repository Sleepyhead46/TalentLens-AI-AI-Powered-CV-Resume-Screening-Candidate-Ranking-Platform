import csv
import io
from typing import Dict
import uuid
from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import CurrentContext, require_permission
from app.core.exceptions import NotFoundException
from app.db.session import get_db
from app.models.candidate import Candidate, Resume
from app.models.job import Job
from app.models.screening import CandidateApplication, PIPELINE_STAGES, ScreeningResult
from app.models.system import ActivityLog

router = APIRouter(prefix="/analytics", tags=["Analytics & Reporting"])


@router.get("/dashboard")
async def get_dashboard_analytics(
    ctx: CurrentContext = Depends(require_permission("analytics:read")),
    db: AsyncSession = Depends(get_db),
):
    org_id = ctx.organization_id
    total_jobs = (
        await db.execute(select(func.count(Job.id)).where(Job.organization_id == org_id, Job.is_deleted == False))
    ).scalar_one()
    total_applicants = (
        await db.execute(select(func.count(Candidate.id)).where(Candidate.organization_id == org_id, Candidate.is_deleted == False))
    ).scalar_one()
    resumes_processed = (
        await db.execute(
            select(func.count(Resume.id)).where(
                Resume.organization_id == org_id, Resume.processing_status == "parsed", Resume.is_deleted == False
            )
        )
    ).scalar_one()
    shortlisted = (
        await db.execute(
            select(func.count(CandidateApplication.id)).where(
                CandidateApplication.organization_id == org_id, CandidateApplication.stage == "Shortlisted"
            )
        )
    ).scalar_one()
    avg_score = (
        await db.execute(
            select(func.avg(ScreeningResult.overall_score)).where(ScreeningResult.organization_id == org_id)
        )
    ).scalar_one()

    recent_activities = (
        await db.execute(
            select(ActivityLog)
            .where(ActivityLog.organization_id == org_id)
            .order_by(ActivityLog.created_at.desc())
            .limit(10)
        )
    ).scalars().all()

    return {
        "total_jobs": total_jobs,
        "total_applicants": total_applicants,
        "resumes_processed": resumes_processed,
        "candidates_shortlisted": shortlisted,
        "average_match_score": round(float(avg_score or 0.0), 1),
        "recent_activities": [
            {"id": a.id, "action": a.action, "resource_type": a.resource_type, "created_at": a.created_at}
            for a in recent_activities
        ],
    }


@router.get("/jobs/{job_id}")
async def get_job_analytics(
    job_id: uuid.UUID,
    ctx: CurrentContext = Depends(require_permission("analytics:read")),
    db: AsyncSession = Depends(get_db),
):
    job = (
        await db.execute(select(Job).where(Job.id == job_id, Job.organization_id == ctx.organization_id))
    ).scalar_one_or_none()
    if not job:
        raise NotFoundException("Job not found")

    results = (
        await db.execute(
            select(ScreeningResult).where(
                ScreeningResult.job_id == job_id, ScreeningResult.organization_id == ctx.organization_id
            )
        )
    ).scalars().all()

    tier_counts: Dict[str, int] = {
        "Excellent Match": 0,
        "Strong Match": 0,
        "Moderate Match": 0,
        "Requires Review": 0,
    }
    missing_skill_counts: Dict[str, int] = {}
    for r in results:
        tier_counts[r.match_tier] = tier_counts.get(r.match_tier, 0) + 1
        for ms in r.missing_required_skills or []:
            missing_skill_counts[ms] = missing_skill_counts.get(ms, 0) + 1

    avg = sum(r.overall_score for r in results) / len(results) if results else 0.0
    return {
        "job_id": job.id,
        "job_title": job.title,
        "total_screened": len(results),
        "average_score": round(avg, 1),
        "tier_distribution": tier_counts,
        "top_skill_gaps": sorted(
            [{"skill": k, "count": v} for k, v in missing_skill_counts.items()],
            key=lambda x: x["count"],
            reverse=True,
        )[:10],
    }


@router.get("/recruitment-funnel")
async def get_recruitment_funnel(
    ctx: CurrentContext = Depends(require_permission("analytics:read")),
    db: AsyncSession = Depends(get_db),
):
    rows = (
        await db.execute(
            select(CandidateApplication.stage, func.count(CandidateApplication.id))
            .where(CandidateApplication.organization_id == ctx.organization_id)
            .group_by(CandidateApplication.stage)
        )
    ).all()
    counts = {stage: count for stage, count in rows}
    return [{"stage": stage, "count": counts.get(stage, 0)} for stage in PIPELINE_STAGES]


@router.get("/export/{job_id}/csv")
async def export_job_screening_csv(
    job_id: uuid.UUID,
    ctx: CurrentContext = Depends(require_permission("analytics:read")),
    db: AsyncSession = Depends(get_db),
):
    rows = (
        await db.execute(
            select(ScreeningResult, Candidate)
            .join(Candidate, ScreeningResult.candidate_id == Candidate.id)
            .where(
                ScreeningResult.job_id == job_id,
                ScreeningResult.organization_id == ctx.organization_id,
            )
            .order_by(ScreeningResult.overall_score.desc())
        )
    ).all()

    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(
        ["Candidate Name", "Email", "Overall Score", "Match Tier", "Recommendation", "Matched Skills", "Missing Skills"]
    )
    for res, cand in rows:
        writer.writerow(
            [
                cand.full_name,
                cand.email or "",
                res.overall_score,
                res.match_tier,
                res.human_override_recommendation or res.recommendation,
                ", ".join(res.matched_skills or []),
                ", ".join(res.missing_required_skills or []),
            ]
        )
    buf.seek(0)
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename=screening_{job_id}.csv"},
    )


@router.get("/export/{job_id}/pdf")
async def export_job_screening_pdf(
    job_id: uuid.UUID,
    ctx: CurrentContext = Depends(require_permission("analytics:read")),
    db: AsyncSession = Depends(get_db),
):
    job = (
        await db.execute(select(Job).where(Job.id == job_id, Job.organization_id == ctx.organization_id))
    ).scalar_one_or_none()
    if not job:
        raise NotFoundException("Job not found")

    rows = (
        await db.execute(
            select(ScreeningResult, Candidate)
            .join(Candidate, ScreeningResult.candidate_id == Candidate.id)
            .where(
                ScreeningResult.job_id == job_id,
                ScreeningResult.organization_id == ctx.organization_id,
            )
            .order_by(ScreeningResult.overall_score.desc())
        )
    ).all()

    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=letter)
    width, height = letter
    y = height - 50

    c.setFont("Helvetica-Bold", 16)
    c.drawString(50, y, f"Candidate Screening Report: {job.title}")
    y -= 30

    c.setFont("Helvetica", 10)
    for res, cand in rows[:25]:
        if y < 80:
            c.showPage()
            y = height - 50
        c.drawString(
            50,
            y,
            f"{cand.full_name} | Score: {res.overall_score} | {res.match_tier} | Rec: {res.human_override_recommendation or res.recommendation}",
        )
        y -= 18

    c.save()
    buf.seek(0)
    return StreamingResponse(
        buf,
        media_type="application/pdf",
        headers={"Content-Disposition": f"attachment; filename=screening_{job_id}.pdf"},
    )
