from datetime import datetime
from uuid import UUID
from pydantic import BaseModel, ConfigDict, Field

class QualificationJobCreate(BaseModel):
    request_id: str = Field(min_length=1, max_length=200)

class QualificationJobRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    lead_id: UUID
    request_id: str
    status: str
    attempt_count: int
    result_id: UUID | None
    last_error: str | None
    created_at: datetime
    updated_at: datetime
    started_at: datetime | None
    completed_at: datetime | None


class QualificationJobUpdate(BaseModel):
    status: str = Field(pattern=r"^(queued|running|succeeded|retryable|failed)$")
    last_error: str | None = Field(default=None, max_length=2000)
    result_id: UUID | None = None
    metadata_json: dict | None = None
