from datetime import datetime, timedelta, timezone
import re
import secrets
import uuid
import jwt
from fastapi import APIRouter, Depends, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import CurrentContext, get_current_context
from app.core.config import settings
from app.core.exceptions import ConflictException, UnauthorizedException, ValidationException
from app.core.rbac import ROLE_COMPANY_ADMIN, seed_roles_and_permissions
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    verify_password,
)
from app.db.session import get_db
from app.models.auth import Organization, OrganizationMember, RefreshToken, Role, User
from app.models.system import AIProviderSetting, ActivityLog
from app.schemas.auth import (
    ForgotPasswordRequest,
    LoginRequest,
    RefreshRequest,
    RegisterRequest,
    ResetPasswordRequest,
    TokenResponse,
    UserProfileResponse,
)

router = APIRouter(prefix="/auth", tags=["Authentication"])


def _slugify(name: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    return f"{slug or 'org'}-{secrets.token_hex(3)}"


async def _issue_tokens(
    db: AsyncSession, user: User, org: Organization, role_name: str, permissions: list[str]
) -> TokenResponse:
    jti = str(uuid.uuid4())
    access_token = create_access_token(
        subject=str(user.id),
        organization_id=str(org.id),
        role=role_name,
    )
    refresh_token = create_refresh_token(
        subject=str(user.id),
        organization_id=str(org.id),
        jti=jti,
    )
    rt = RefreshToken(
        user_id=user.id,
        jti=jti,
        expires_at=datetime.now(timezone.utc) + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS),
    )
    db.add(rt)
    await db.commit()

    return TokenResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        user=UserProfileResponse(
            id=user.id,
            email=user.email,
            full_name=user.full_name,
            is_super_admin=user.is_super_admin,
            organization_id=org.id,
            organization_name=org.name,
            role=role_name,
            permissions=permissions,
            last_login_at=user.last_login_at,
        ),
    )


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
async def register(payload: RegisterRequest, db: AsyncSession = Depends(get_db)):
    await seed_roles_and_permissions(db)

    existing = (
        await db.execute(select(User).where(User.email == payload.email.lower()))
    ).scalar_one_or_none()
    if existing:
        raise ConflictException("An account with this email already exists")

    role = (await db.execute(select(Role).where(Role.name == ROLE_COMPANY_ADMIN))).scalar_one()

    org = Organization(
        name=payload.organization_name.strip(),
        slug=_slugify(payload.organization_name),
        industry=payload.industry,
    )
    db.add(org)
    await db.flush()

    user = User(
        email=payload.email.lower(),
        hashed_password=hash_password(payload.password),
        full_name=payload.full_name.strip(),
        last_login_at=datetime.now(timezone.utc),
    )
    db.add(user)
    await db.flush()

    member = OrganizationMember(
        organization_id=org.id,
        user_id=user.id,
        role_id=role.id,
    )
    db.add(member)

    ai_settings = AIProviderSetting(organization_id=org.id)
    db.add(ai_settings)

    db.add(
        ActivityLog(
            organization_id=org.id,
            actor_id=user.id,
            action="organization.registered",
            resource_type="organization",
            resource_id=str(org.id),
            details={"organization_name": org.name},
        )
    )
    await db.flush()

    perms = [p.code for p in role.permissions]
    return await _issue_tokens(db, user, org, role.name, perms)


@router.post("/login", response_model=TokenResponse)
async def login(payload: LoginRequest, db: AsyncSession = Depends(get_db)):
    user = (
        await db.execute(
            select(User).where(User.email == payload.email.lower(), User.is_deleted == False)
        )
    ).scalar_one_or_none()

    if not user or not verify_password(payload.password, user.hashed_password):
        raise UnauthorizedException("Invalid email or password")

    if not user.is_active:
        raise UnauthorizedException("Account is disabled")

    membership = (
        await db.execute(
            select(OrganizationMember).where(
                OrganizationMember.user_id == user.id,
                OrganizationMember.is_active == True,
            )
        )
    ).scalars().first()
    if not membership:
        raise UnauthorizedException("No active organization membership found")

    org = (
        await db.execute(select(Organization).where(Organization.id == membership.organization_id))
    ).scalar_one()

    user.last_login_at = datetime.now(timezone.utc)
    db.add(
        ActivityLog(
            organization_id=org.id,
            actor_id=user.id,
            action="auth.login",
            resource_type="user",
            resource_id=str(user.id),
        )
    )
    perms = [p.code for p in membership.role.permissions]
    return await _issue_tokens(db, user, org, membership.role.name, perms)


