from dataclasses import dataclass
from typing import Callable, List
import uuid
import jwt
from fastapi import Depends, Header
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ForbiddenException, UnauthorizedException
from app.core.rbac import DEFAULT_ROLES, ROLE_SUPER_ADMIN
from app.core.security import decode_token
from app.db.session import get_db
from app.models.auth import Organization, OrganizationMember, User

bearer_scheme = HTTPBearer(auto_error=False)


@dataclass
class CurrentContext:
    user: User
    organization_id: uuid.UUID
    role_name: str
    permissions: List[str]

    def has_permission(self, permission: str) -> bool:
        if self.user.is_super_admin or self.role_name == ROLE_SUPER_ADMIN:
            return True
        return "*" in self.permissions or permission in self.permissions


async def get_current_context(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    x_organization_id: str | None = Header(default=None),
    db: AsyncSession = Depends(get_db),
) -> CurrentContext:
    if not credentials or not credentials.credentials:
        raise UnauthorizedException("Missing bearer token")

    try:
        payload = decode_token(credentials.credentials)
    except jwt.ExpiredSignatureError:
        raise UnauthorizedException("Token expired")
    except jwt.InvalidTokenError:
        raise UnauthorizedException("Invalid authentication token")

    if payload.get("type") != "access":
        raise UnauthorizedException("Invalid token type")

    user_id_str = payload.get("sub")
    if not user_id_str:
        raise UnauthorizedException("Invalid token subject")

    try:
        user_id = uuid.UUID(user_id_str)
    except ValueError:
        raise UnauthorizedException("Invalid user ID in token")

    user = (
        await db.execute(
            select(User).where(User.id == user_id, User.is_deleted == False, User.is_active == True)
        )
    ).scalar_one_or_none()
    if not user:
        raise UnauthorizedException("User not found or inactive")

    org_id_str = x_organization_id or payload.get("org_id")
    if not org_id_str:
        membership = (
            await db.execute(
                select(OrganizationMember).where(
                    OrganizationMember.user_id == user.id,
                    OrganizationMember.is_active == True,
                )
            )
        ).scalars().first()
        if not membership:
            raise ForbiddenException("User does not belong to any active organization")
        org_id = membership.organization_id
    else:
        try:
            org_id = uuid.UUID(org_id_str)
        except ValueError:
            raise ForbiddenException("Invalid organization ID")

        membership = (
            await db.execute(
                select(OrganizationMember).where(
                    OrganizationMember.user_id == user.id,
                    OrganizationMember.organization_id == org_id,
                    OrganizationMember.is_active == True,
                )
            )
        ).scalar_one_or_none()

        if not membership and not user.is_super_admin:
            raise ForbiddenException("Access denied for this organization")

    # Verify org is active
    org = (
        await db.execute(
            select(Organization).where(
                Organization.id == org_id,
                Organization.is_deleted == False,
                Organization.is_active == True,
            )
        )
    ).scalar_one_or_none()
    if not org:
        raise ForbiddenException("Organization is inactive or deleted")

    if user.is_super_admin and not membership:
        role_name = ROLE_SUPER_ADMIN
        perms = ["*"]
    else:
        role_name = membership.role.name
        perms = [p.code for p in membership.role.permissions] or DEFAULT_ROLES.get(role_name, [])

    return CurrentContext(
        user=user,
        organization_id=org_id,
        role_name=role_name,
        permissions=perms,
    )


def require_permission(permission: str) -> Callable:
    async def _checker(ctx: CurrentContext = Depends(get_current_context)) -> CurrentContext:
        if not ctx.has_permission(permission):
            raise ForbiddenException(f"Missing required permission: {permission}")
        return ctx

    return _checker


def require_super_admin(ctx: CurrentContext = Depends(get_current_context)) -> CurrentContext:
    if not ctx.user.is_super_admin:
        raise ForbiddenException("Super Admin access required")
    return ctx
