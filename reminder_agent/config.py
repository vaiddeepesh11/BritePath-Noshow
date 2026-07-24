"""Configuration for the reminder agent.

All settings are read from environment variables so no secrets live in the
repo. Copy ``.env.example`` to ``.env`` and fill in real values for
production; with nothing set, the agent runs safely in ``console`` (dry-run)
mode and prints reminders instead of sending them.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import List


def _load_dotenv(path: str = ".env") -> None:
    """Minimal .env loader (no third-party dependency required)."""
    if not os.path.exists(path):
        return
    with open(path, "r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, _, value = line.partition("=")
            key = key.strip()
            value = value.strip().strip('"').strip("'")
            os.environ.setdefault(key, value)


_load_dotenv()


def _int_list(raw: str) -> List[int]:
    return [int(x) for x in raw.split(",") if x.strip()]


@dataclass
class Config:
    # --- Clinic identity (appears in reminder messages) ---
    clinic_name: str = os.environ.get("CLINIC_NAME", "BritePath Medical")
    clinic_phone: str = os.environ.get("CLINIC_PHONE", "(555) 010-2200")
    reply_confirm_keyword: str = os.environ.get("CONFIRM_KEYWORD", "YES")
    reply_cancel_keyword: str = os.environ.get("CANCEL_KEYWORD", "CANCEL")

    # --- Storage ---
    database_path: str = os.environ.get("BRITEPATH_DB", "britepath.db")

    # --- Reminder cadence ---
    # Hours-before-appointment at which a reminder should go out. A separate
    # reminder is sent for each tier the appointment passes through.
    reminder_offsets_hours: List[int] = field(
        default_factory=lambda: _int_list(
            os.environ.get("REMINDER_OFFSETS_HOURS", "72,24,2")
        )
    )
    # Don't send a reminder for a tier if we're already within this many
    # minutes of the appointment (avoids a "reminder" arriving after it starts).
    min_lead_minutes: int = int(os.environ.get("MIN_LEAD_MINUTES", "15"))

    # --- Channel selection ---
    # Preferred channels in priority order. The agent uses the first channel
    # the patient has contact info for. Valid: sms, email, console.
    channel_priority: List[str] = field(
        default_factory=lambda: [
            c.strip()
            for c in os.environ.get("CHANNEL_PRIORITY", "sms,email,console").split(",")
            if c.strip()
        ]
    )

    # --- Twilio (SMS) ---
    twilio_account_sid: str = os.environ.get("TWILIO_ACCOUNT_SID", "")
    twilio_auth_token: str = os.environ.get("TWILIO_AUTH_TOKEN", "")
    twilio_from_number: str = os.environ.get("TWILIO_FROM_NUMBER", "")

    # --- SMTP (Email) ---
    smtp_host: str = os.environ.get("SMTP_HOST", "")
    smtp_port: int = int(os.environ.get("SMTP_PORT", "587"))
    smtp_username: str = os.environ.get("SMTP_USERNAME", "")
    smtp_password: str = os.environ.get("SMTP_PASSWORD", "")
    smtp_from_email: str = os.environ.get("SMTP_FROM_EMAIL", "appointments@britepath.example")
    smtp_use_tls: bool = os.environ.get("SMTP_USE_TLS", "true").lower() == "true"

    @property
    def sms_configured(self) -> bool:
        return bool(
            self.twilio_account_sid
            and self.twilio_auth_token
            and self.twilio_from_number
        )

    @property
    def email_configured(self) -> bool:
        return bool(self.smtp_host and self.smtp_from_email)


def get_config() -> Config:
    return Config()
