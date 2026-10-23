from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    Text,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


json_type = JSON().with_variant(JSONB(), "postgresql")


class Lead(Base):
    __tablename__ = "leads"

    id: Mapped[uuid.UUID] = mapped_column(
        primary_key=True, default=uuid.uuid4
    )

    first_name: Mapped[str | None] = mapped_column(String(100))
    last_name: Mapped[str | None] = mapped_column(String(100))
    email: Mapped[str | None] = mapped_column(String(320))
    company: Mapped[str | None] = mapped_column(String(200))
    job_title: Mapped[str | None] = mapped_column(String(150))
    phone: Mapped[str | None] = mapped_column(String(40))
    website: Mapped[str | None] = mapped_column(Text)

    source: Mapped[str] = mapped_column(
        String(50), nullable=False, default="manual"
    )
    source_ref: Mapped[str | None] = mapped_column(Text)
    qualification_notes: Mapped[str | None] = mapped_column(Text)

    status: Mapped[str] = mapped_column(
        String(30), nullable=False, default="new"
    )
    score: Mapped[int | None] = mapped_column(Integer)
    tier: Mapped[str | None] = mapped_column(String(10))

    last_contacted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True)
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )

    qualification_results: Mapped[list["QualificationResult"]] = relationship(
        back_populates="lead",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="desc(QualificationResult.created_at)",
    )

    activities: Mapped[list["LeadActivity"]] = relationship(
        back_populates="lead",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="desc(LeadActivity.created_at)",
    )

    __table_args__ = (
        CheckConstraint(
            "status IN ('new', 'enriched', 'qualified', 'contacted', "
            "'replied', 'meeting_booked', 'converted', "
            "'disqualified', 'archived')",
            name="ck_leads_status",
        ),
        CheckConstraint(
            "score IS NULL OR (score >= 0 AND score <= 100)",
            name="ck_leads_score_range",
        ),
        CheckConstraint(
            "tier IS NULL OR tier IN ('hot', 'warm', 'cold')",
            name="ck_leads_tier",
        ),
        Index("ix_leads_status", "status"),
        Index("ix_leads_tier", "tier"),
        Index("ix_leads_created_at", "created_at"),
        Index(
            "uq_leads_normalized_email",
            func.lower(func.trim(email)),
            unique=True,
            postgresql_where=text("email IS NOT NULL"),
        ),
    )