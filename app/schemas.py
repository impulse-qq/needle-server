from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator

from .config import validate_tools


class CompleteRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    text: str = Field(min_length=1, max_length=1000)
    session_id: str | None = Field(default=None, max_length=128)
    tools: list[dict[str, Any]] | None = Field(default=None, max_length=64)

    @field_validator("tools")
    @classmethod
    def tools_must_be_valid(cls, value: list[dict[str, Any]] | None) -> list[dict[str, Any]] | None:
        if value is not None:
            validate_tools(value)
        return value


class CompleteResponse(BaseModel):
    intent: str | None = None
    arguments: dict[str, Any] = Field(default_factory=dict)
    confidence: float | None = None
    needs_clarification: bool = False
    reply: str | None = None
    raw: dict[str, Any] | None = None
