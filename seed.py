"""Demo data so the agent can be exercised end-to-end without a real EHR.

Appointments are placed relative to a reference time so that several of them
fall inside the reminder windows and immediately trigger reminders on the next
`run`.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Tuple

from reminder_agent.database import Database
from reminder_agent.models import Appointment, AppointmentStatus, Patient


def seed_demo_data(db: Database, reference: datetime) -> Tuple[int, int]:
    patients = [
        Patient(None, "Ava", "Nguyen", phone="+15550100001", email="ava@example.com"),
        Patient(None, "Marcus", "Bell", phone="+15550100002", preferred_channel="sms"),
        Patient(None, "Priya", "Shah", email="priya@example.com",
                preferred_channel="email"),
        Patient(None, "Diego", "Ramos", phone="+15550100004", email="diego@example.com"),
        # Opted out — should always be skipped.
        Patient(None, "Nora", "Klein", phone="+15550100005", opted_out=True),
        # No contact info on file — nothing to reach them on.
        Patient(None, "Sam", "Torres"),
    ]
    patient_ids = [db.add_patient(p) for p in patients]

    # (patient index, hours from reference, provider, reason)
    plan = [
        (0, 2, "Dr. Okafor", "Follow-up"),        # within 2h tier
        (1, 20, "Dr. Lin", "Physical"),           # within 24h tier
        (2, 30, "Dr. Okafor", "Lab review"),      # within 72h tier
        (3, 70, "Dr. Patel", "Consultation"),     # within 72h tier
        (4, 5, "Dr. Lin", "Follow-up"),           # opted out
        (5, 6, "Dr. Patel", "Intake"),            # no contact info
        (0, 200, "Dr. Okafor", "Annual"),         # far out, no reminder yet
    ]

    appt_count = 0
    for pidx, hours, provider, reason in plan:
        db.add_appointment(
            Appointment(
                id=None,
                patient_id=patient_ids[pidx],
                provider=provider,
                location="BritePath Main Clinic, Suite 200",
                scheduled_for=reference + timedelta(hours=hours),
                status=AppointmentStatus.SCHEDULED,
                reason=reason,
            )
        )
        appt_count += 1

    return len(patient_ids), appt_count
