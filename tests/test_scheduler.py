"""Tests for the pure reminder-scheduling logic."""

from __future__ import annotations

from datetime import datetime, timedelta

from reminder_agent.config import Config
from reminder_agent.database import Database
from reminder_agent.models import Appointment, AppointmentStatus, Patient
from reminder_agent.scheduler import due_reminders


def make_db() -> Database:
    return Database(":memory:")


def base_config() -> Config:
    cfg = Config()
    cfg.reminder_offsets_hours = [72, 24, 2]
    cfg.min_lead_minutes = 15
    return cfg


def add_appt(db: Database, when: datetime, status=AppointmentStatus.SCHEDULED) -> int:
    pid = db.add_patient(Patient(None, "Test", "Patient", phone="+15550000000"))
    return db.add_appointment(
        Appointment(None, pid, "Dr. X", "Clinic", when, status, "Checkup")
    )


def test_reminder_due_within_window():
    db = make_db()
    now = datetime(2026, 7, 24, 9, 0, 0)
    add_appt(db, now + timedelta(hours=1, minutes=30))  # inside 2h tier
    due = due_reminders(db, base_config(), now)
    assert len(due) == 1
    assert due[0].offset_hours == 2


def test_no_reminder_when_too_far_out():
    db = make_db()
    now = datetime(2026, 7, 24, 9, 0, 0)
    add_appt(db, now + timedelta(hours=100))  # beyond widest 72h window
    assert due_reminders(db, base_config(), now) == []


def test_respects_min_lead_time():
    db = make_db()
    now = datetime(2026, 7, 24, 9, 0, 0)
    add_appt(db, now + timedelta(minutes=5))  # inside min lead -> too late
    assert due_reminders(db, base_config(), now) == []


def test_picks_most_urgent_tier_first():
    db = make_db()
    now = datetime(2026, 7, 24, 9, 0, 0)
    # 20 hours out: crosses 72h and 24h tiers, closest is 24h.
    add_appt(db, now + timedelta(hours=20))
    due = due_reminders(db, base_config(), now)
    assert len(due) == 1
    assert due[0].offset_hours == 24


def test_already_sent_tier_not_repeated():
    from reminder_agent.models import Reminder, ReminderStatus

    db = make_db()
    now = datetime(2026, 7, 24, 9, 0, 0)
    appt_id = add_appt(db, now + timedelta(hours=1, minutes=30))
    db.record_reminder(
        Reminder(None, appt_id, 2, "sms", ReminderStatus.SENT,
                 now + timedelta(hours=1, minutes=30), now, "ok")
    )
    assert due_reminders(db, base_config(), now) == []


def test_cancelled_appointment_ignored():
    db = make_db()
    now = datetime(2026, 7, 24, 9, 0, 0)
    add_appt(db, now + timedelta(hours=1), status=AppointmentStatus.CANCELLED)
    assert due_reminders(db, base_config(), now) == []
