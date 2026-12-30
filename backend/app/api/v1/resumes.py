from pathlib import Path
from typing import List, Optional
import uuid
from fastapi import APIRouter, Depends, File, Form, Query, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import CurrentContext, require_permission
from app.core.exceptions import NotFoundException, ValidationException
from app.db.session import get_db
from app.models.candidate import (
    Candidate,
    CandidateCertification,
    CandidateEducation,
    CandidateExperience,
    CandidateSkill,
    Resume,
)
from app.models.screening import CandidateApplication
from app.models.system import ActivityLog
from app.schemas.resume import BulkResumeUploadResponse, ResumeResponse, ResumeUploadResponse
from app.services.resume_parser.extractor import extract_resume_text
from app.services.resume_parser.info_extractor import extract_deterministic_profile
from app.services.resume_parser.storage import save_resume_file, validate_and_hash_upload

router = APIRouter(prefix="/resumes", tags=["Resumes"])


async def _process_single_upload(
    db: AsyncSession,
    ctx: CurrentContext,
    file: UploadFile,
    job_id: Optional[uuid.UUID] = None,
) -> ResumeUploadResponse:
    content = await file.read()
    file_type, file_hash = validate_and_hash_upload(file.filename or "", content)

    # Duplicate detection within organization
    existing_resume = (
        await db.execute(
            select(Resume).where(
                Resume.organization_id == ctx.organization_id,
                Resume.file_hash == file_hash,
                Resume.is_deleted == False,
            )
        )
    ).scalar_one_or_none()

    if existing_resume:
        if job_id and existing_resume.candidate_id:
            existing_app = (
                await db.execute(
                    select(CandidateApplication).where(
                        CandidateApplication.job_id == job_id,
                        CandidateApplication.candidate_id == existing_resume.candidate_id,
                    )
                )
            ).scalar_one_or_none()
            if not existing_app:
                db.add(
                    CandidateApplication(
                        organization_id=ctx.organization_id,
                        job_id=job_id,
                        candidate_id=existing_resume.candidate_id,
                        resume_id=existing_resume.id,
                        stage="Applied",
                    )
                )
                await db.commit()
        return ResumeUploadResponse(
            resume=ResumeResponse.model_validate(existing_resume),
            is_duplicate=True,
            candidate_id=existing_resume.candidate_id,
            message="Duplicate resume detected; linked existing record.",
        )

    stored_path = save_resume_file(ctx.organization_id, file_type, content)
    resume = Resume(
        organization_id=ctx.organization_id,
        uploaded_by_id=ctx.user.id,
        original_filename=file.filename or f"resume.{file_type}",
        stored_path=stored_path,
        file_type=file_type,
        file_size_bytes=len(content),
        file_hash=file_hash,
        processing_status="parsing",
    )
    db.add(resume)
    await db.flush()

    try:
        raw_text, cleaned_text, method = extract_resume_text(stored_path, file_type)
        profile = extract_deterministic_profile(cleaned_text, resume.original_filename)

        resume.raw_text = raw_text
        resume.cleaned_text = cleaned_text
        resume.extraction_method = method
        resume.parsed_data = profile.model_dump()
        resume.processing_status = "parsed" if cleaned_text else "failed"
        if not cleaned_text:
            resume.error_message = "No extractable text found in document"

        # Create or link candidate
        candidate = None
        if profile.email:
            candidate = (
                await db.execute(
                    select(Candidate).where(
                        Candidate.organization_id == ctx.organization_id,
                        Candidate.email == profile.email,
                        Candidate.is_deleted == False,
                    )
                )
            ).scalar_one_or_none()

        if not candidate:
            candidate = Candidate(
                organization_id=ctx.organization_id,
                full_name=profile.full_name,
                email=profile.email,
                phone=profile.phone,
                location=profile.location,
                professional_summary=profile.professional_summary,
                total_experience_years=profile.total_experience_years,
                current_title=profile.current_title,
                linkedin_url=profile.linkedin_url,
                github_url=profile.github_url,
                portfolio_url=profile.portfolio_url,
                languages=profile.languages,
                projects=profile.projects,
                achievements=profile.achievements,
            )
            db.add(candidate)
            await db.flush()

            for s in profile.technical_skills:
                db.add(CandidateSkill(candidate_id=candidate.id, name=s, category="technical"))
            for s in profile.soft_skills:
                db.add(CandidateSkill(candidate_id=candidate.id, name=s, category="soft"))
            for exp in profile.experiences:
                db.add(CandidateExperience(candidate_id=candidate.id, **exp.model_dump()))
            for edu in profile.educations:
                db.add(CandidateEducation(candidate_id=candidate.id, **edu.model_dump()))
            for cert in profile.certifications:
                db.add(CandidateCertification(candidate_id=candidate.id, **cert.model_dump()))

        resume.candidate_id = candidate.id

        if job_id:
            existing_app = (
                await db.execute(
                    select(CandidateApplication).where(
                        CandidateApplication.job_id == job_id,
                        CandidateApplication.candidate_id == candidate.id,
                    )
                )
            ).scalar_one_or_none()
            if not existing_app:
                db.add(
                    CandidateApplication(
                        organization_id=ctx.organization_id,
                        job_id=job_id,
                        candidate_id=candidate.id,
                        resume_id=resume.id,
                        stage="Applied",
                    )
                )

    except Exception as exc:
        resume.processing_status = "failed"
        resume.error_message = str(exc)

    db.add(
        ActivityLog(
            organization_id=ctx.organization_id,
            actor_id=ctx.user.id,
            action="resume.uploaded",
            resource_type="resume",
            resource_id=str(resume.id),
            details={"filename": resume.original_filename, "status": resume.processing_status},
        )
    )
    await db.commit()
    await db.refresh(resume)

    return ResumeUploadResponse(
        resume=ResumeResponse.model_validate(resume),
        is_duplicate=False,
        candidate_id=resume.candidate_id,
        message="Resume uploaded and parsed successfully"
        if resume.processing_status == "parsed"
        else f"Resume uploaded with status: {resume.processing_status}",
    )


