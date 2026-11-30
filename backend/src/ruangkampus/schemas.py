from datetime import date, datetime, time
from enum import Enum
from typing import Any, Literal
from uuid import UUID
import unicodedata

from pydantic import BaseModel, ConfigDict, EmailStr, Field, HttpUrl, TypeAdapter, field_validator, model_validator


class Role(str, Enum):
    STUDENT = "STUDENT"
    TU_ADMIN = "TU_ADMIN"


class ReservationStatus(str, Enum):
    PENDING = "PENDING"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    CANCELLED = "CANCELLED"
    COMPLETED = "COMPLETED"


class BaseOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class RegisterIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = Field(min_length=2, max_length=160)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    phone: str | None = Field(default=None, max_length=40)
    student_identifier: str = Field(min_length=3, max_length=50)


class LoginIn(BaseModel):
    identifier: str = Field(min_length=3, max_length=320)
    password: str = Field(min_length=1, max_length=128)

    @field_validator("identifier")
    @classmethod
    def clean_identifier(cls, value: str) -> str:
        return value.strip()


class UserOut(BaseOut):
    id: UUID
    name: str
    email: EmailStr
    student_identifier: str | None
    phone: str | None
    profile_image_url: str | None
    # Public API labels match the existing frontend AuthContext contract.
    # Database/authorization values remain STUDENT and TU_ADMIN internally.
    role: str
    account_status: str
    created_at: datetime

    @field_validator("role", mode="before")
    @classmethod
    def map_internal_role_to_client_label(cls, value):
        mapping = {"STUDENT": "Student", "TU_ADMIN": "Staff Sekretariat"}
        if value in mapping:
            return mapping[value]
        if value in mapping.values() or value == "TU/Admin":
            return "Staff Sekretariat"
        raise ValueError("Unsupported account role")


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int
    user: UserOut


class ProfileUpdateIn(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=160)
    email: EmailStr | None = Field(default=None, max_length=320)
    phone: str | None = Field(default=None, max_length=40)
    profile_image_url: HttpUrl | None = None

    @model_validator(mode="after")
    def required_profile_fields_cannot_be_null(self):
        for field_name in ("name", "email"):
            if field_name in self.model_fields_set and getattr(self, field_name) is None:
                raise ValueError(f"{field_name} cannot be null")
        return self


class PasswordChangeIn(BaseModel):
    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=8, max_length=128)


class ForgotPasswordIn(BaseModel):
    email: EmailStr


class ResetPasswordIn(BaseModel):
    token: str = Field(min_length=32, max_length=256)
    new_password: str = Field(min_length=8, max_length=128)


class UserStatusUpdateIn(BaseModel):
    account_status: str = Field(pattern="^(ACTIVE|DISABLED)$")


class UserRoleUpdateIn(BaseModel):
    role: Role


class OperatingWindow(BaseModel):
    start: time
    end: time

    @model_validator(mode="after")
    def validate_window(self):
        if self.end <= self.start:
            raise ValueError("Operating-hour end must be later than start")
        return self


def validate_room_photo_url_value(value: str | None) -> str | None:
    if value is None:
        return None
    cleaned = value.strip()
    if not cleaned:
        return None
    if cleaned.startswith("/media/rooms/"):
        filename = cleaned.removeprefix("/media/rooms/")
        if (
            not filename
            or "/" in filename
            or "\\" in filename
            or filename in {".", ".."}
            or not filename.replace("-", "").replace("_", "").replace(".", "").isalnum()
        ):
            raise ValueError("photo_url must reference a valid room media file")
        return cleaned
    try:
        return str(TypeAdapter(HttpUrl).validate_python(cleaned))
    except Exception:
        raise ValueError("photo_url must be an HTTP(S) URL or /media/rooms/<filename>") from None


