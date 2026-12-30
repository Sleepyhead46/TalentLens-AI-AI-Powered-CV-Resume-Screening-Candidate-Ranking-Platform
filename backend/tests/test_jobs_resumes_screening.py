import io
import fitz
import pytest
from httpx import AsyncClient


def _make_pdf_bytes(text: str) -> bytes:
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((72, 72), text)
    pdf_bytes = doc.tobytes()
    doc.close()
    return pdf_bytes


@pytest.mark.asyncio
async def test_end_to_end_job_resume_screening_pipeline(client: AsyncClient):
    reg = await client.post(
        "/api/v1/auth/register",
        json={
            "email": "recruiter@acme.com",
            "password": "StrongPassword123!",
            "full_name": "Rachel Recruiter",
            "organization_name": "Acme Hiring",
        },
    )
    assert reg.status_code == 201
    headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}

    # Create job
    job_resp = await client.post(
        "/api/v1/jobs",
        headers=headers,
        json={
            "title": "Python FastAPI Developer",
            "description": "Looking for a Python developer with FastAPI, PostgreSQL, and Docker experience.",
            "required_skills": ["Python", "FastAPI", "PostgreSQL", "Docker"],
            "preferred_skills": ["Redis", "Celery"],
            "min_experience_years": 3,
        },
    )
    assert job_resp.status_code == 201
    job_id = job_resp.json()["id"]

    # Upload valid PDF resume
    pdf_bytes = _make_pdf_bytes(
        "John Doe\njohn.doe@example.com\n5 years of experience building Python, FastAPI, PostgreSQL, Docker, and Redis systems.\nBachelor of Science in Computer Science."
    )
    up_resp = await client.post(
        "/api/v1/resumes/upload",
        headers=headers,
        data={"job_id": job_id},
        files={"file": ("john_doe.pdf", io.BytesIO(pdf_bytes), "application/pdf")},
    )
    assert up_resp.status_code == 201
    assert up_resp.json()["is_duplicate"] is False
    cand_id = up_resp.json()["candidate_id"]

    # Duplicate upload detection
    dup_resp = await client.post(
        "/api/v1/resumes/upload",
        headers=headers,
        data={"job_id": job_id},
        files={"file": ("john_doe_copy.pdf", io.BytesIO(pdf_bytes), "application/pdf")},
    )
    assert dup_resp.status_code == 201
    assert dup_resp.json()["is_duplicate"] is True

    # Invalid file type rejected
    bad_resp = await client.post(
        "/api/v1/resumes/upload",
        headers=headers,
        files={"file": ("malware.exe", io.BytesIO(b"MZ12345"), "application/octet-stream")},
    )
    assert bad_resp.status_code == 422

    # Run screening
    screen_resp = await client.post(
        f"/api/v1/screening/{job_id}/start",
        headers=headers,
        json={"run_async": False},
    )
    assert screen_resp.status_code == 202
    assert screen_resp.json()["status"] == "completed"
    assert screen_resp.json()["processed_candidates"] == 1

    # Fetch ranked results
    results_resp = await client.get(f"/api/v1/screening/{job_id}/results", headers=headers)
    assert results_resp.status_code == 200
    results = results_resp.json()
    assert len(results) == 1
    assert results[0]["overall_score"] >= 80.0
    assert "Python" in results[0]["matched_skills"]

    # Shortlist candidate
    sl_resp = await client.post(
        f"/api/v1/candidates/{cand_id}/shortlist",
        headers=headers,
        json={"job_id": job_id},
    )
    assert sl_resp.status_code == 200
    assert sl_resp.json()["stage"] == "Shortlisted"

    # Dashboard analytics
    dash_resp = await client.get("/api/v1/analytics/dashboard", headers=headers)
    assert dash_resp.status_code == 200
    assert dash_resp.json()["candidates_shortlisted"] == 1
