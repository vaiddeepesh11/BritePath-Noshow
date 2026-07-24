"""SQLite persistence layer.

Kept intentionally small and dependency-free (stdlib ``sqlite3``) so the agent
can run anywhere. Datetimes are stored as ISO-8601 strings in UTC-naive form;
the caller is responsible for passing consistent (local clinic) times.
"""

from __future__ import annotations

import sqlite3
from datetime import datetime
from typing import List, Optional

from .models import (
    Appointment,
    AppointmentStatus,
    Patient,
    Reminder,
    ReminderStatus,
)

_ISO = "%Y-%m-%d %H:%M:%S"


def _dt(value: str) -> datetime:
    return datetime.strptime(value, _ISO)


def _s(value: datetime) -> str:
    return value.strftime(_ISO)


SCHEMA = """
CREATE TABLE IF NOT EXISTS patients (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    first_name TEXT NOT NULL,
    last_name TEXT NOT NULL,
    phone TEXT,
    email TEXT,
    opted_out INTEGER NOT NULL DEFAULT 0,
    preferred_channel TEXT
);

CREATE TABLE IF NOT EXISTS appointments (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    patient_id INTEGER NOT NULL REFERENCES patients(id),
    provider TEXT NOT NULL,
    location TEXT NOT NULL,
    scheduled_for TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'scheduled',
    reason TEXT DEFAULT ''
);

CREATE TABLE IF NOT EXISTS reminders (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    appointment_id INTEGER NOT NULL REFERENCES appointments(id),
    offset_hours INTEGER NOT NULL,
    channel TEXT NOT NULL,
    status TEXT NOT NULL,
    scheduled_at TEXT NOT NULL,
    sent_at TEXT,
    detail TEXT DEFAULT '',
    -- A given appointment gets at most one reminder per cadence tier.
    UNIQUE(appointment_id, offset_hours)
);

CREATE INDEX IF NOT EXISTS idx_appt_scheduled ON appointments(scheduled_for);
CREATE INDEX IF NOT EXISTS idx_reminder_appt ON reminders(appointment_id);
"""