class RoomCreateIn(BaseModel):
    room_name: str = Field(min_length=2, max_length=160)
    room_code: str | None = Field(default=None, max_length=80)
    building: str = Field(min_length=1, max_length=160)
    faculty: str | None = Field(default=None, max_length=160)
    floor: str | None = Field(default=None, max_length=40)
    location_description: str | None = Field(default=None, max_length=500)
    capacity: int = Field(gt=0, le=10000)
    description: str | None = Field(default=None, max_length=5000)
    facilities: list[str] = Field(default_factory=list, max_length=100)
    operating_hours: dict[str, list[OperatingWindow]] = Field(default_factory=dict)
    room_status: str = Field(default="ACTIVE", pattern="^(ACTIVE|INACTIVE|MAINTENANCE)$")
    photo_url: str | None = Field(default=None, max_length=2048)

    @field_validator("photo_url")
    @classmethod
    def validate_photo_url(cls, value):
        return validate_room_photo_url_value(value)

    @field_validator("facilities")
    @classmethod
    def clean_facilities(cls, values):
        cleaned = list(dict.fromkeys(item.strip() for item in values if item.strip()))
        if len(cleaned) > 100:
            raise ValueError("At most 100 facilities are allowed")
        return cleaned

    @field_validator("operating_hours")
    @classmethod
    def validate_days(cls, value):
        allowed = {"monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"}
        unknown = set(value) - allowed
        if unknown:
            raise ValueError(f"Unsupported operating-hours day keys: {', '.join(sorted(unknown))}")
        return value


class RoomUpdateIn(BaseModel):
    room_name: str | None = Field(default=None, min_length=2, max_length=160)
    room_code: str | None = Field(default=None, max_length=80)
    building: str | None = Field(default=None, min_length=1, max_length=160)
    faculty: str | None = Field(default=None, max_length=160)
    floor: str | None = Field(default=None, max_length=40)
    location_description: str | None = Field(default=None, max_length=500)
    capacity: int | None = Field(default=None, gt=0, le=10000)
    description: str | None = Field(default=None, max_length=5000)
    facilities: list[str] | None = Field(default=None, max_length=100)
    operating_hours: dict[str, list[OperatingWindow]] | None = None
    room_status: str | None = Field(default=None, pattern="^(ACTIVE|INACTIVE|MAINTENANCE)$")
    photo_url: str | None = Field(default=None, max_length=2048)

    @field_validator("photo_url")
    @classmethod
    def validate_photo_url(cls, value):
        return validate_room_photo_url_value(value)

    @model_validator(mode="after")
    def non_nullable_fields_cannot_be_null(self):
        for field_name in ("room_name", "building", "capacity", "facilities", "operating_hours", "room_status"):
            if field_name in self.model_fields_set and getattr(self, field_name) is None:
                raise ValueError(f"{field_name} cannot be null")
        return self


class RoomBulkStatusUpdateIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    room_ids: list[UUID] = Field(min_length=1, max_length=100)
    room_status: str = Field(pattern="^(ACTIVE|INACTIVE|MAINTENANCE)$")

    @field_validator("room_ids")
    @classmethod
    def room_ids_must_be_unique(cls, values):
        if len(values) != len(set(values)):
            raise ValueError("room_ids must not contain duplicates")
        return values


class RoomBulkOperatingHoursUpdateIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    room_ids: list[UUID] = Field(min_length=1, max_length=100)
    operating_hours: dict[str, list[OperatingWindow]] = Field(min_length=1, max_length=7)

    @field_validator("room_ids")
    @classmethod
    def room_ids_must_be_unique(cls, values):
        if len(values) != len(set(values)):
            raise ValueError("room_ids must not contain duplicates")
        return values

    @field_validator("operating_hours")
    @classmethod
    def validate_operating_days(cls, value):
        allowed = {"monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"}
        unknown = set(value) - allowed
        if unknown:
            raise ValueError(f"Unsupported operating-hours day keys: {', '.join(sorted(unknown))}")
        if any(not windows for windows in value.values()):
            raise ValueError("Every selected day must contain at least one operating window")
        return value


class RoomBulkDeleteIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    room_ids: list[UUID] = Field(min_length=1, max_length=100)

    @field_validator("room_ids")
    @classmethod
    def room_ids_must_be_unique(cls, values):
        if len(values) != len(set(values)):
            raise ValueError("room_ids must not contain duplicates")
        return values


class RoomOut(BaseOut):
    id: UUID
    room_name: str
    room_code: str | None
    building: str
    faculty: str | None
    floor: str | None
    location_description: str | None
    capacity: int
    capacity_estimate: str | None
    description: str | None
    facilities: list[str]
    operating_hours: dict[str, Any]
    room_status: str
    photo_url: str | None
    created_at: datetime
    updated_at: datetime


class AvailabilityIn(BaseModel):
    date: date
    start_time: time
    end_time: time
    participant_count: int = Field(gt=0)

    @model_validator(mode="after")
    def validate_period(self):
        if self.end_time <= self.start_time:
            raise ValueError("end_time must be later than start_time; overnight bookings are not supported")
        return self


class AvailabilityOut(BaseModel):
    room_id: UUID
    available: bool
    reasons: list[str]
    checked_at: datetime


class ReservationCreateIn(AvailabilityIn):
    room_id: UUID
    purpose: str = Field(min_length=3, max_length=240)
    notes: str | None = Field(default=None, max_length=5000)


class ReservationRejectIn(BaseModel):
    rejection_reason: str = Field(min_length=3, max_length=2000)


class ReservationCancelIn(BaseModel):
    reason: str | None = Field(default=None, max_length=2000)


class ReservationRoomOut(BaseOut):
    id: UUID
    room_name: str
    building: str
    capacity: int
    photo_url: str | None


class ReservationOut(BaseOut):
    id: UUID
    user_id: UUID
    room_id: UUID
    purpose: str
    reservation_date: date
    start_time: time
    end_time: time
    participant_count: int
    notes: str | None
    status: ReservationStatus
    admin_id: UUID | None
    rejection_reason: str | None
    submitted_at: datetime
    approved_at: datetime | None
    cancelled_at: datetime | None
    cancellation_reason: str | None
    cancelled_by_id: UUID | None
    updated_at: datetime
    room: ReservationRoomOut | None = None


class ScheduleCreateIn(BaseModel):
    room_id: UUID
    course_name: str = Field(min_length=2, max_length=200)
    schedule_date: date | None = None
    day_of_week: int | None = Field(default=None, ge=0, le=6)
    start_time: time
    end_time: time
    data_source: str = Field(default="ADMIN_MANUAL", min_length=2, max_length=240)

    @model_validator(mode="after")
    def validate_schedule(self):
        if (self.schedule_date is None) == (self.day_of_week is None):
            raise ValueError("Provide exactly one of schedule_date or day_of_week (Monday=0)")
        if self.end_time <= self.start_time:
            raise ValueError("end_time must be later than start_time")
        return self


class ScheduleOut(BaseOut):
    id: UUID
    room_id: UUID
    course_name: str
    schedule_date: date | None
    day_of_week: int | None
    start_time: time
    end_time: time
    schedule_status: str
    data_source: str
    last_updated_at: datetime


class UnavailabilityCreateIn(BaseModel):
    room_id: UUID
    unavailable_date: date
    start_time: time
    end_time: time
    reason: str = Field(min_length=3, max_length=240)

    @model_validator(mode="after")
    def validate_window(self):
        if self.end_time <= self.start_time:
            raise ValueError("end_time must be later than start_time")
        return self


class NotificationOut(BaseOut):
    id: UUID
    notification_type: str
    title: str
    message: str
    read_at: datetime | None
    delivery_status: str
    email_delivery_status: str
    email_sent_at: datetime | None
    created_at: datetime


class PageMeta(BaseModel):
    page: int
    limit: int
    total: int
    total_pages: int


def serialize_room(room) -> dict:
    return RoomOut.model_validate(room).model_dump(mode="json")


