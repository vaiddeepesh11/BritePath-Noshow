"""Email channel via SMTP (standard library ``smtplib``)."""

from __future__ import annotations

import smtplib
from email.message import EmailMessage

from .base import Channel, SendResult
from ..models import Patient


class EmailChannel(Channel):
    name = "email"

    def available(self) -> bool:
        return self.config.email_configured

    def can_reach(self, patient: Patient) -> bool:
        return bool(patient.email)

    def send(self, patient: Patient, subject: str, body: str) -> SendResult:
        if not self.available():
            return SendResult(ok=False, detail="email not configured")
        if not patient.email:
            return SendResult(ok=False, detail="patient has no email address")

        msg = EmailMessage()
        msg["From"] = self.config.smtp_from_email
        msg["To"] = patient.email
        msg["Subject"] = subject or f"Appointment reminder — {self.config.clinic_name}"
        msg.set_content(body)

        try:
            with smtplib.SMTP(
                self.config.smtp_host, self.config.smtp_port, timeout=15
            ) as server:
                if self.config.smtp_use_tls:
                    server.starttls()
                if self.config.smtp_username:
                    server.login(
                        self.config.smtp_username, self.config.smtp_password
                    )
                server.send_message(msg)
            return SendResult(ok=True, detail=f"email to {patient.email}")
        except Exception as exc:  # pragma: no cover - network
            return SendResult(ok=False, detail=f"smtp error: {exc}")
