import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_register_login_refresh_and_tenant_isolation(client: AsyncClient):
    # 1. Register Org A
    reg_a = await client.post(
        "/api/v1/auth/register",
        json={
            "email": "admin@orga.com",
            "password": "StrongPassword123!",
            "full_name": "Alice Admin",
            "organization_name": "Org Alpha",
        },
    )
    assert reg_a.status_code == 201
    data_a = reg_a.json()
    token_a = data_a["access_token"]
    refresh_a = data_a["refresh_token"]

    # 2. Login Org A
    login_a = await client.post(
        "/api/v1/auth/login",
        json={"email": "admin@orga.com", "password": "StrongPassword123!"},
    )
    assert login_a.status_code == 200

    # 3. Refresh token rotation
    ref_resp = await client.post("/api/v1/auth/refresh", json={"refresh_token": refresh_a})
    assert ref_resp.status_code == 200
    # Reusing old refresh token must fail
    reuse_resp = await client.post("/api/v1/auth/refresh", json={"refresh_token": refresh_a})
    assert reuse_resp.status_code == 401

    # 4. Create Job in Org A
    job_resp = await client.post(
        "/api/v1/jobs",
        headers={"Authorization": f"Bearer {token_a}"},
        json={
            "title": "Senior Backend Engineer",
            "description": "Build scalable FastAPI microservices with PostgreSQL and Docker.",
            "required_skills": ["Python", "FastAPI", "PostgreSQL"],
            "min_experience_years": 3,
        },
    )
    assert job_resp.status_code == 201
    job_id = job_resp.json()["id"]

    # 5. Register Org B and verify tenant isolation
    reg_b = await client.post(
        "/api/v1/auth/register",
        json={
            "email": "admin@orgb.com",
            "password": "StrongPassword123!",
            "full_name": "Bob Admin",
            "organization_name": "Org Beta",
        },
    )
    assert reg_b.status_code == 201
    token_b = reg_b.json()["access_token"]

    # Org B cannot access Org A's job
    forbidden_job = await client.get(
        f"/api/v1/jobs/{job_id}",
        headers={"Authorization": f"Bearer {token_b}"},
    )
    assert forbidden_job.status_code == 404

    # Org B list jobs should be empty
    list_b = await client.get("/api/v1/jobs", headers={"Authorization": f"Bearer {token_b}"})
    assert list_b.status_code == 200
    assert list_b.json()["total"] == 0
