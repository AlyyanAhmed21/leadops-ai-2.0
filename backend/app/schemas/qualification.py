from datetime import datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class QualificationResultCreate(BaseModel):
    model: str = Field(min_length=1, max_length=100)
    prompt_version: str = Field(min_length=1, max_length=50)

    budget_score: int = Field(ge=0, le=25)
    authority_score: int = Field(ge=0, le=25)
    need_score: int = Field(ge=0, le=25)
    timeline_score: int = Field(ge=0, le=25)

    summary: str = Field(min_length=1)
    red_flags: list[str] | str = Field(default_factory=list)
    talking_points: list[str] = Field(default_factory=list, max_length=3)
    evidence: dict[str, Any] = Field(default_factory=dict)
    confidence: float | None = Field(default=None, ge=0, le=1)


class QualificationResultRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    lead_id: UUID
    model: str
    prompt_version: str
    budget_score: int
    authority_score: int
    need_score: int
    timeline_score: int
    total_score: int
    tier: str
    reasoning: str | None
    evidence: dict[str, Any] | None
    confidence: Decimal | None
    created_at: datetime