def serialize_reservation(reservation) -> dict:
    return ReservationOut.model_validate(reservation).model_dump(mode="json")


class ScheduleImportCommitIn(BaseModel):
    batch_id: UUID


class AlternativeSlotsIn(BaseModel):
    date: date
    duration_minutes: int = Field(ge=15, le=480)
    participant_count: int = Field(gt=0, le=10000)
    room_id: UUID | None = None
    faculty: str | None = Field(default=None, max_length=160)
    building: str | None = Field(default=None, max_length=160)
    facilities: list[str] = Field(default_factory=list, max_length=25)
    search_terms: list[str] = Field(default_factory=list, max_length=10)
    preferred_start_time: time | None = None
    search_days: int = Field(default=7, ge=0, le=14)
    slot_step_minutes: int = Field(default=30, ge=5, le=120)
    limit: int = Field(default=10, ge=1, le=50)


class AssistantChatSlots(BaseModel):
    """Structured filters extracted by the current deterministic room-search flow."""

    model_config = ConfigDict(populate_by_name=True)

    faculty: str | None = None
    building: str | None = None
    min_capacity: int | None = None
    facilities: list[str] = Field(default_factory=list)
    requested_date: date | None = Field(default=None, alias="date")
    start_time: time | None = None
    end_time: time | None = None
    participant_count: int = 1
    search_terms: list[str] = Field(default_factory=list)


class AssistantChatStructuredData(BaseModel):
    """Backend facts returned by allowlisted assistant functions."""

    rooms: list[RoomOut] = Field(default_factory=list)
    alternative_slots: list[dict[str, Any]] = Field(default_factory=list)
    reservations: list[dict[str, Any]] = Field(default_factory=list)
    filters: AssistantChatSlots


class AssistantTextCorrection(BaseModel):
    """Traceable deterministic text correction; confidence is intentionally unset."""

    original_token: str
    normalized_token: str
    correction_type: str
    source: str
    confidence: float | None = Field(default=None, ge=0, le=1)


class AssistantNormalizationResult(BaseModel):
    """Typed normalization result consumed by the deterministic ROOM_SEARCH parser."""

    raw_text: str
    normalized_text: str
    tokens: list[str] = Field(default_factory=list)
    normalized_tokens: list[str] = Field(default_factory=list)
    filler_tokens: list[str] = Field(default_factory=list)
    corrections: list[AssistantTextCorrection] = Field(default_factory=list)
    unknown_tokens: list[str] = Field(default_factory=list)
    normalization_applied: bool = False
    parser_text: str = ""


class AssistantChatResponseData(BaseModel):
    """Structured inner response; existing legacy fields remain present."""

    assistant_name: str = "RUKKA AI"
    message: str
    conversation_id: UUID | None = None
    intent: Literal["ROOM_SEARCH", "ROOM_AVAILABILITY", "ALTERNATIVE_SLOTS", "ROOM_DETAIL", "RESERVATION_HELP", "MY_RESERVATIONS", "RESERVATION_STATUS", "RESERVATION_CREATE_PREVIEW", "RESERVATION_CANCEL_PREVIEW", "FAQ", "SMALLTALK", "OUT_OF_SCOPE"]
    slots: AssistantChatSlots
    confidence: float | None = Field(default=None, ge=0, le=1)
    confidence_basis: Literal["RULE_HEURISTIC", "AI_FALLBACK"] | None = None
    missing_fields: list[str] = Field(default_factory=list)
    requires_clarification: bool = False
    clarification_message: str | None = None
    result_type: Literal["ROOMS_FOUND", "ALTERNATIVE_SLOTS", "RESERVATIONS_FOUND", "ROOM_DETAILS", "NO_RESULTS"]
    requires_confirmation: bool = False
    data: AssistantChatStructuredData
    normalization: AssistantNormalizationResult | None = None

    # Backward-compatible fields consumed by the current frontend.
    engine: Literal["RULE_BASED", "HYBRID"]
    filters: dict[str, Any]
    rooms: list[RoomOut] = Field(default_factory=list)
    alternative_slots: list[dict[str, Any]] = Field(default_factory=list)
    follow_up_questions: list[str] = Field(default_factory=list)
    reservation_action: Literal["NOT_CREATED"]
    privacy: str


