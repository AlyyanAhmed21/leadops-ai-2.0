
from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field


LeadStatus = Literal[
    "new",
    "enriched",
    "qualified",
    "contacted",
    "replied",
    "meeting_booked",
    "converted",
    "disqualified",
    "archived",
]

LeadTier = Literal["hot", "warm", "cold"]


class LeadCreate(BaseModel):
    first_name: str = Field(min_length=1, max_length=100)
    last_name: str | None = Field(default=None, max_length=100)
    email: EmailStr
    company: str | None = Field(default=None, max_length=200)
    job_title: str | None = Field(default=None, max_length=150)
    phone: str | None = Field(default=None, max_length=40)
    website: str | None = Field(default=None, max_length=500)
    source: str = Field(default="manual", max_length=50)
    source_ref: str | None = None
    qualification_notes: str | None = Field(default=None, max_length=12000)


class LeadRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    first_name: str | None
    last_name: str | None
    email: str | None
    company: str | None
    job_title: str | None
    phone: str | None
    website: str | None
    source: str
    source_ref: str | None
    qualification_notes: str | None = None
    status: str
    score: int | None
    tier: str | None
    last_contacted_at: datetime | None
    created_at: datetime
    updated_at: datetime


class LeadUpdate(BaseModel):
    first_name: str | None = Field(
        default=None, min_length=1, max_length=100
    )
    last_name: str | None = Field(default=None, max_length=100)
    email: EmailStr | None = None
    company: str | None = Field(default=None, max_length=200)
    job_title: str | None = Field(default=None, max_length=150)
    phone: str | None = Field(default=None, max_length=40)
    website: str | None = Field(default=None, max_length=500)
    status: LeadStatus | None = None
    qualification_notes: str | None = Field(default=None, max_length=12000)
