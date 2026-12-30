from app.core.config import settings
from app.core.logging import get_logger
from app.schemas.job import GeneratedJobStructure, JobRequirementItem
from app.services.ai.factory import get_llm_provider

logger = get_logger(__name__)

JOB_GENERATION_SYSTEM_PROMPT = """You are an expert HR Architect and Technical Recruiter.
Extract structured, unbiased, actionable job requirements from the provided natural-language job description.
Classify each requirement into:
- category: technical_skill, soft_skill, experience, education, certification, or responsibility
- priority: mandatory, preferred, or optional
Never include protected characteristics (age, gender, race, nationality, etc.)."""


async def generate_structured_job(description: str, provider_name: str = "gemini") -> GeneratedJobStructure:
    """Use LLM to extract structured job fields & classified requirements from natural language."""
    if not settings.GEMINI_API_KEY and provider_name == "gemini":
        # Deterministic fallback when no API key is configured in local dev
        return _deterministic_job_fallback(description)

    try:
        provider = get_llm_provider(provider_name)
        resp = await provider.generate_structured(
            prompt=f"Analyze this job description and extract structured requirements:\n\n{description}",
            response_schema=GeneratedJobStructure,
            system_instruction=JOB_GENERATION_SYSTEM_PROMPT,
            temperature=0.1,
        )
        if resp.parsed:
            for req in resp.parsed.requirements:
                req.is_ai_generated = True
            return resp.parsed
    except Exception as exc:
        logger.warning("llm_job_generation_failed_using_fallback", error=str(exc))

    return _deterministic_job_fallback(description)


def _deterministic_job_fallback(description: str) -> GeneratedJobStructure:
    lines = [ln.strip("-•* \t") for ln in description.splitlines() if ln.strip()]
    title = lines[0][:120] if lines else "Software Engineer"
    known_skills = [
        "Python", "FastAPI", "Django", "React", "TypeScript", "JavaScript",
        "PostgreSQL", "Redis", "Docker", "Kubernetes", "AWS", "GCP", "Azure",
        "SQL", "Git", "CI/CD", "Celery", "Node.js", "Java", "Go",
    ]
    found_skills = [s for s in known_skills if s.lower() in description.lower()]
    reqs = [
        JobRequirementItem(
            category="technical_skill",
            priority="mandatory",
            label=skill,
            is_ai_generated=False,
        )
        for skill in found_skills
    ]
    return GeneratedJobStructure(
        title=title,
        required_skills=found_skills[:6],
        preferred_skills=found_skills[6:],
        technical_requirements=found_skills,
        requirements=reqs,
    )
