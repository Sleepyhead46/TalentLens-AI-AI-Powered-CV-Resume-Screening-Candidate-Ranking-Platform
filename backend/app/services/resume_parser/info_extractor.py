import re
from typing import List, Optional
from pydantic import BaseModel, Field


EMAIL_RE = re.compile(r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}")
PHONE_RE = re.compile(r"(?:\+?\d{1,3}[\s.-]?)?(?:\(?\d{3}\)?[\s.-]?)\d{3}[\s.-]?\d{4}")
LINKEDIN_RE = re.compile(r"https?://(?:www\.)?linkedin\.com/in/[a-zA-Z0-9_-]+/?", re.IGNORECASE)
GITHUB_RE = re.compile(r"https?://(?:www\.)?github\.com/[a-zA-Z0-9_-]+/?", re.IGNORECASE)
YEARS_RE = re.compile(r"(\d+(?:\.\d+)?)\+?\s+years?\s+(?:of\s+)?experience", re.IGNORECASE)

COMMON_TECH_SKILLS = [
    "Python", "FastAPI", "Django", "Flask", "JavaScript", "TypeScript", "React", "Next.js",
    "Node.js", "PostgreSQL", "MySQL", "MongoDB", "Redis", "Docker", "Kubernetes", "AWS",
    "GCP", "Azure", "Terraform", "CI/CD", "Git", "GraphQL", "REST", "Celery", "SQLAlchemy",
    "Pandas", "NumPy", "PyTorch", "TensorFlow", "Java", "Spring Boot", "Go", "Rust", "C++",
    "Linux", "Nginx", "Pytest", "Playwright", "Tailwind CSS", "HTML", "CSS",
]

COMMON_SOFT_SKILLS = [
    "Leadership", "Communication", "Teamwork", "Problem Solving", "Agile", "Scrum",
    "Mentoring", "Project Management", "Collaboration", "Critical Thinking",
]


class ExtractedExperienceItem(BaseModel):
    job_title: str
    company: Optional[str] = None
    start_date: Optional[str] = None
    end_date: Optional[str] = None
    is_current: bool = False
    duration_months: Optional[int] = None
    description: Optional[str] = None


class ExtractedEducationItem(BaseModel):
    degree: str
    field_of_study: Optional[str] = None
    institution: Optional[str] = None
    graduation_year: Optional[str] = None


class ExtractedCertificationItem(BaseModel):
    name: str
    issuer: Optional[str] = None
    issue_year: Optional[str] = None


class ExtractedCandidateProfile(BaseModel):
    full_name: str = "Unknown Candidate"
    email: Optional[str] = None
    phone: Optional[str] = None
    location: Optional[str] = None
    professional_summary: Optional[str] = None
    total_experience_years: float = 0.0
    current_title: Optional[str] = None
    linkedin_url: Optional[str] = None
    github_url: Optional[str] = None
    portfolio_url: Optional[str] = None
    technical_skills: List[str] = Field(default_factory=list)
    soft_skills: List[str] = Field(default_factory=list)
    languages: List[str] = Field(default_factory=list)
    projects: List[str] = Field(default_factory=list)
    achievements: List[str] = Field(default_factory=list)
    experiences: List[ExtractedExperienceItem] = Field(default_factory=list)
    educations: List[ExtractedEducationItem] = Field(default_factory=list)
    certifications: List[ExtractedCertificationItem] = Field(default_factory=list)


def extract_deterministic_profile(cleaned_text: str, filename: str = "") -> ExtractedCandidateProfile:
    """Fast, deterministic extraction of contact info, URLs, skills, and baseline experience."""
    if not cleaned_text.strip():
        return ExtractedCandidateProfile(full_name=filename.rsplit(".", 1)[0] or "Unknown Candidate")

    lines = [ln.strip() for ln in cleaned_text.splitlines() if ln.strip()]
    candidate_name = lines[0][:120] if lines else "Unknown Candidate"
    # Avoid using email or phone as name if first line is contact header
    if "@" in candidate_name or len(candidate_name.split()) > 6:
        candidate_name = filename.rsplit(".", 1)[0].replace("_", " ").replace("-", " ").title()

    email_match = EMAIL_RE.search(cleaned_text)
    phone_match = PHONE_RE.search(cleaned_text)
    linkedin_match = LINKEDIN_RE.search(cleaned_text)
    github_match = GITHUB_RE.search(cleaned_text)

    years_matches = [float(m.group(1)) for m in YEARS_RE.finditer(cleaned_text)]
    total_years = max(years_matches) if years_matches else 0.0

    lower_text = cleaned_text.lower()
    tech_skills = [
        s for s in COMMON_TECH_SKILLS
        if re.search(rf"(?<!\w){re.escape(s.lower())}(?!\w)", lower_text)
    ]
    soft_skills = [
        s for s in COMMON_SOFT_SKILLS
        if re.search(rf"(?<!\w){re.escape(s.lower())}(?!\w)", lower_text)
    ]

    summary = " ".join(lines[1:4])[:500] if len(lines) > 1 else None

    return ExtractedCandidateProfile(
        full_name=candidate_name,
        email=email_match.group(0).lower() if email_match else None,
        phone=phone_match.group(0) if phone_match else None,
        professional_summary=summary,
        total_experience_years=total_years,
        linkedin_url=linkedin_match.group(0) if linkedin_match else None,
        github_url=github_match.group(0) if github_match else None,
        technical_skills=tech_skills,
        soft_skills=soft_skills,
    )