@router.post("/upload", response_model=ResumeUploadResponse, status_code=status.HTTP_201_CREATED)
async def upload_resume(
    file: UploadFile = File(...),
    job_id: Optional[uuid.UUID] = Form(default=None),
    ctx: CurrentContext = Depends(require_permission("resume:upload")),
    db: AsyncSession = Depends(get_db),
):
    return await _process_single_upload(db, ctx, file, job_id=job_id)


@router.post("/bulk-upload", response_model=BulkResumeUploadResponse, status_code=status.HTTP_201_CREATED)
async def bulk_upload_resumes(
    files: List[UploadFile] = File(...),
    job_id: Optional[uuid.UUID] = Form(default=None),
    ctx: CurrentContext = Depends(require_permission("resume:upload")),
    db: AsyncSession = Depends(get_db),
):
    uploaded: List[ResumeUploadResponse] = []
    failed: List[dict] = []
    for f in files:
        try:
            res = await _process_single_upload(db, ctx, f, job_id=job_id)
            uploaded.append(res)
        except ValidationException as exc:
            failed.append({"filename": f.filename or "unknown", "error": exc.detail})
        except Exception as exc:
            failed.append({"filename": f.filename or "unknown", "error": str(exc)})
    return BulkResumeUploadResponse(
        uploaded=uploaded,
        failed=failed,
        total_uploaded=len(uploaded),
        total_failed=len(failed),
    )


@router.get("", response_model=List[ResumeResponse])
async def list_resumes(
    status_filter: Optional[str] = Query(default=None, alias="status"),
    limit: int = Query(default=50, ge=1, le=200),
    ctx: CurrentContext = Depends(require_permission("resume:read")),
    db: AsyncSession = Depends(get_db),
):
    stmt = select(Resume).where(Resume.organization_id == ctx.organization_id, Resume.is_deleted == False)
    if status_filter:
        stmt = stmt.where(Resume.processing_status == status_filter)
    resumes = (await db.execute(stmt.order_by(Resume.created_at.desc()).limit(limit))).scalars().all()
    return resumes


@router.get("/{resume_id}", response_model=ResumeResponse)
async def get_resume(
    resume_id: uuid.UUID,
    ctx: CurrentContext = Depends(require_permission("resume:read")),
    db: AsyncSession = Depends(get_db),
):
    resume = (
        await db.execute(
            select(Resume).where(
                Resume.id == resume_id,
                Resume.organization_id == ctx.organization_id,
                Resume.is_deleted == False,
            )
        )
    ).scalar_one_or_none()
    if not resume:
        raise NotFoundException("Resume not found")
    return resume


@router.get("/{resume_id}/status")
async def get_resume_status(
    resume_id: uuid.UUID,
    ctx: CurrentContext = Depends(require_permission("resume:read")),
    db: AsyncSession = Depends(get_db),
):
    resume = (
        await db.execute(
            select(Resume).where(
                Resume.id == resume_id,
                Resume.organization_id == ctx.organization_id,
                Resume.is_deleted == False,
            )
        )
    ).scalar_one_or_none()
    if not resume:
        raise NotFoundException("Resume not found")
    return {
        "id": resume.id,
        "processing_status": resume.processing_status,
        "extraction_method": resume.extraction_method,
        "candidate_id": resume.candidate_id,
        "error_message": resume.error_message,
    }


@router.get("/{resume_id}/text")
async def get_resume_text(
    resume_id: uuid.UUID,
    ctx: CurrentContext = Depends(require_permission("resume:read")),
    db: AsyncSession = Depends(get_db),
):
    resume = (
        await db.execute(
            select(Resume).where(
                Resume.id == resume_id,
                Resume.organization_id == ctx.organization_id,
                Resume.is_deleted == False,
            )
        )
    ).scalar_one_or_none()
    if not resume:
        raise NotFoundException("Resume not found")
    return {
        "id": resume.id,
        "original_filename": resume.original_filename,
        "cleaned_text": resume.cleaned_text or "",
    }


@router.get("/{resume_id}/file")
async def download_resume_file(
    resume_id: uuid.UUID,
    ctx: CurrentContext = Depends(require_permission("resume:read")),
    db: AsyncSession = Depends(get_db),
):
    resume = (
        await db.execute(
            select(Resume).where(
                Resume.id == resume_id,
                Resume.organization_id == ctx.organization_id,
                Resume.is_deleted == False,
            )
        )
    ).scalar_one_or_none()
    if not resume or not Path(resume.stored_path).exists():
        raise NotFoundException("Resume file not found")

    media_type = (
        "application/pdf"
        if resume.file_type == "pdf"
        else "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    )
    return FileResponse(
        path=resume.stored_path,
        media_type=media_type,
        filename=resume.original_filename,
        content_disposition_type="inline",
    )
