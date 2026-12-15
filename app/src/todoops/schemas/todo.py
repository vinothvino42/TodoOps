from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field, field_validator


class TodoCreate(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    description: str | None = None
    completed: bool = False
    notes: str = Field(min_length=1)


class TodoUpdate(BaseModel):
    """Partial update: only the fields sent in the request are changed."""

    title: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = None
    completed: bool | None = None
    notes: str | None = Field(default=None, min_length=1)

    @field_validator("title", "completed", "notes", mode="before")
    @classmethod
    def not_null(cls, value: Any) -> Any:
        if value is None:
            raise ValueError("cannot be null")
        return value


class TodoRead(BaseModel):
    id: int
    title: str
    description: str | None
    completed: bool
    notes: str
    created_at: datetime
    updated_at: datetime
