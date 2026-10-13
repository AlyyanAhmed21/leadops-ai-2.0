from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.lead import json_type


class QualificationResult(Base):
    __tablename__ = "qualification_results"

    id: Mapped[uuid.UUID] = mapped_column(
        primary_key=True, default=uuid.uuid4
    )

    lead_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("leads.id", ondelete="CASCADE"),
        nullable=False,
    )

    model: Mapped[str] = mapped_column(String(100), nullable=False)
    prompt_version: Mapped[str] = mapped_column(
        String(50), nullable=False
    )

    idempotency_key: Mapped[str | None] = mapped_column(
    String(255),
    nullable=True,
    unique=True,
    )
    request_hash: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
    )

    budget_score: Mapped[int] = mapped_column(Integer, nullable=False)
    authority_score: Mapped[int] = mapped_column(Integer, nullable=False)
    need_score: Mapped[int] = mapped_column(Integer, nullable=False)
    timeline_score: Mapped[int] = mapped_column(Integer, nullable=False)
    total_score: Mapped[int] = mapped_column(Integer, nullable=False)

    tier: Mapped[str] = mapped_column(String(10), nullable=False)
    reasoning: Mapped[str | None] = mapped_column(Text)
    evidence: Mapped[dict[str, Any]] = mapped_column(
        json_type, nullable=False, default=dict
    )
    confidence: Mapped[Decimal | None] = mapped_column(Numeric(4, 3))

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    lead: Mapped["Lead"] = relationship(
        back_populates="qualification_results"
    )

    __table_args__ = (
        CheckConstraint(
            "budget_score BETWEEN 0 AND 25",
            name="ck_qualification_budget_range",
        ),
        CheckConstraint(
            "authority_score BETWEEN 0 AND 25",
            name="ck_qualification_authority_range",
        ),
        CheckConstraint(
            "need_score BETWEEN 0 AND 25",
            name="ck_qualification_need_range",
        ),
        CheckConstraint(
            "timeline_score BETWEEN 0 AND 25",
            name="ck_qualification_timeline_range",
        ),
        CheckConstraint(
            "total_score BETWEEN 0 AND 100",
            name="ck_qualification_total_range",
        ),
        CheckConstraint(
            "total_score = budget_score + authority_score "
            "+ need_score + timeline_score",
            name="ck_qualification_total_matches_components",
        ),
        CheckConstraint(
            "tier IN ('hot', 'warm', 'cold')",
            name="ck_qualification_tier",
        ),
        CheckConstraint(
            "confidence IS NULL OR "
            "(confidence >= 0 AND confidence <= 1)",
            name="ck_qualification_confidence_range",
        ),
        Index("ix_qualification_lead_created", "lead_id", "created_at"),
    )