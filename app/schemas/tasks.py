from datetime import UTC, datetime
from typing import Annotated

from pydantic import (
    AwareDatetime, BaseModel, ConfigDict, Field, StrictBool, StringConstraints,
    field_validator, model_validator,
)

from app.schemas.accounts import Input, Name

Title = Annotated[str, StringConstraints(
    strip_whitespace=True, min_length=1, max_length=200
)]
Priority = Annotated[int, Field(strict=True, ge=1, le=5)]
CategoryId = Annotated[int, Field(strict=True, gt=0, le=2**63 - 1)]
Description = Annotated[str, Field(max_length=4000)]


class CategoryIn(Input):
    name: Name


class CategoryOut(BaseModel):
    id: int
    name: str


class TaskIn(Input):
    title: Title
    description: Description = ""
    category_id: CategoryId | None = None
    priority: Priority = 3
    due_at: AwareDatetime | None = None


class TaskPatch(Input):
    title: Title | None = None
    description: Description | None = None
    category_id: CategoryId | None = None
    priority: Priority | None = None
    due_at: AwareDatetime | None = None

    @model_validator(mode="after")
    def check_fields(self):
        if not self.model_fields_set:
            raise ValueError("Укажите хотя бы одно изменение")
        for field in self.model_fields_set - {"category_id", "due_at"}:
            if getattr(self, field) is None:
                raise ValueError(f"{field} нельзя очистить")
        return self


class Status(Input):
    done: StrictBool


class TaskOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    title: str
    description: str
    priority: int
    category_id: int | None
    due_at: datetime | None
    created_at: datetime
    completed_at: datetime | None
    done: bool

    @field_validator("due_at", "created_at", "completed_at", mode="before")
    @classmethod
    def from_unix_seconds(cls, value):
        # SQLite хранит секунды даже для дат, которые Pydantic
        # автоматически интерпретирует как миллисекунды.
        if isinstance(value, int):
            return datetime.fromtimestamp(value, tz=UTC)
        return value
