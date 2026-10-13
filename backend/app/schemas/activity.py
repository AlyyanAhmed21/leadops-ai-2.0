
from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


ManualActivityType = Literal["call", "email", "meeting", "note"]


class ActivityCreate(BaseModel):
    type: ManualActivityType
    description: str = Field(min_length=1, max_length=2000)
    metadata_json: dict | None = None


class ActivityRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    lead_id: UUID
    type: str
    description: str
    metadata_json: dict | None
    created_at: datetime
