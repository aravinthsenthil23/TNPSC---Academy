"""Shared API and provider payloads."""

import re
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field, field_validator, model_validator

Label = Literal["A", "B", "C", "D", "E"]
QUESTION_PREFIX = re.compile(r"^\s*(\d{1,3})[.)]\s+")


def strip_question_prefix(text: str, question_number: int) -> str:
    """Remove OCR labels that duplicate the separately stored question number."""
    remaining = text
    while (match := QUESTION_PREFIX.match(remaining)) and int(match[1]) == question_number:
        remaining = remaining[match.end():]
    return remaining if remaining.strip() else text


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

    @model_validator(mode="after")
    def normalize_question_text(self):
        self.question_text = strip_question_prefix(self.question_text, self.question_number)
        return self


class PaperChunk(BaseModel):
    questions: list[Extracted]


class StartTest(BaseModel):
    document_id: UUID
    title: str | None = Field(default=None, min_length=1, max_length=255)
    duration_minutes: int | None = Field(default=None, ge=0, le=1440)


class RenameHistoryItem(BaseModel):
    name: str = Field(min_length=1, max_length=255)

    @field_validator("name", mode="before")
    @classmethod
    def trim_name(cls, name):
        return name.strip() if isinstance(name, str) else name


class SaveResponse(BaseModel):
    selected_option: Label | None
    marked_for_review: bool


class ResearchAnswer(BaseModel):
    correct_option: Label | None = None
    confidence: float = Field(default=0, ge=0, le=100)
    explanation: str = Field(default="", max_length=4000)
    supporting_sources: list[int] = Field(default_factory=list)


class EvidenceResearchAnswer(ResearchAnswer):
    evidence_quote: str = Field(default="", max_length=600)


class BatchedResearchAnswer(EvidenceResearchAnswer):
    item: int = Field(ge=0, strict=True)


class BatchedResearchAnswers(BaseModel):
    answers: list[BatchedResearchAnswer]