class AssistantContextMessage(BaseModel):
    """One bounded, client-held conversation turn; raw history is not persisted by the API."""

    model_config = ConfigDict(extra="forbid")

    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=1200)

    @field_validator("content", mode="before")
    @classmethod
    def clean_context_content(cls, value: Any) -> Any:
        if not isinstance(value, str):
            return value
        normalized = unicodedata.normalize("NFKC", value)
        cleaned = "".join(
            char for char in normalized
            if unicodedata.category(char) != "Cf"
            and (unicodedata.category(char) != "Cc" or char in "\n\r\t")
        ).strip()
        if not cleaned:
            raise ValueError("context content cannot be blank")
        return cleaned
class AssistantChatIn(BaseModel):
    message: str = Field(min_length=1, max_length=1000)
    # Opaque ID for short-lived structured room-search slots, not raw chat history.
    conversation_id: UUID | None = None
    # Up to ten prior turns are sent transiently by the current browser tab.
    context: list[AssistantContextMessage] = Field(default_factory=list, max_length=10)
    faculty: str | None = Field(default=None, max_length=160)
    building: str | None = Field(default=None, max_length=160)
    min_capacity: int | None = Field(default=None, ge=1, le=10000)
    facilities: list[str] = Field(default_factory=list, max_length=25)
    requested_date: date | None = Field(default=None, alias="date")
    start_time: time | None = None
    end_time: time | None = None
    participant_count: int = Field(default=1, ge=1, le=10000)

    @field_validator("message", mode="before")
    @classmethod
    def normalize_assistant_message(cls, value: Any) -> Any:
        if not isinstance(value, str):
            return value
        normalized = unicodedata.normalize("NFKC", value)
        normalized = "".join(
            char for char in normalized
            if unicodedata.category(char) != "Cf"
            and (unicodedata.category(char) != "Cc" or char in "\n\r\t")
        )
        return normalized.strip()

    @model_validator(mode="after")
    def validate_optional_time_filter(self):
        has_any_time = self.requested_date is not None or self.start_time is not None or self.end_time is not None
        if has_any_time and not (self.requested_date is not None and self.start_time is not None and self.end_time is not None):
            raise ValueError("date, start_time, and end_time must be supplied together")
        if self.start_time is not None and self.end_time is not None and self.end_time <= self.start_time:
            raise ValueError("end_time must be later than start_time")
        return self
class AssistantFeedbackIn(BaseModel):
    """Feedback is limited to allowlisted codes; never accepts a raw message or free text."""

    intent: Literal[
        "ROOM_SEARCH",
        "ROOM_AVAILABILITY",
        "ALTERNATIVE_SLOTS",
        "ROOM_DETAIL",
        "RESERVATION_HELP",
        "MY_RESERVATIONS",
        "RESERVATION_STATUS",
        "RESERVATION_CREATE_PREVIEW",
        "RESERVATION_CANCEL_PREVIEW",
        "FAQ",
        "SMALLTALK",
        "OUT_OF_SCOPE",
    ]
    rating: Literal["HELPFUL", "NOT_HELPFUL"]
    reason_code: Literal[
        "TOO_FORMAL",
        "TOO_LONG",
        "TOO_SHORT",
        "WRONG_INTENT",
        "WRONG_NORMALIZATION",
        "RESULTS_NOT_RELEVANT",
        "OTHER",
    ] | None = None

    @model_validator(mode="after")
    def validate_feedback_reason(self):
        if self.rating == "NOT_HELPFUL" and self.reason_code is None:
            raise ValueError("A reason_code is required for not-helpful feedback")
        if self.rating == "HELPFUL" and self.reason_code is not None:
            raise ValueError("Helpful feedback cannot include a negative reason_code")
        return self