class Database:
    def __init__(self, path: str):
        self.path = path
        self.conn = sqlite3.connect(path)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA foreign_keys = ON")
        self.conn.executescript(SCHEMA)
        self.conn.commit()

    def close(self) -> None:
        self.conn.close()

    # ------------------------------------------------------------------ #
    # Patients
    # ------------------------------------------------------------------ #
    def add_patient(self, patient: Patient) -> int:
        cur = self.conn.execute(
            """INSERT INTO patients
               (first_name, last_name, phone, email, opted_out, preferred_channel)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (
                patient.first_name,
                patient.last_name,
                patient.phone,
                patient.email,
                int(patient.opted_out),
                patient.preferred_channel,
            ),
        )
        self.conn.commit()
        return int(cur.lastrowid)

    def get_patient(self, patient_id: int) -> Optional[Patient]:
        row = self.conn.execute(
            "SELECT * FROM patients WHERE id = ?", (patient_id,)
        ).fetchone()
        return self._patient(row) if row else None

    def set_opt_out(self, patient_id: int, opted_out: bool) -> None:
        self.conn.execute(
            "UPDATE patients SET opted_out = ? WHERE id = ?",
            (int(opted_out), patient_id),
        )
        self.conn.commit()

    @staticmethod
    def _patient(row: sqlite3.Row) -> Patient:
        return Patient(
            id=row["id"],
            first_name=row["first_name"],
            last_name=row["last_name"],
            phone=row["phone"],
            email=row["email"],
            opted_out=bool(row["opted_out"]),
            preferred_channel=row["preferred_channel"],
        )

    # ------------------------------------------------------------------ #
    # Appointments
    # ------------------------------------------------------------------ #
    def add_appointment(self, appt: Appointment) -> int:
        cur = self.conn.execute(
            """INSERT INTO appointments
               (patient_id, provider, location, scheduled_for, status, reason)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (
                appt.patient_id,
                appt.provider,
                appt.location,
                _s(appt.scheduled_for),
                appt.status.value,
                appt.reason,
            ),
        )
        self.conn.commit()
        return int(cur.lastrowid)

    def get_appointment(self, appointment_id: int) -> Optional[Appointment]:
        row = self.conn.execute(
            "SELECT * FROM appointments WHERE id = ?", (appointment_id,)
        ).fetchone()
        return self._appointment(row) if row else None

    def set_appointment_status(
        self, appointment_id: int, status: AppointmentStatus
    ) -> None:
        self.conn.execute(
            "UPDATE appointments SET status = ? WHERE id = ?",
            (status.value, appointment_id),
        )
        self.conn.commit()

    def appointments_between(
        self, start: datetime, end: datetime
    ) -> List[Appointment]:
        """Active appointments scheduled within [start, end]."""
        rows = self.conn.execute(
            """SELECT * FROM appointments
               WHERE scheduled_for BETWEEN ? AND ?
                 AND status IN ('scheduled', 'confirmed')
               ORDER BY scheduled_for""",
            (_s(start), _s(end)),
        ).fetchall()
        return [self._appointment(r) for r in rows]

    def all_appointments(self) -> List[Appointment]:
        rows = self.conn.execute(
            "SELECT * FROM appointments ORDER BY scheduled_for"
        ).fetchall()
        return [self._appointment(r) for r in rows]

    @staticmethod
    def _appointment(row: sqlite3.Row) -> Appointment:
        return Appointment(
            id=row["id"],
            patient_id=row["patient_id"],
            provider=row["provider"],
            location=row["location"],
            scheduled_for=_dt(row["scheduled_for"]),
            status=AppointmentStatus(row["status"]),
            reason=row["reason"] or "",
        )

    # ------------------------------------------------------------------ #
    # Reminders
    # ------------------------------------------------------------------ #
    def reminder_exists(self, appointment_id: int, offset_hours: int) -> bool:
        row = self.conn.execute(
            """SELECT 1 FROM reminders
               WHERE appointment_id = ? AND offset_hours = ?
                 AND status IN ('sent', 'skipped')""",
            (appointment_id, offset_hours),
        ).fetchone()
        return row is not None

    def record_reminder(self, reminder: Reminder) -> int:
        cur = self.conn.execute(
            """INSERT OR REPLACE INTO reminders
               (appointment_id, offset_hours, channel, status, scheduled_at,
                sent_at, detail)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (
                reminder.appointment_id,
                reminder.offset_hours,
                reminder.channel,
                reminder.status.value,
                _s(reminder.scheduled_at),
                _s(reminder.sent_at) if reminder.sent_at else None,
                reminder.detail,
            ),
        )
        self.conn.commit()
        return int(cur.lastrowid)

    def reminders_for(self, appointment_id: int) -> List[Reminder]:
        rows = self.conn.execute(
            "SELECT * FROM reminders WHERE appointment_id = ? ORDER BY offset_hours DESC",
            (appointment_id,),
        ).fetchall()
        return [self._reminder(r) for r in rows]

    def sent_reminder_count(self) -> int:
        row = self.conn.execute(
            "SELECT COUNT(*) AS n FROM reminders WHERE status = 'sent'"
        ).fetchone()
        return int(row["n"])

    @staticmethod
    def _reminder(row: sqlite3.Row) -> Reminder:
        return Reminder(
            id=row["id"],
            appointment_id=row["appointment_id"],
            offset_hours=row["offset_hours"],
            channel=row["channel"],
            status=ReminderStatus(row["status"]),
            scheduled_at=_dt(row["scheduled_at"]),
            sent_at=_dt(row["sent_at"]) if row["sent_at"] else None,
            detail=row["detail"] or "",
        )
