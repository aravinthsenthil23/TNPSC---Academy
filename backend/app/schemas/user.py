"""Student self-service profile and active session schemas."""

from datetime import datetime
import uuid

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.models.user import PreferredLanguage
from app.schemas.auth import NotificationPreferences


class UserSelfUpdateRequest(BaseModel):
    """Permitted self-service profile updates."""

    full_name: str | None = Field(default=None, min_length=2, max_length=150)
    email: EmailStr | None = None
    mobile_number: str | None = Field(default=None, min_length=10, max_length=20)
    district: str | None = Field(default=None, max_length=100)
    target_examination_id: uuid.UUID | None = None
    preferred_language: PreferredLanguage | None = None
    notification_preferences: NotificationPreferences | None = None


class ActiveSessionRead(BaseModel):
    """Active refresh session displayed to the user or admin."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    device_information: str | None = None
    ip_address: str | None = None
    remember_me: bool
    expires_at: datetime
    last_used_at: datetime | None = None
    created_at: datetime
    is_current: bool = False
