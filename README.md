# TalentLens AI — AI-Powered CV & Resume Screening & Candidate Ranking Platform

A production-ready, multi-tenant SaaS recruitment platform powered by **Google Gemini API** (with pluggable OpenAI & Anthropic Claude providers), **FastAPI**, **SQLAlchemy 2.0**, **PostgreSQL**, **Redis/Celery**, and **React + TypeScript + Tailwind CSS**.

## Key Features

- **Multi-Tenant RBAC**: Super Admin, Company Admin, Recruiter/HR, and Hiring Manager roles with strict organization-level data isolation.
- **Job & Requirement Management**: Create jobs manually or extract structured mandatory/preferred requirements from natural language using Gemini.
- **Resume Parsing Pipeline**: Validated PDF/DOCX uploads, SHA-256 duplicate detection, PyMuPDF/python-docx extraction, OCR fallback, and prompt-injection sanitization.
- **Explainable AI Screening**: Weighted deterministic + LLM evidence-grounded scoring (0–100) with quote verification, human override, and bias-free evaluation rules.
- **Candidate Ranking, Comparison & Pipeline**: Filterable rankings, side-by-side comparison (up to 5 candidates), 9-stage Kanban pipeline, and CSV/PDF reporting.

## Quick Start (Local Development)

### 1. Environment

```bash
cp .env.example .env
# Add your GEMINI_API_KEY in .env
```

### 2. Backend

```bash
cd backend
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

### 3. Frontend

```bash
cd frontend
npm install
npm run dev
```

### 4. Docker Compose (Full Stack)

```bash
docker compose up -d --build
```

Access the app at `http://localhost` and API docs at `http://localhost/docs`.
# TalentLens-AI-AI-Powered-CV-Resume-Screening-Candidate-Ranking-Platform
# TalentLens-AI-AI-Powered-CV-Resume-Screening-Candidate-Ranking-Platform
# TalentLens-AI-AI-Powered-CV-Resume-Screening-Candidate-Ranking-Platform
# TalentLens-AI-AI-Powered-CV-Resume-Screening-Candidate-Ranking-Platform
