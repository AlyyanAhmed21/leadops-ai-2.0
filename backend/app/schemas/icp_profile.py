from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class ICPProfileUpdate(BaseModel):
    name: str = Field(default="Default ICP", min_length=1, max_length=120)
    criteria: dict[str, Any] = Field(default_factory=dict)


class ICPProfileRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    key: str
    name: str
    criteria: dict[str, Any]
    updated_at: datetime
