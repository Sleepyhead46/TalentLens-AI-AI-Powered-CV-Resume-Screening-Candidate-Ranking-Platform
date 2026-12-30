import asyncio
from datetime import datetime, timezone
from sqlalchemy import select
from app.core.rbac import ROLE_COMPANY_ADMIN, seed_roles_and_permissions
from app.core.security import hash_password
from app.db.session import AsyncSessionLocal
from app.models.auth import Organization, OrganizationMember, Role, User
from app.models.system import AIProviderSetting

DEMO_EMAIL = "demo.recruiter@gmail.com"
DEMO_PASSWORD = "DemoPass123!"
DEMO_NAME = "Demo Recruiter"


async def seed_demo_user():
    async with AsyncSessionLocal() as db:
        await seed_roles_and_permissions(db)

        user = (
            await db.execute(select(User).where(User.email == DEMO_EMAIL))
        ).scalar_one_or_none()

        if not user:
            user = User(
                email=DEMO_EMAIL,
                hashed_password=hash_password(DEMO_PASSWORD),
                full_name=DEMO_NAME,
                is_active=True,
                last_login_at=datetime.now(timezone.utc),
            )
            db.add(user)
            await db.flush()

        org = (
            await db.execute(select(Organization).where(Organization.is_deleted == False))
        ).scalars().first()

        if not org:
            org = Organization(name="TalentLens Demo Corp", slug="talentlens-demo")
            db.add(org)
            await db.flush()
            db.add(AIProviderSetting(organization_id=org.id))

        existing_member = (
            await db.execute(
                select(OrganizationMember).where(
                    OrganizationMember.organization_id == org.id,
                    OrganizationMember.user_id == user.id,
                )
            )
        ).scalar_one_or_none()

        if not existing_member:
            role = (
                await db.execute(select(Role).where(Role.name == ROLE_COMPANY_ADMIN))
            ).scalar_one()
            db.add(
                OrganizationMember(
                    organization_id=org.id,
                    user_id=user.id,
                    role_id=role.id,
                )
            )

        await db.commit()
        print(f"Demo user ready: {DEMO_EMAIL} / {DEMO_PASSWORD} in org '{org.name}'")


if __name__ == "__main__":
    asyncio.run(seed_demo_user())
