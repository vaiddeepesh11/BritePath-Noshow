"""Message-delivery channels.

Each channel implements a common interface so the agent can pick whichever one
a patient is reachable on without caring about the transport details. The
``console`` channel is always available and is used as a safe fallback when no
real transport is configured.
"""

from __future__ import annotations

from typing import Dict, List

from ..config import Config
from .base import Channel, SendResult
from .console_channel import ConsoleChannel
from .email_channel import EmailChannel
from .sms_channel import SMSChannel


def build_channels(config: Config) -> Dict[str, Channel]:
    """Instantiate every channel; unconfigured ones report unavailable."""
    return {
        "sms": SMSChannel(config),
        "email": EmailChannel(config),
        "console": ConsoleChannel(config),
    }


def resolve_channels(config: Config) -> List[str]:
    """The channel priority list, always ending in the console fallback."""
    order = list(config.channel_priority)
    if "console" not in order:
        order.append("console")
    return order


__all__ = [
    "Channel",
    "SendResult",
    "ConsoleChannel",
    "EmailChannel",
    "SMSChannel",
    "build_channels",
    "resolve_channels",
]
