import uuid
from typing import Optional
from sqlalchemy import Boolean, ForeignKey, Index, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, GUID, TimestampMixin


class ActivityLog(Base, TimestampMixin):
    __tablename__ = "activity_logs"
    __table_args__ = (
        Index("ix_activity_org_created", "organization_id", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(GUID(), primary_key=True, default=uuid.uuid4)
    organization_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        GUID(), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=True, index=True
    )
    actor_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        GUID(), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    action: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    resource_type: Mapped[str] = mapped_column(String(80), nullable=False)
    resource_id: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    details: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    ip_address: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)


class AIProviderSetting(Base, TimestampMixin):
    __tablename__ = "ai_provider_settings"

    id: Mapped[uuid.UUID] = mapped_column(GUID(), primary_key=True, default=uuid.uuid4)
    organization_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), ForeignKey("organizations.id", ondelete="CASCADE"), unique=True, nullable=False, index=True
    )
    primary_provider: Mapped[str] = mapped_column(String(50), default="gemini", nullable=False)
    flash_model: Mapped[str] = mapped_column(String(100), default="gemini-2.5-flash", nullable=False)
    pro_model: Mapped[str] = mapped_column(String(100), default="gemini-2.5-pro", nullable=False)
    fallback_provider: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    temperature: Mapped[float] = mapped_column(default=0.1, nullable=False)
    enable_pro_for_complex: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    custom_prompt_instructions: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
