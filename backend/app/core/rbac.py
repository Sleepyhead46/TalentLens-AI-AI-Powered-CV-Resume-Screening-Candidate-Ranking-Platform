from typing import Dict, List
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.auth import Permission, Role, RolePermission

ROLE_SUPER_ADMIN = "super_admin"
ROLE_COMPANY_ADMIN = "company_admin"
ROLE_RECRUITER = "recruiter"
ROLE_HIRING_MANAGER = "hiring_manager"

DEFAULT_ROLES: Dict[str, List[str]] = {
    ROLE_SUPER_ADMIN: ["*"],
    ROLE_COMPANY_ADMIN: [
        "org:read",
        "org:update",
        "org:manage_members",
        "job:create",
        "job:read",
        "job:update",
        "job:delete",
        "resume:upload",
        "resume:read",
        "resume:delete",
        "screening:run",
        "screening:read",
        "screening:override",
        "candidate:read",
        "candidate:update",
        "candidate:shortlist",
        "candidate:reject",
        "analytics:read",
        "settings:manage",
        "audit:read",
    ],
    ROLE_RECRUITER: [
        "org:read",
        "job:create",
        "job:read",
        "job:update",
        "resume:upload",
        "resume:read",
        "screening:run",
        "screening:read",
        "screening:override",
        "candidate:read",
        "candidate:update",
        "candidate:shortlist",
        "candidate:reject",
        "analytics:read",
    ],
    ROLE_HIRING_MANAGER: [
        "org:read",
        "job:read",
        "resume:read",
        "screening:read",
        "candidate:read",
        "candidate:update",
        "analytics:read",
    ],
}


async def seed_roles_and_permissions(db: AsyncSession) -> None:
    """Idempotently seed default roles and permissions."""
    all_codes = {code for codes in DEFAULT_ROLES.values() for code in codes if code != "*"}
    existing_perms = {
        p.code: p
        for p in (await db.execute(select(Permission))).scalars().all()
    }
    for code in sorted(all_codes):
        if code not in existing_perms:
            perm = Permission(code=code, description=f"Permission: {code}")
            db.add(perm)
            existing_perms[code] = perm
    await db.flush()

    existing_roles = {
        r.name: r
        for r in (await db.execute(select(Role))).scalars().all()
    }
    for role_name, perm_codes in DEFAULT_ROLES.items():
        if role_name not in existing_roles:
            role = Role(name=role_name, description=f"System role: {role_name}")
            db.add(role)
            await db.flush()
            existing_roles[role_name] = role
            if "*" in perm_codes:
                target_perms = list(existing_perms.values())
            else:
                target_perms = [existing_perms[c] for c in perm_codes if c in existing_perms]
            for perm in target_perms:
                db.add(RolePermission(role_id=role.id, permission_id=perm.id))
    await db.commit()
