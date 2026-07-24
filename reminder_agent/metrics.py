"""No-show rate reporting.

The whole point of the agent is to move this number, so make it easy to see.
"""

from __future__ import annotations

from dataclasses import dataclass

from .database import Database
from .models import AppointmentStatus


@dataclass
class NoShowReport:
    total: int
    completed: int
    no_show: int
    cancelled: int
    confirmed: int
    scheduled: int
    reminders_sent: int

    @property
    def attended(self) -> int:
        return self.completed

    @property
    def no_show_rate(self) -> float:
        """No-shows as a share of appointments that were meant to happen
        (completed + no_show). Cancellations are excluded since a cancelled
        slot can be rebooked and isn't a no-show."""
        denom = self.completed + self.no_show
        return (self.no_show / denom) if denom else 0.0

    @property
    def confirmation_rate(self) -> float:
        denom = self.total - self.cancelled
        return (self.confirmed / denom) if denom else 0.0

    def render(self) -> str:
        pct = f"{self.no_show_rate * 100:.1f}%"
        conf = f"{self.confirmation_rate * 100:.1f}%"
        return (
            "BritePath no-show report\n"
            "------------------------\n"
            f"Total appointments : {self.total}\n"
            f"Completed          : {self.completed}\n"
            f"No-shows           : {self.no_show}\n"
            f"Cancelled          : {self.cancelled}\n"
            f"Confirmed (upcoming): {self.confirmed}\n"
            f"Still scheduled    : {self.scheduled}\n"
            f"Reminders sent     : {self.reminders_sent}\n"
            "------------------------\n"
            f"No-show rate       : {pct}\n"
            f"Confirmation rate  : {conf}"
        )


def build_report(db: Database) -> NoShowReport:
    counts = {status: 0 for status in AppointmentStatus}
    appts = db.all_appointments()
    for appt in appts:
        counts[appt.status] += 1
    return NoShowReport(
        total=len(appts),
        completed=counts[AppointmentStatus.COMPLETED],
        no_show=counts[AppointmentStatus.NO_SHOW],
        cancelled=counts[AppointmentStatus.CANCELLED],
        confirmed=counts[AppointmentStatus.CONFIRMED],
        scheduled=counts[AppointmentStatus.SCHEDULED],
        reminders_sent=db.sent_reminder_count(),
    )
