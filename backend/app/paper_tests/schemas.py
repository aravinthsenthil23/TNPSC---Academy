"""Shared API and provider payloads."""

from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field, field_validator

Label = Literal["A", "B", "C", "D", "E"]


class Option(BaseModel):
    label: Label
    text: str = Field(min_length=1, max_length=8000)


class QuestionEdit(BaseModel):
    question_text: str = Field(min_length=1, max_length=24000)
    options: list[Option] = Field(max_length=5)

    @field_validator("options")
    @classmethod
    def unique_options(cls, options: list[Option]) -> list[Option]:
        if len({option.label for option in options}) != len(options):
            raise ValueError("Option labels must be unique")
        return sorted(options, key=lambda option: option.label)


class Extracted(QuestionEdit):
    question_number: int = Field(ge=1)
    section_title: str | None = None
    page_number: int | None = None
    extraction_confidence: float = Field(default=65, ge=0, le=100)


class PaperChunk(BaseModel):
    questions: list[Extracted]


class StartTest(BaseModel):
    document_id: UUID
    title: str | None = Field(default=None, min_length=1, max_length=255)
    duration_minutes: int | None = Field(default=None, ge=0, le=1440)


class SaveResponse(BaseModel):
    selected_option: Label | None
    marked_for_review: bool


class ResearchAnswer(BaseModel):
    correct_option: Label | None = None
    confidence: float = Field(default=0, ge=0, le=100)
    explanation: str = Field(default="", max_length=4000)
    supporting_sources: list[int] = Field(default_factory=list)
