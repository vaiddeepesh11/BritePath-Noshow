"""Common channel interface."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from ..config import Config
from ..models import Patient


@dataclass
class SendResult:
    ok: bool
    detail: str = ""


class Channel:
    """Base class for a delivery transport (SMS, email, console, ...)."""

    name: str = "base"

    def __init__(self, config: Config):
        self.config = config

    def available(self) -> bool:
        """Whether the channel is configured and usable."""
        return False

    def can_reach(self, patient: Patient) -> bool:
        """Whether this patient has the contact info this channel needs."""
        return False

    def send(self, patient: Patient, subject: str, body: str) -> SendResult:
        raise NotImplementedError

    @staticmethod
    def _address(patient: Patient) -> Optional[str]:
        return None