@router.post("/refresh", response_model=TokenResponse)
async def refresh_token(payload: RefreshRequest, db: AsyncSession = Depends(get_db)):
    try:
        decoded = decode_token(payload.refresh_token)
    except jwt.InvalidTokenError:
        raise UnauthorizedException("Invalid or expired refresh token")

    if decoded.get("type") != "refresh":
        raise UnauthorizedException("Invalid token type")

    jti = decoded.get("jti")
    token_record = (
        await db.execute(select(RefreshToken).where(RefreshToken.jti == jti))
    ).scalar_one_or_none()

    if not token_record or token_record.revoked:
        raise UnauthorizedException("Refresh token has been revoked")

    user_id = uuid.UUID(decoded["sub"])
    org_id = uuid.UUID(decoded["org_id"])

    user = (await db.execute(select(User).where(User.id == user_id, User.is_active == True))).scalar_one_or_none()
    org = (await db.execute(select(Organization).where(Organization.id == org_id, Organization.is_active == True))).scalar_one_or_none()
    membership = (
        await db.execute(
            select(OrganizationMember).where(
                OrganizationMember.user_id == user_id,
                OrganizationMember.organization_id == org_id,
                OrganizationMember.is_active == True,
            )
        )
    ).scalar_one_or_none()

    if not user or not org or not membership:
        raise UnauthorizedException("Session is no longer valid")

    # Rotate refresh token
    new_jti = str(uuid.uuid4())
    token_record.revoked = True
    token_record.replaced_by_jti = new_jti

    perms = [p.code for p in membership.role.permissions]
    return await _issue_tokens(db, user, org, membership.role.name, perms)


@router.post("/forgot-password")
async def forgot_password(payload: ForgotPasswordRequest, db: AsyncSession = Depends(get_db)):
    user = (
        await db.execute(select(User).where(User.email == payload.email.lower(), User.is_deleted == False))
    ).scalar_one_or_none()
    if user:
        user.password_reset_token = secrets.token_urlsafe(32)
        user.password_reset_expires_at = datetime.now(timezone.utc) + timedelta(hours=1)
        await db.commit()
    return {"message": "If an account with that email exists, password reset instructions have been generated."}


@router.post("/reset-password")
async def reset_password(payload: ResetPasswordRequest, db: AsyncSession = Depends(get_db)):
    user = (
        await db.execute(
            select(User).where(User.password_reset_token == payload.token, User.is_deleted == False)
        )
    ).scalar_one_or_none()
    if (
        not user
        or not user.password_reset_expires_at
        or user.password_reset_expires_at < datetime.now(timezone.utc)
    ):
        raise ValidationException("Invalid or expired password reset token")

    user.hashed_password = hash_password(payload.new_password)
    user.password_reset_token = None
    user.password_reset_expires_at = None
    await db.commit()
    return {"message": "Password reset successfully"}


@router.get("/me", response_model=UserProfileResponse)
async def get_me(ctx: CurrentContext = Depends(get_current_context), db: AsyncSession = Depends(get_db)):
    org = (await db.execute(select(Organization).where(Organization.id == ctx.organization_id))).scalar_one()
    return UserProfileResponse(
        id=ctx.user.id,
        email=ctx.user.email,
        full_name=ctx.user.full_name,
        is_super_admin=ctx.user.is_super_admin,
        organization_id=org.id,
        organization_name=org.name,
        role=ctx.role_name,
        permissions=ctx.permissions,
        last_login_at=ctx.user.last_login_at,
    )
