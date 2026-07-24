"""Data models for patients, appointments, and reminders."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from enum import Enum
from typing import Optional


class AppointmentStatus(str, Enum):
    SCHEDULED = "scheduled"
    CONFIRMED = "confirmed"
    CANCELLED = "cancelled"
    COMPLETED = "completed"
    NO_SHOW = "no_show"


class ReminderStatus(str, Enum):
    PENDING = "pending"
    SENT = "sent"
    FAILED = "failed"
    SKIPPED = "skipped"


@dataclass
class Patient:
    id: Optional[int]
    first_name: str
    last_name: str
    phone: Optional[str] = None
    email: Optional[str] = None
    # Patients who opt out must never be contacted (TCPA / HIPAA hygiene).
    opted_out: bool = False
    preferred_channel: Optional[str] = None

    @property
    def full_name(self) -> str:
        return f"{self.first_name} {self.last_name}".strip()


@dataclass
class Appointment:
    id: Optional[int]
    patient_id: int
    provider: str
    location: str
    scheduled_for: datetime
    status: AppointmentStatus = AppointmentStatus.SCHEDULED
    reason: str = ""

    @property
    def is_active(self) -> bool:
        """Only active appointments should receive reminders."""
        return self.status in (
            AppointmentStatus.SCHEDULED,
            AppointmentStatus.CONFIRMED,
        )


@dataclass
class Reminder:
    id: Optional[int]
    appointment_id: int
    offset_hours: int
    channel: str
    status: ReminderStatus
    scheduled_at: datetime
    sent_at: Optional[datetime] = None
    detail: str = ""
