"""Validated workflow inputs and public status contracts."""
from enum import Enum
from typing import Literal
from uuid import UUID
from pydantic import BaseModel, Field


class RunStatus(str, Enum):
    CREATED = "created"
    ANALYZING = "analyzing"
    AWAITING_APPROVAL = "awaiting_approval"
    APPROVED = "approved"
    REJECTED = "rejected"
    FAILED = "failed"


class StartRun(BaseModel):
    prd: str = Field(min_length=1, max_length=50000)
    framework: Literal["playwright", "cypress", "selenium"] = "playwright"
    repository: str | None = Field(default=None, max_length=250)


class Approval(BaseModel):
    approved: bool
    reason: str | None = Field(default=None, max_length=500)


class RunView(BaseModel):
    id: UUID
    status: RunStatus
    framework: Literal["playwright", "cypress", "selenium"]
    repository: str | None = None
    requirements: list[str] = Field(default_factory=list)
    error: str | None = None
