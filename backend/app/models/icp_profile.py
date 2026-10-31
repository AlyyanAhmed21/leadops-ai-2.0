from datetime import datetime
from typing import Any

from sqlalchemy import JSON, DateTime, String, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class ICPProfile(Base):
    """Workspace-wide qualification guidance used by the workflow."""

    __tablename__ = "icp_profiles"

    key: Mapped[str] = mapped_column(String(40), primary_key=True, default="default")
    name: Mapped[str] = mapped_column(String(120), nullable=False, default="Default ICP")
    criteria: Mapped[dict[str, Any]] = mapped_column(
        JSON().with_variant(JSONB(), "postgresql"), nullable=False, default=dict
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )
