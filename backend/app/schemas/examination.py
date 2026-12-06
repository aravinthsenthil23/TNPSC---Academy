"""Target examination and platform configuration schemas."""

import uuid

from pydantic import BaseModel, ConfigDict, Field


class TargetExaminationRead(BaseModel):
    """Database-configurable TNPSC examination option."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    code: str
    name_en: str
    name_ta: str
    description_en: str | None = None
    description_ta: str | None = None
    is_active: bool
    display_order: int


class TargetExaminationCreate(BaseModel):
    """Admin payload to add a target examination track."""

    code: str = Field(min_length=2, max_length=40)
    name_en: str = Field(min_length=2, max_length=120)
    name_ta: str = Field(min_length=2, max_length=120)
    description_en: str | None = None
    description_ta: str | None = None
    display_order: int = 10


class PlatformSettingRead(BaseModel):
    """Public/admin platform setting value."""

    key: str
    value: str


class PlatformSettingUpdate(BaseModel):
    """Update a platform configuration setting."""

    value: str = Field(max_length=1000)
