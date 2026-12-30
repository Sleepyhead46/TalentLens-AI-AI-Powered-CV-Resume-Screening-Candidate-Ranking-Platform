from datetime import datetime
from typing import Any, Dict, List, Optional
import uuid
from pydantic import BaseModel, EmailStr, Field


class OrganizationUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=200)
    industry: Optional[str] = None
    website: Optional[str] = None
    size: Optional[str] = None
    settings_json: Optional[Dict[str, Any]] = None


class OrganizationResponse(BaseModel):
    id: uuid.UUID
    name: str
    slug: str
    industry: Optional[str]
    website: Optional[str]
    size: Optional[str]
    subscription_tier: str
    is_active: bool
    settings_json: Dict[str, Any]
    created_at: datetime

    model_config = {"from_attributes": True}


class InviteMemberRequest(BaseModel):
    email: EmailStr
    full_name: str = Field(min_length=2, max_length=150)
    role: str = Field(pattern="^(company_admin|recruiter|hiring_manager)$")
    password: str = Field(min_length=8, max_length=128)


class UpdateMemberRoleRequest(BaseModel):
    role: str = Field(pattern="^(company_admin|recruiter|hiring_manager)$")
    is_active: Optional[bool] = None


class MemberResponse(BaseModel):
    id: uuid.UUID
    user_id: uuid.UUID
    email: EmailStr
    full_name: str
    role: str
    is_active: bool
    created_at: datetime


class AIProviderSettingsUpdate(BaseModel):
    primary_provider: Optional[str] = Field(default=None, pattern="^(gemini|openai|anthropic)$")
    flash_model: Optional[str] = None
    pro_model: Optional[str] = None
    fallback_provider: Optional[str] = None
    temperature: Optional[float] = Field(default=None, ge=0.0, le=1.0)
    enable_pro_for_complex: Optional[bool] = None
    custom_prompt_instructions: Optional[str] = None


class AIProviderSettingsResponse(BaseModel):
    primary_provider: str
    flash_model: str
    pro_model: str
    fallback_provider: Optional[str]
    temperature: float
    enable_pro_for_complex: bool
    custom_prompt_instructions: Optional[str]

    model_config = {"from_attributes": True}


class ActivityLogResponse(BaseModel):
    id: uuid.UUID
    actor_id: Optional[uuid.UUID]
    action: str
    resource_type: str
    resource_id: Optional[str]
    details: Dict[str, Any]
    created_at: datetime

    model_config = {"from_attributes": True}
