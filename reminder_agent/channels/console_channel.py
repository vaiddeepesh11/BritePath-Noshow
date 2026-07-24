"""Console channel — the safe, always-available dry-run transport.

Prints the reminder that *would* be sent. This is what runs out of the box
when no Twilio/SMTP credentials are configured, so the agent is safe to
demo and test without contacting real patients.
"""

from __future__ import annotations

from .base import Channel, SendResult
from ..models import Patient


class ConsoleChannel(Channel):
    name = "console"

    def available(self) -> bool:
        return True

    def can_reach(self, patient: Patient) -> bool:
        return True

    def send(self, patient: Patient, subject: str, body: str) -> SendResult:
        target = patient.phone or patient.email or "(no contact on file)"
        print("-" * 60)
        print(f"[DRY-RUN reminder] to {patient.full_name} <{target}>")
        if subject:
            print(f"Subject: {subject}")
        print(body)
        print("-" * 60)
        return SendResult(ok=True, detail=f"console dry-run to {target}")
