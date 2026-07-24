"""The reminder agent: ties storage, scheduling, and channels together."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import List, Optional

from . import templates
from .channels import build_channels, resolve_channels
from .config import Config, get_config
from .database import Database
from .models import (
    Appointment,
    AppointmentStatus,
    Patient,
    Reminder,
    ReminderStatus,
)
from .scheduler import DueReminder, due_reminders


@dataclass
class RunReport:
    sent: int = 0
    skipped: int = 0
    failed: int = 0
    lines: List[str] = field(default_factory=list)

    def summary(self) -> str:
        return (
            f"{self.sent} sent, {self.skipped} skipped, {self.failed} failed"
        )


class ReminderAgent:
    def __init__(self, config: Optional[Config] = None, db: Optional[Database] = None):
        self.config = config or get_config()
        self.db = db or Database(self.config.database_path)
        self.channels = build_channels(self.config)
        self.priority = resolve_channels(self.config)

    # ------------------------------------------------------------------ #
    def close(self) -> None:
        self.db.close()

    def _pick_channel(self, patient: Patient):
        """First available channel (respecting patient preference) that can
        reach this patient."""
        order = list(self.priority)
        if patient.preferred_channel and patient.preferred_channel in self.channels:
            order = [patient.preferred_channel] + [
                c for c in order if c != patient.preferred_channel
            ]
        for name in order:
            channel = self.channels.get(name)
            if channel and channel.available() and channel.can_reach(patient):
                return channel
        return None

    # ------------------------------------------------------------------ #
    def run_once(self, now: Optional[datetime] = None) -> RunReport:
        """Send every reminder that is due as of ``now`` (defaults to now)."""
        now = now or datetime.now()
        report = RunReport()

        for item in due_reminders(self.db, self.config, now):
            self._process(item, now, report)
        return report

    def _process(self, item: DueReminder, now: datetime, report: RunReport) -> None:
        appt = item.appointment
        patient = self.db.get_patient(appt.patient_id)

        if patient is None:
            report.failed += 1
            report.lines.append(f"appt {appt.id}: patient not found")
            self._record(appt, item.offset_hours, "unknown", ReminderStatus.FAILED,
                         now, "patient not found")
            return

        if patient.opted_out:
            report.skipped += 1
            report.lines.append(f"{patient.full_name}: opted out")
            self._record(appt, item.offset_hours, "none", ReminderStatus.SKIPPED,
                         now, "patient opted out")
            return

        channel = self._pick_channel(patient)
        if channel is None:
            report.skipped += 1
            report.lines.append(f"{patient.full_name}: no reachable channel")
            self._record(appt, item.offset_hours, "none", ReminderStatus.SKIPPED,
                         now, "no reachable channel")
            return

        subject, body = templates.render(
            self.config, patient, appt, item.offset_hours
        )
        result = channel.send(patient, subject, body)

        if result.ok:
            report.sent += 1
            report.lines.append(
                f"{patient.full_name}: {item.offset_hours}h reminder via "
                f"{channel.name} ({result.detail})"
            )
            self._record(appt, item.offset_hours, channel.name,
                         ReminderStatus.SENT, now, result.detail)
        else:
            report.failed += 1
            report.lines.append(
                f"{patient.full_name}: FAILED via {channel.name} ({result.detail})"
            )
            self._record(appt, item.offset_hours, channel.name,
                         ReminderStatus.FAILED, now, result.detail)

    def _record(
        self,
        appt: Appointment,
        offset_hours: int,
        channel: str,
        status: ReminderStatus,
        now: datetime,
        detail: str,
    ) -> None:
        self.db.record_reminder(
            Reminder(
                id=None,
                appointment_id=appt.id,
                offset_hours=offset_hours,
                channel=channel,
                status=status,
                scheduled_at=appt.scheduled_for,
                sent_at=now if status == ReminderStatus.SENT else None,
                detail=detail,
            )
        )

    # ------------------------------------------------------------------ #
    # Patient replies (confirm / cancel). In production these would be driven
    # by an inbound SMS/email webhook; here they're exposed as methods + CLI.
    # ------------------------------------------------------------------ #
    def handle_reply(self, appointment_id: int, text: str) -> str:
        appt = self.db.get_appointment(appointment_id)
        if appt is None:
            return f"No appointment #{appointment_id}."
        word = text.strip().upper()
        if word == self.config.reply_confirm_keyword.upper():
            self.db.set_appointment_status(appointment_id, AppointmentStatus.CONFIRMED)
            return f"Appointment #{appointment_id} confirmed."
        if word == self.config.reply_cancel_keyword.upper():
            self.db.set_appointment_status(appointment_id, AppointmentStatus.CANCELLED)
            return f"Appointment #{appointment_id} cancelled."
        return (
            f"Unrecognized reply '{text}'. Expected "
            f"{self.config.reply_confirm_keyword} or {self.config.reply_cancel_keyword}."
        )
