"""Reminder message templates.

Templates are tone-adjusted per cadence tier: the further out the reminder,
the softer the call to action. SMS bodies are kept short; email includes a
subject line.
"""

from __future__ import annotations

from datetime import datetime
from typing import Tuple

from .config import Config
from .models import Appointment, Patient


def _humanize_offset(offset_hours: int) -> str:
    if offset_hours % 24 == 0 and offset_hours >= 24:
        days = offset_hours // 24
        return "tomorrow" if days == 1 else f"in {days} days"
    if offset_hours == 1:
        return "in 1 hour"
    return f"in {offset_hours} hours"


def render(
    config: Config,
    patient: Patient,
    appt: Appointment,
    offset_hours: int,
) -> Tuple[str, str]:
    """Return (subject, body) for a reminder at the given cadence tier."""
    when: datetime = appt.scheduled_for
    when_str = when.strftime("%A, %b %-d at %-I:%M %p") if hasattr(when, "strftime") else str(when)
    relative = _humanize_offset(offset_hours)

    reason = f" ({appt.reason})" if appt.reason else ""

    subject = f"Reminder: your {config.clinic_name} appointment {relative}"

    body = (
        f"Hi {patient.first_name}, this is a reminder from {config.clinic_name}.\n"
        f"You have an appointment with {appt.provider}{reason}\n"
        f"{when_str} at {appt.location}.\n\n"
        f"Reply {config.reply_confirm_keyword} to confirm or "
        f"{config.reply_cancel_keyword} to cancel/reschedule.\n"
        f"Questions? Call us at {config.clinic_phone}."
    )
    return subject, body
