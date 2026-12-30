import asyncio
from datetime import datetime, timezone
import uuid
from sqlalchemy import select

from app.db.session import AsyncSessionLocal
from app.models.candidate import Candidate, Resume
from app.models.job import Job
from app.models.screening import CandidateApplication, ScreeningSession
from app.models.system import AIProviderSetting
from app.services.screening.screener import screen_candidate_for_job
from app.tasks.celery_app import celery_app


async def _run_screening_session_async(session_id: str) -> dict:
    sid = uuid.UUID(session_id)
    async with AsyncSessionLocal() as db:
        session = (
            await db.execute(select(ScreeningSession).where(ScreeningSession.id == sid))
        ).scalar_one_or_none()
        if not session:
            return {"status": "not_found"}

        session.status = "running"
        await db.commit()

        job = (await db.execute(select(Job).where(Job.id == session.job_id))).scalar_one()
        ai_cfg = (
            await db.execute(
                select(AIProviderSetting).where(
                    AIProviderSetting.organization_id == session.organization_id
                )
            )
        ).scalar_one_or_none()

        apps = (
            await db.execute(
                select(CandidateApplication).where(
                    CandidateApplication.job_id == job.id,
                    CandidateApplication.organization_id == session.organization_id,
                )
            )
        ).scalars().all()

        session.total_candidates = len(apps)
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
                    provider_name=ai_cfg.primary_provider if ai_cfg else session.ai_provider,
                    model_name=session.ai_model,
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
        await db.commit()
        return {"status": "completed", "processed": processed, "failed": failed}


@celery_app.task(bind=True, max_retries=3, default_retry_delay=10)
def run_screening_session_task(self, session_id: str):
    try:
        return asyncio.run(_run_screening_session_async(session_id))
    except Exception as exc:
        raise self.retry(exc=exc)
