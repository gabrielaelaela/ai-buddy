"""Public HTTP request/response models."""

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, computed_field


RequestStatus = Literal["pending", "approved", "rejected", "cancelled"]


class CreateTimeOffRequest(BaseModel):
    user_id: int = Field(gt=0)
    date: date


class DecideTimeOffRequest(BaseModel):
    manager_id: int = Field(gt=0)
    decision: Literal["approved", "rejected"]


class CancelTimeOffRequest(BaseModel):
    user_id: int = Field(gt=0)


class TimeOffRequestResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    request_id: int
    user_id: int
    manager_id: int
    date: date
    status: RequestStatus
    created_at: datetime
    updated_at: datetime

    @computed_field
    @property
    def request_url(self) -> str:
        """Relative URL pointing to the request's current status."""
        return f"/api/time-off/requests/{self.request_id}"
