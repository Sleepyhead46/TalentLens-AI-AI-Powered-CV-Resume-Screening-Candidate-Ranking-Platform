import asyncio
from sqlalchemy import select
from app.db.session import AsyncSessionLocal
from app.models.auth import Organization, OrganizationMember
from app.models.job import DEFAULT_THRESHOLDS, DEFAULT_WEIGHTS, Job, JobRequirement

SAMPLE_JOBS = [
    {
        "title": "Senior Python Backend Engineer",
        "department": "Engineering",
        "location": "Remote",
        "employment_type": "full_time",
        "seniority_level": "senior",
        "min_experience_years": 4.0,
        "max_experience_years": 10.0,
        "salary_min": 130000,
        "salary_max": 175000,
        "description": (
            "We are looking for a Senior Python Backend Engineer to design, build, and scale "
            "high-throughput FastAPI microservices backed by PostgreSQL, Redis, and Celery. "
            "You will own API architecture, database performance, and CI/CD pipelines."
        ),
        "required_skills": ["Python", "FastAPI", "PostgreSQL", "Docker", "REST"],
        "preferred_skills": ["Redis", "Celery", "Kubernetes", "AWS"],
        "education_requirements": ["Bachelor's degree in Computer Science or equivalent experience"],
        "certifications": [],
        "requirements": [
            ("technical_skill", "mandatory", "Python & FastAPI"),
            ("technical_skill", "mandatory", "PostgreSQL & SQLAlchemy"),
            ("technical_skill", "mandatory", "Docker"),
            ("technical_skill", "preferred", "Redis & Celery"),
            ("experience", "mandatory", "4+ years backend engineering"),
        ],
    },
    {
        "title": "Frontend React TypeScript Engineer",
        "department": "Product Engineering",
        "location": "Hybrid - New York",
        "employment_type": "full_time",
        "seniority_level": "mid",
        "min_experience_years": 3.0,
        "max_experience_years": 7.0,
        "salary_min": 115000,
        "salary_max": 150000,
        "description": (
            "Join our product engineering team to build modern, accessible SaaS dashboards "
            "using React, TypeScript, Tailwind CSS, and TanStack Query."
        ),
        "required_skills": ["React", "TypeScript", "Tailwind CSS", "JavaScript", "HTML", "CSS"],
        "preferred_skills": ["TanStack Query", "Vitest", "Playwright", "Next.js"],
        "education_requirements": ["Bachelor's degree in Software Engineering or related field"],
        "certifications": [],
        "requirements": [
            ("technical_skill", "mandatory", "React & TypeScript"),
            ("technical_skill", "mandatory", "Tailwind CSS"),
            ("technical_skill", "preferred", "Playwright & Vitest"),
            ("experience", "mandatory", "3+ years frontend development"),
        ],
    },
    {
        "title": "AI / LLM Solutions Engineer",
        "department": "AI & Data",
        "location": "Remote",
        "employment_type": "full_time",
        "seniority_level": "senior",
        "min_experience_years": 3.0,
        "max_experience_years": 8.0,
        "salary_min": 145000,
        "salary_max": 195000,
        "description": (
            "Build production LLM-powered workflows using Google Gemini API, structured JSON outputs, "
            "RAG pipelines, prompt-injection defenses, and automated evaluation suites."
        ),
        "required_skills": ["Python", "Gemini API", "REST", "PostgreSQL", "Docker"],
        "preferred_skills": ["FastAPI", "LangChain", "Pytest", "GCP"],
        "education_requirements": ["Bachelor's or Master's in Computer Science, AI, or related field"],
        "certifications": [],
        "requirements": [
            ("technical_skill", "mandatory", "Python & LLM APIs (Gemini/OpenAI)"),
            ("technical_skill", "mandatory", "Structured JSON & Prompt Engineering"),
            ("experience", "mandatory", "3+ years building production AI/ML systems"),
        ],
    },
    {
        "title": "DevOps & Cloud Infrastructure Engineer",
        "department": "Platform",
        "location": "Remote",
        "employment_type": "full_time",
        "seniority_level": "senior",
        "min_experience_years": 4.0,
        "max_experience_years": 9.0,
        "salary_min": 135000,
        "salary_max": 180000,
        "description": (
            "Manage containerized production workloads with Docker, Kubernetes, Terraform, Nginx, "
            "and GitHub Actions CI/CD across AWS and GCP."
        ),
        "required_skills": ["Docker", "Kubernetes", "Terraform", "CI/CD", "Linux", "Nginx"],
        "preferred_skills": ["AWS", "GCP", "Python", "PostgreSQL"],
        "education_requirements": ["Bachelor's degree in Computer Science or equivalent"],
        "certifications": ["AWS Certified Solutions Architect", "CKA"],
        "requirements": [
            ("technical_skill", "mandatory", "Docker & Kubernetes"),
            ("technical_skill", "mandatory", "Terraform & CI/CD"),
            ("certification", "preferred", "AWS Solutions Architect or CKA"),
        ],
    },
    {
        "title": "Data Engineer (Python & SQL)",
        "department": "AI & Data",
        "location": "Hybrid - San Francisco",
        "employment_type": "full_time",
        "seniority_level": "mid",
        "min_experience_years": 2.5,
        "max_experience_years": 6.0,
        "salary_min": 120000,
        "salary_max": 155000,
        "description": (
            "Design and maintain scalable ETL/ELT pipelines using Python, SQL, PostgreSQL, "
            "and cloud data warehouses to power analytics and ML."
        ),
        "required_skills": ["Python", "SQL", "PostgreSQL", "Git"],
        "preferred_skills": ["Docker", "Pandas", "GCP", "AWS"],
        "education_requirements": ["Bachelor's degree in Data Science, CS, or Statistics"],
        "certifications": [],
        "requirements": [
            ("technical_skill", "mandatory", "Python & Advanced SQL"),
            ("technical_skill", "mandatory", "PostgreSQL & Data Modeling"),
            ("experience", "mandatory", "2.5+ years data engineering"),
        ],
    },
    {
        "title": "Full-Stack Software Engineer",
        "department": "Engineering",
        "location": "Remote",
        "employment_type": "full_time",
        "seniority_level": "mid",
        "min_experience_years": 3.0,
        "max_experience_years": 7.0,
        "salary_min": 120000,
        "salary_max": 160000,
        "description": (
            "Work across the entire stack with React, TypeScript, Python, FastAPI, and PostgreSQL "
            "to deliver customer-facing features end to end."
        ),
        "required_skills": ["React", "TypeScript", "Python", "FastAPI", "PostgreSQL"],
        "preferred_skills": ["Docker", "Redis", "Tailwind CSS", "Git"],
        "education_requirements": ["Bachelor's degree in Computer Science or equivalent"],
        "certifications": [],
        "requirements": [
            ("technical_skill", "mandatory", "React & TypeScript"),
            ("technical_skill", "mandatory", "Python & FastAPI"),
            ("technical_skill", "mandatory", "PostgreSQL"),
        ],
    },
    {
        "title": "Junior Python Developer",
        "department": "Engineering",
        "location": "Remote",
        "employment_type": "full_time",
        "seniority_level": "junior",
        "min_experience_years": 0.5,
        "max_experience_years": 2.0,
        "salary_min": 65000,
        "salary_max": 85000,
        "description": (
            "Entry-level Python Developer to assist in building REST APIs, writing unit tests, "
            "and maintaining SQL databases alongside senior engineers."
        ),
        "required_skills": ["Python", "Git", "SQL", "REST"],
        "preferred_skills": ["FastAPI", "Flask", "Pytest", "Docker"],
        "education_requirements": ["Bachelor's degree in Computer Science or coding bootcamp"],
        "certifications": [],
        "requirements": [
            ("technical_skill", "mandatory", "Python fundamentals"),
            ("technical_skill", "mandatory", "Git & SQL"),
            ("experience", "mandatory", "0.5-2 years Python or internship experience"),
        ],
    },
    {
        "title": "Junior Frontend React Developer",
        "department": "Product Engineering",
        "location": "Hybrid - Austin",
        "employment_type": "full_time",
        "seniority_level": "junior",
        "min_experience_years": 1.0,
        "max_experience_years": 2.5,
        "salary_min": 68000,
        "salary_max": 88000,
        "description": (
            "Build responsive UI components with React, JavaScript/TypeScript, and Tailwind CSS "
            "under mentorship from senior frontend engineers."
        ),
        "required_skills": ["React", "JavaScript", "HTML", "CSS", "Git"],
        "preferred_skills": ["TypeScript", "Tailwind CSS", "Vite"],
        "education_requirements": ["Bachelor's degree or equivalent portfolio"],
        "certifications": [],
        "requirements": [
            ("technical_skill", "mandatory", "React & JavaScript"),
            ("technical_skill", "mandatory", "HTML & CSS"),
            ("experience", "mandatory", "1+ year frontend experience"),
        ],
    },
    {
        "title": "Junior QA Automation Engineer",
        "department": "Quality Assurance",
        "location": "Remote",
        "employment_type": "full_time",
        "seniority_level": "junior",
        "min_experience_years": 1.0,
        "max_experience_years": 2.5,
        "salary_min": 60000,
        "salary_max": 80000,
        "description": (
            "Write automated end-to-end and API tests using Playwright, Cypress, and Pytest, "
            "and collaborate with developers to catch regressions early."
        ),
        "required_skills": ["Playwright", "JavaScript", "Git", "REST"],
        "preferred_skills": ["Python", "Pytest", "CI/CD", "TypeScript"],
        "education_requirements": ["Bachelor's degree in CS or related field"],
        "certifications": ["ISTQB Foundation Level"],
        "requirements": [
            ("technical_skill", "mandatory", "Playwright or Cypress E2E testing"),
            ("technical_skill", "mandatory", "API testing"),
            ("experience", "mandatory", "1+ year QA automation"),
        ],
    },
    {
        "title": "Mid-Level Node.js Backend Engineer",
        "department": "Engineering",
        "location": "Remote",
        "employment_type": "full_time",
        "seniority_level": "mid",
        "min_experience_years": 2.5,
        "max_experience_years": 5.0,
        "salary_min": 105000,
        "salary_max": 135000,
        "description": (
            "Develop scalable backend services in Node.js and TypeScript with PostgreSQL and Redis, "
            "supporting high-volume SaaS integrations."
        ),
        "required_skills": ["Node.js", "TypeScript", "PostgreSQL", "REST", "Docker"],
        "preferred_skills": ["Redis", "GraphQL", "AWS", "CI/CD"],
        "education_requirements": ["Bachelor's degree in Computer Science"],
        "certifications": [],
        "requirements": [
            ("technical_skill", "mandatory", "Node.js & TypeScript"),
            ("technical_skill", "mandatory", "PostgreSQL"),
            ("experience", "mandatory", "2.5+ years backend engineering"),
        ],
    },
    {
        "title": "Mid-Level Mobile Engineer (React Native)",
        "department": "Mobile",
        "location": "Hybrid - London",
        "employment_type": "full_time",
        "seniority_level": "mid",
        "min_experience_years": 3.0,
        "max_experience_years": 6.0,
        "salary_min": 110000,
        "salary_max": 145000,
        "description": (
            "Build cross-platform iOS and Android apps with React Native and TypeScript, "
            "integrating REST/GraphQL APIs and offline-first storage."
        ),
        "required_skills": ["React", "TypeScript", "JavaScript", "REST", "Git"],
        "preferred_skills": ["GraphQL", "CI/CD", "Redux"],
        "education_requirements": ["Bachelor's degree in Computer Science or equivalent"],
        "certifications": [],
        "requirements": [
            ("technical_skill", "mandatory", "React Native & TypeScript"),
            ("experience", "mandatory", "3+ years mobile development"),
        ],
    },
    {
        "title": "Senior Machine Learning Engineer",
        "department": "AI & Data",
        "location": "Remote",
        "employment_type": "full_time",
        "seniority_level": "senior",
        "min_experience_years": 5.0,
        "max_experience_years": 12.0,
        "salary_min": 160000,
        "salary_max": 220000,
        "description": (
            "Architect and deploy production ML and NLP models using PyTorch, Python, Docker, and Kubernetes, "
            "with automated model evaluation and monitoring."
        ),
        "required_skills": ["Python", "PyTorch", "Docker", "Kubernetes", "SQL"],
        "preferred_skills": ["TensorFlow", "AWS", "GCP", "FastAPI"],
        "education_requirements": ["Master's or PhD in Machine Learning, CS, or Statistics"],
        "certifications": [],
        "requirements": [
            ("technical_skill", "mandatory", "Python & PyTorch"),
            ("technical_skill", "mandatory", "Docker & Kubernetes"),
            ("experience", "mandatory", "5+ years production ML"),
        ],
    },
    {
        "title": "Senior Security & Cloud Compliance Engineer",
        "department": "Security",
        "location": "Remote",
        "employment_type": "full_time",
        "seniority_level": "senior",
        "min_experience_years": 5.0,
        "max_experience_years": 10.0,
        "salary_min": 150000,
        "salary_max": 195000,
        "description": (
            "Lead application security, RBAC/IAM audits, cloud posture hardening across AWS/GCP, "
            "and SOC2/ISO27001 compliance automation."
        ),
        "required_skills": ["AWS", "Linux", "Docker", "Kubernetes", "Terraform", "Python"],
        "preferred_skills": ["GCP", "CI/CD", "Nginx"],
        "education_requirements": ["Bachelor's degree in Cybersecurity or Computer Science"],
        "certifications": ["CISSP", "AWS Certified Security - Specialty"],
        "requirements": [
            ("technical_skill", "mandatory", "Cloud Security (AWS/GCP) & Terraform"),
            ("certification", "preferred", "CISSP or AWS Security Specialty"),
            ("experience", "mandatory", "5+ years security engineering"),
        ],
    },
    {
        "title": "Mid-Level Technical Product Manager",
        "department": "Product",
        "location": "Hybrid - New York",
        "employment_type": "full_time",
        "seniority_level": "mid",
        "min_experience_years": 3.0,
        "max_experience_years": 6.0,
        "salary_min": 120000,
        "salary_max": 155000,
        "description": (
            "Own the roadmap for AI-powered B2B SaaS workflows, collaborate with engineering and design, "
            "and drive data-informed product launches."
        ),
        "required_skills": ["Agile", "Scrum", "SQL", "Communication", "Project Management"],
        "preferred_skills": ["REST", "Python", "Leadership"],
        "education_requirements": ["Bachelor's degree in Business, CS, or Engineering"],
        "certifications": ["CSPO", "PMP"],
        "requirements": [
            ("soft_skill", "mandatory", "Agile Product Management & Stakeholder Communication"),
            ("technical_skill", "preferred", "SQL & API literacy"),
            ("experience", "mandatory", "3+ years B2B SaaS product management"),
        ],
    },
    {
        "title": "Mid-Level QA & Test Automation Engineer",
        "department": "Quality Assurance",
        "location": "Hybrid - Remote",
        "employment_type": "full_time",
        "seniority_level": "mid",
        "min_experience_years": 3.0,
        "max_experience_years": 6.0,
        "salary_min": 90000,
        "salary_max": 120000,
        "description": (
            "Own end-to-end, API, and regression test suites using Cypress, Playwright, Postman, "
            "and GitHub Actions CI/CD for web and microservice platforms."
        ),
        "required_skills": ["Cypress", "Playwright", "TypeScript", "REST", "CI/CD", "SQL"],
        "preferred_skills": ["Python", "Pytest", "Docker", "k6", "Jira"],
        "education_requirements": ["Bachelor's degree in Computer Science or equivalent"],
        "certifications": ["ISTQB Certified Tester"],
        "requirements": [
            ("technical_skill", "mandatory", "Cypress & Playwright automation"),
            ("technical_skill", "mandatory", "API & SQL verification"),
            ("experience", "mandatory", "3+ years QA automation"),
        ],
    },
    {
        "title": "Senior QA Lead / SDET",
        "department": "Quality Assurance",
        "location": "Remote",
        "employment_type": "full_time",
        "seniority_level": "senior",
        "min_experience_years": 5.0,
        "max_experience_years": 10.0,
        "salary_min": 130000,
        "salary_max": 170000,
        "description": (
            "Architect scalable test frameworks, performance/load testing pipelines (k6/JMeter), "
            "and release quality gates across distributed microservices and React applications."
        ),
        "required_skills": ["Playwright", "Cypress", "Python", "TypeScript", "Docker", "CI/CD"],
        "preferred_skills": ["Kubernetes", "k6", "JMeter", "Selenium", "AWS"],
        "education_requirements": ["Bachelor's or Master's in Computer Science or Engineering"],
        "certifications": ["ISTQB Advanced Level"],
        "requirements": [
            ("technical_skill", "mandatory", "Test Architecture (Playwright/Cypress/Pytest)"),
            ("technical_skill", "mandatory", "Performance & Load Testing (k6/JMeter)"),
            ("soft_skill", "mandatory", "QA Team Leadership & Release Governance"),
            ("experience", "mandatory", "5+ years SDET / QA Lead experience"),
        ],
    },
    {
        "title": "QA Automation Intern",
        "department": "Quality Assurance",
        "location": "Remote",
        "employment_type": "internship",
        "seniority_level": "intern",
        "min_experience_years": 0.0,
        "max_experience_years": 1.0,
        "salary_min": 30000,
        "salary_max": 45000,
        "description": (
            "Learn end-to-end software testing, bug reporting, and automated UI/API test scripting "
            "with Playwright, Cypress, and Git alongside our QA engineers."
        ),
        "required_skills": ["Git", "HTML", "CSS", "JavaScript"],
        "preferred_skills": ["Playwright", "Cypress", "Python", "REST"],
        "education_requirements": ["Currently pursuing or recently completed Bachelor's in CS or related field"],
        "certifications": [],
        "requirements": [
            ("technical_skill", "mandatory", "Basic programming & web fundamentals (HTML/CSS/JS)"),
            ("technical_skill", "preferred", "Exposure to Playwright or Cypress"),
            ("education", "mandatory", "CS / IT student or recent graduate"),
        ],
    },
    {
        "title": "Software Engineering Intern (Python / React)",
        "department": "Engineering",
        "location": "Hybrid - Remote",
        "employment_type": "internship",
        "seniority_level": "intern",
        "min_experience_years": 0.0,
        "max_experience_years": 1.0,
        "salary_min": 35000,
        "salary_max": 50000,
        "description": (
            "Collaborate with full-stack engineers to build UI features in React and backend endpoints "
            "in Python/FastAPI while learning production Git workflows and code reviews."
        ),
        "required_skills": ["Python", "JavaScript", "Git", "SQL"],
        "preferred_skills": ["React", "TypeScript", "FastAPI", "Docker"],
        "education_requirements": ["Pursuing Bachelor's/Master's in Computer Science or Software Engineering"],
        "certifications": [],
        "requirements": [
            ("technical_skill", "mandatory", "Python or JavaScript fundamentals"),
            ("technical_skill", "mandatory", "Git version control"),
            ("education", "mandatory", "Enrolled in or graduated from CS/Engineering program"),
        ],
    },
    {
        "title": "AI & Data Science Intern",
        "department": "AI & Data",
        "location": "Remote",
        "employment_type": "internship",
        "seniority_level": "intern",
        "min_experience_years": 0.0,
        "max_experience_years": 1.0,
        "salary_min": 35000,
        "salary_max": 50000,
        "description": (
            "Assist the AI & Data team with data cleaning, SQL queries, Python notebooks, "
            "and evaluating LLM prompt templates on benchmark datasets."
        ),
        "required_skills": ["Python", "SQL", "Git"],
        "preferred_skills": ["Pandas", "NumPy", "PyTorch", "REST"],
        "education_requirements": ["Pursuing Bachelor's/Master's in Data Science, AI, CS, or Statistics"],
        "certifications": [],
        "requirements": [
            ("technical_skill", "mandatory", "Python & SQL basics"),
            ("technical_skill", "preferred", "Pandas / NumPy / Jupyter"),
            ("education", "mandatory", "Data Science, AI, or CS student"),
        ],
    },
]


