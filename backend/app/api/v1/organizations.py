from typing import List
import uuid
from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import CurrentContext, require_permission
from app.core.exceptions import ConflictException, NotFoundException
from app.core.security import hash_password
from app.db.session import get_db
from app.models.auth import Organization, OrganizationMember, Role, User
from app.models.system import AIProviderSetting, ActivityLog
from app.schemas.organization import (
    AIProviderSettingsResponse,
    AIProviderSettingsUpdate,
    ActivityLogResponse,
    InviteMemberRequest,
    MemberResponse,
    OrganizationResponse,
    OrganizationUpdate,
    UpdateMemberRoleRequest,
)

router = APIRouter(prefix="/organizations", tags=["Organizations & Settings"])


@router.get("/current", response_model=OrganizationResponse)
async def get_current_organization(
    ctx: CurrentContext = Depends(require_permission("org:read")),
    db: AsyncSession = Depends(get_db),
):
    org = (
        await db.execute(select(Organization).where(Organization.id == ctx.organization_id))
    ).scalar_one()
    return org


@router.put("/current", response_model=OrganizationResponse)
async def update_current_organization(
    payload: OrganizationUpdate,
    ctx: CurrentContext = Depends(require_permission("org:update")),
    db: AsyncSession = Depends(get_db),
):
    org = (
        await db.execute(select(Organization).where(Organization.id == ctx.organization_id))
    ).scalar_one()
    for field, val in payload.model_dump(exclude_unset=True).items():
        setattr(org, field, val)
    db.add(
        ActivityLog(
            organization_id=ctx.organization_id,
            actor_id=ctx.user.id,
            action="organization.updated",
            resource_type="organization",
            resource_id=str(org.id),
        )
    )
    await db.commit()
    await db.refresh(org)
    return org


@router.get("/members", response_model=List[MemberResponse])
async def list_members(
    ctx: CurrentContext = Depends(require_permission("org:read")),
    db: AsyncSession = Depends(get_db),
):
    rows = (
        await db.execute(
            select(OrganizationMember, User, Role)
            .join(User, OrganizationMember.user_id == User.id)
            .join(Role, OrganizationMember.role_id == Role.id)
            .where(OrganizationMember.organization_id == ctx.organization_id)
        )
    ).all()
    return [
        MemberResponse(
            id=m.id,
            user_id=u.id,
            email=u.email,
            full_name=u.full_name,
            role=r.name,
            is_active=m.is_active,
            created_at=m.created_at,
        )
        for m, u, r in rows
    ]


@router.post("/members", response_model=MemberResponse, status_code=status.HTTP_201_CREATED)
async def invite_member(
    payload: InviteMemberRequest,
    ctx: CurrentContext = Depends(require_permission("org:manage_members")),
    db: AsyncSession = Depends(get_db),
):
    existing_user = (
        await db.execute(select(User).where(User.email == payload.email.lower()))
    ).scalar_one_or_none()
    role = (await db.execute(select(Role).where(Role.name == payload.role))).scalar_one()

    if existing_user:
        existing_member = (
            await db.execute(
                select(OrganizationMember).where(
                    OrganizationMember.organization_id == ctx.organization_id,
                    OrganizationMember.user_id == existing_user.id,
                )
            )
        ).scalar_one_or_none()
        if existing_member:
            raise ConflictException("User is already a member of this organization")
        user = existing_user
    else:
        user = User(
            email=payload.email.lower(),
            full_name=payload.full_name.strip(),
            hashed_password=hash_password(payload.password),
        )
        db.add(user)
        await db.flush()

    member = OrganizationMember(
        organization_id=ctx.organization_id,
        user_id=user.id,
        role_id=role.id,
    )
    db.add(member)
    db.add(
        ActivityLog(
            organization_id=ctx.organization_id,
            actor_id=ctx.user.id,
            action="member.invited",
            resource_type="user",
            resource_id=str(user.id),
            details={"email": user.email, "role": role.name},
        )
    )
    await db.commit()
    await db.refresh(member)

    return MemberResponse(
        id=member.id,
        user_id=user.id,
        email=user.email,
        full_name=user.full_name,
        role=role.name,
        is_active=member.is_active,
        created_at=member.created_at,
    )


@router.put("/members/{member_id}", response_model=MemberResponse)
async def update_member_role(
    member_id: uuid.UUID,
    payload: UpdateMemberRoleRequest,
    ctx: CurrentContext = Depends(require_permission("org:manage_members")),
    db: AsyncSession = Depends(get_db),
):
    member = (
        await db.execute(
            select(OrganizationMember).where(
                OrganizationMember.id == member_id,
                OrganizationMember.organization_id == ctx.organization_id,
            )
        )
    ).scalar_one_or_none()
    if not member:
        raise NotFoundException("Organization member not found")

    role = (await db.execute(select(Role).where(Role.name == payload.role))).scalar_one()
    member.role_id = role.id
    if payload.is_active is not None:
        member.is_active = payload.is_active

    user = (await db.execute(select(User).where(User.id == member.user_id))).scalar_one()
    await db.commit()
    await db.refresh(member)

    return MemberResponse(
        id=member.id,
        user_id=user.id,
        email=user.email,
        full_name=user.full_name,
        role=role.name,
        is_active=member.is_active,
        created_at=member.created_at,
    )


@router.get("/ai-settings", response_model=AIProviderSettingsResponse)
async def get_ai_settings(
    ctx: CurrentContext = Depends(require_permission("org:read")),
    db: AsyncSession = Depends(get_db),
):
    setting = (
        await db.execute(
            select(AIProviderSetting).where(AIProviderSetting.organization_id == ctx.organization_id)
        )
    ).scalar_one_or_none()
    if not setting:
        setting = AIProviderSetting(organization_id=ctx.organization_id)
        db.add(setting)
        await db.commit()
        await db.refresh(setting)
    return setting


@router.put("/ai-settings", response_model=AIProviderSettingsResponse)
async def update_ai_settings(
    payload: AIProviderSettingsUpdate,
    ctx: CurrentContext = Depends(require_permission("settings:manage")),
    db: AsyncSession = Depends(get_db),
):
    setting = (
        await db.execute(
            select(AIProviderSetting).where(AIProviderSetting.organization_id == ctx.organization_id)
        )
    ).scalar_one_or_none()
    if not setting:
        setting = AIProviderSetting(organization_id=ctx.organization_id)
        db.add(setting)
    for field, val in payload.model_dump(exclude_unset=True).items():
        setattr(setting, field, val)
    db.add(
        ActivityLog(
            organization_id=ctx.organization_id,
            actor_id=ctx.user.id,
            action="settings.ai_updated",
            resource_type="ai_provider_settings",
            resource_id=str(ctx.organization_id),
        )
    )
    await db.commit()
    await db.refresh(setting)
    return setting


@router.get("/audit-logs", response_model=List[ActivityLogResponse])
async def get_audit_logs(
    limit: int = Query(default=50, ge=1, le=200),
    ctx: CurrentContext = Depends(require_permission("audit:read")),
    db: AsyncSession = Depends(get_db),
):
    logs = (
        await db.execute(
            select(ActivityLog)
            .where(ActivityLog.organization_id == ctx.organization_id)
            .order_by(ActivityLog.created_at.desc())
            .limit(limit)
        )
    ).scalars().all()
    return logs
