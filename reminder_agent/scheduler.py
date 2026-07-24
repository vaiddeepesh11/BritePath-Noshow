"""Decide which reminders are due right now.

This module holds the pure decision logic (no I/O), which makes it easy to
unit-test. Given the current time and the configured cadence, it figures out
which appointments have crossed a reminder threshold that hasn't been sent yet.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import List

from .config import Config
from .database import Database
from .models import Appointment


@dataclass
class DueReminder:
    appointment: Appointment
    offset_hours: int


def due_reminders(
    db: Database, config: Config, now: datetime
) -> List[DueReminder]:
    """Return the reminders that should be sent as of ``now``.

    A reminder for tier ``offset_hours`` is due when the appointment is within
    that many hours of ``now`` (i.e. we've entered the window) but still far
    enough out to respect the minimum lead time, and no reminder for that tier
    has already been sent.
    """
    if not config.reminder_offsets_hours:
        return []

    # We only need to look at appointments between now and the widest window.
    max_offset = max(config.reminder_offsets_hours)
    window_end = now + timedelta(hours=max_offset)
    min_lead = timedelta(minutes=config.min_lead_minutes)

    due: List[DueReminder] = []
    for appt in db.appointments_between(now, window_end):
        time_until = appt.scheduled_for - now
        if time_until < min_lead:
            continue

        # The only reminder worth sending is the closest (smallest) tier the
        # appointment has entered. Larger tiers we've already passed are moot —
        # if the agent started late, we don't retroactively blast every tier.
        qualifying = [
            offset
            for offset in sorted(config.reminder_offsets_hours)
            if time_until <= timedelta(hours=offset)
        ]
        if not qualifying:
            continue

        current_tier = qualifying[0]
        # If the current (most-urgent) tier already went out, there's nothing
        # left to do — don't fall back to a larger, already-passed tier.
        if not db.reminder_exists(appt.id, current_tier):
            due.append(DueReminder(appointment=appt, offset_hours=current_tier))
    return due
