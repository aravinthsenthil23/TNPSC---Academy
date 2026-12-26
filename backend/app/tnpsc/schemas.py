"""Validated bilingual payloads shared by Gemini and JSONL importers."""

from typing import Literal
from pydantic import BaseModel, ConfigDict, Field


class BilingualText(BaseModel):
    model_config = ConfigDict(extra="ignore")
    en: str | None = None
    ta: str | None = None


class ExtractedQuestion(BaseModel):
    model_config = ConfigDict(extra="ignore")
    q_no: int | None = Field(default=None, ge=1)
    section: str | None = None
    subject_unit: str | None = None
    question: BilingualText
    options: dict[Literal["A", "B", "C", "D"], BilingualText] = Field(default_factory=dict)
    ticked_option: Literal["A", "B", "C", "D"] | None = None
    confidence_notes: list[str] = Field(default_factory=list)


class ChunkExtractionResult(BaseModel):
    questions: list[ExtractedQuestion] = Field(default_factory=list)
