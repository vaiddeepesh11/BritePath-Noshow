"""SMS channel via the Twilio REST API.

Uses ``urllib`` from the standard library so there's no hard dependency on the
Twilio SDK. Falls back to unavailable when credentials aren't configured, in
which case the agent routes to the next channel in priority order.
"""

from __future__ import annotations

import json
import urllib.error
import urllib.parse
import urllib.request

from .base import Channel, SendResult
from ..models import Patient

_TWILIO_URL = "https://api.twilio.com/2010-04-01/Accounts/{sid}/Messages.json"


class SMSChannel(Channel):
    name = "sms"

    def available(self) -> bool:
        return self.config.sms_configured

    def can_reach(self, patient: Patient) -> bool:
        return bool(patient.phone)

    def send(self, patient: Patient, subject: str, body: str) -> SendResult:
        if not self.available():
            return SendResult(ok=False, detail="SMS not configured")
        if not patient.phone:
            return SendResult(ok=False, detail="patient has no phone number")

        url = _TWILIO_URL.format(sid=self.config.twilio_account_sid)
        payload = urllib.parse.urlencode(
            {
                "From": self.config.twilio_from_number,
                "To": patient.phone,
                "Body": body,
            }
        ).encode()

        auth = urllib.request.HTTPPasswordMgrWithDefaultRealm()
        auth.add_password(
            None,
            url,
            self.config.twilio_account_sid,
            self.config.twilio_auth_token,
        )
        opener = urllib.request.build_opener(
            urllib.request.HTTPBasicAuthHandler(auth)
        )
        req = urllib.request.Request(url, data=payload, method="POST")
        try:
            with opener.open(req, timeout=15) as resp:
                data = json.loads(resp.read().decode())
            return SendResult(ok=True, detail=f"twilio sid={data.get('sid', '?')}")
        except urllib.error.HTTPError as exc:  # pragma: no cover - network
            return SendResult(ok=False, detail=f"twilio HTTP {exc.code}: {exc.reason}")
        except Exception as exc:  # pragma: no cover - network
            return SendResult(ok=False, detail=f"twilio error: {exc}")