async def seed_jobs():
    async with AsyncSessionLocal() as db:
        orgs = (await db.execute(select(Organization).where(Organization.is_deleted == False))).scalars().all()
        created_count = 0
        for org in orgs:
            member = (
                await db.execute(
                    select(OrganizationMember).where(OrganizationMember.organization_id == org.id)
                )
            ).scalars().first()
            creator_id = member.user_id if member else None

            existing_titles = {
                t for t in (
                    await db.execute(
                        select(Job.title).where(Job.organization_id == org.id, Job.is_deleted == False)
                    )
                ).scalars().all()
            }

            for item in SAMPLE_JOBS:
                if item["title"] in existing_titles:
                    continue
                job = Job(
                    organization_id=org.id,
                    created_by_id=creator_id,
                    title=item["title"],
                    department=item["department"],
                    location=item["location"],
                    employment_type=item["employment_type"],
                    seniority_level=item["seniority_level"],
                    status="open",
                    description=item["description"],
                    required_skills=item["required_skills"],
                    preferred_skills=item["preferred_skills"],
                    technical_requirements=item["required_skills"],
                    soft_skills=["Communication", "Problem Solving", "Teamwork"],
                    education_requirements=item["education_requirements"],
                    certifications=item["certifications"],
                    min_experience_years=item["min_experience_years"],
                    max_experience_years=item["max_experience_years"],
                    salary_min=item["salary_min"],
                    salary_max=item["salary_max"],
                    scoring_weights=dict(DEFAULT_WEIGHTS),
                    score_thresholds=dict(DEFAULT_THRESHOLDS),
                )
                db.add(job)
                await db.flush()
                for cat, prio, label in item["requirements"]:
                    db.add(
                        JobRequirement(
                            job_id=job.id,
                            category=cat,
                            priority=prio,
                            label=label,
                        )
                    )
                created_count += 1
        await db.commit()
        print(f"Seeded {created_count} job(s) across {len(orgs)} organization(s).")


if __name__ == "__main__":
    asyncio.run(seed_jobs())
