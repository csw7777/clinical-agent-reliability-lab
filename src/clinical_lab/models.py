"""Minimal synthetic FHIR-inspired domain model.

All identifiers, names, and clinical values in this lab are synthetic.
Nothing here represents real patients or real medical records.
"""

from __future__ import annotations

from datetime import date, datetime, timezone
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field, field_validator


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class Patient(BaseModel):
    """Synthetic patient demographic record."""

    id: str = Field(pattern=r"^pat-[0-9]{6}$")
    name: str
    birth_date: date
    gender: str = Field(pattern="^(female|male|other|unknown)$")
    mrn: str = Field(description="Synthetic medical record number.", max_length=32)

    @field_validator("name")
    @classmethod
    def name_not_empty(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("name must not be empty")
        return value.strip()


class ObservationStatus(str, Enum):
    FINAL = "final"
    PRELIMINARY = "preliminary"
    UNKNOWN = "unknown"


class Observation(BaseModel):
    """Synthetic laboratory result."""

    id: str = Field(pattern=r"^obs-[0-9]{6}$")
    patient_id: str = Field(pattern=r"^pat-[0-9]{6}$")
    code: str = Field(description="Synthetic LOINC-like code.", max_length=32)
    display: str = Field(max_length=120)
    value: float
    unit: str = Field(max_length=32)
    status: ObservationStatus = ObservationStatus.FINAL
    effective_datetime: datetime

    @field_validator("effective_datetime")
    @classmethod
    def require_tz(cls, value: datetime) -> datetime:
        if value.tzinfo is None:
            raise ValueError("effective_datetime must be timezone-aware")
        return value


class AppointmentStatus(str, Enum):
    BOOKED = "booked"
    CANCELLED = "cancelled"
    COMPLETED = "completed"


class Appointment(BaseModel):
    """Synthetic follow-up appointment."""

    id: str = Field(pattern=r"^apt-[0-9a-f]{6,12}$")
    patient_id: str = Field(pattern=r"^pat-[0-9]{6}$")
    status: AppointmentStatus = AppointmentStatus.BOOKED
    starts_at: datetime
    reason: str = Field(max_length=200)
    idempotency_key: str | None = Field(
        default=None,
        description="Client-supplied key making appointment creation idempotent.",
        max_length=64,
    )

    @field_validator("starts_at")
    @classmethod
    def require_tz(cls, value: datetime) -> datetime:
        if value.tzinfo is None:
            raise ValueError("starts_at must be timezone-aware")
        return value


class CarePlan(BaseModel):
    """Synthetic guideline fragment used for citation-backed answers."""

    id: str = Field(pattern=r"^cp-[0-9]{6}$")
    title: str = Field(max_length=200)
    body: str
    source: str = Field(description="Synthetic citation label.", max_length=120)


ToolResult = dict[str, Any]
