"""Validated workflow inputs and public status contracts."""
from enum import Enum
from typing import Literal
from uuid import UUID
from pydantic import BaseModel, Field, field_validator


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
    repository: str | None = Field(default=None, max_length=300)

    @field_validator("repository")
    @classmethod
    def github_repository(cls, value: str | None) -> str | None:
        """Accept a pasted GitHub link or owner/name; store owner/name."""
        if value is None or not value.strip():
            return None
        from .github_app import parse_repository

        return parse_repository(value)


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
