#!/usr/bin/env python3
"""Command-line interface for the BritePath reminder agent.

Examples
--------
    python cli.py seed                 # load demo patients + appointments
    python cli.py run                  # send all reminders due right now
    python cli.py run --loop 300       # run forever, every 5 minutes
    python cli.py reply 3 YES          # patient confirmed appointment #3
    python cli.py status 3 no_show     # mark an appointment's outcome
    python cli.py report               # print the no-show metrics
    python cli.py list                 # list appointments + reminder state
"""

from __future__ import annotations

import argparse
import sys
import time
from datetime import datetime

from reminder_agent.agent import ReminderAgent
from reminder_agent.config import get_config
from reminder_agent.database import Database
from reminder_agent.metrics import build_report
from reminder_agent.models import AppointmentStatus
from seed import seed_demo_data


def cmd_seed(args: argparse.Namespace) -> int:
    config = get_config()
    db = Database(config.database_path)
    n_patients, n_appts = seed_demo_data(db, reference=datetime.now())
    print(f"Seeded {n_patients} patients and {n_appts} appointments into "
          f"{config.database_path}.")
    db.close()
    return 0


def cmd_run(args: argparse.Namespace) -> int:
    agent = ReminderAgent()
    _announce_mode(agent)
    try:
        if args.loop:
            print(f"Running reminder loop every {args.loop}s. Ctrl-C to stop.")
            while True:
                report = agent.run_once()
                stamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                print(f"[{stamp}] {report.summary()}")
                for line in report.lines:
                    print(f"    - {line}")
                time.sleep(args.loop)
        else:
            report = agent.run_once()
            print(report.summary())
            for line in report.lines:
                print(f"  - {line}")
    except KeyboardInterrupt:
        print("\nStopped.")
    finally:
        agent.close()
    return 0


def cmd_reply(args: argparse.Namespace) -> int:
    agent = ReminderAgent()
    print(agent.handle_reply(args.appointment_id, args.text))
    agent.close()
    return 0


def cmd_status(args: argparse.Namespace) -> int:
    config = get_config()
    db = Database(config.database_path)
    try:
        status = AppointmentStatus(args.status)
    except ValueError:
        valid = ", ".join(s.value for s in AppointmentStatus)
        print(f"Invalid status '{args.status}'. Valid: {valid}", file=sys.stderr)
        db.close()
        return 1
    db.set_appointment_status(args.appointment_id, status)
    print(f"Appointment #{args.appointment_id} marked {status.value}.")
    db.close()
    return 0


def cmd_report(args: argparse.Namespace) -> int:
    config = get_config()
    db = Database(config.database_path)
    print(build_report(db).render())
    db.close()
    return 0


def cmd_list(args: argparse.Namespace) -> int:
    config = get_config()
    db = Database(config.database_path)
    appts = db.all_appointments()
    if not appts:
        print("No appointments. Run `python cli.py seed` to load demo data.")
        db.close()
        return 0
    for appt in appts:
        patient = db.get_patient(appt.patient_id)
        name = patient.full_name if patient else f"patient#{appt.patient_id}"
        reminders = db.reminders_for(appt.id)
        sent = ", ".join(
            f"{r.offset_hours}h/{r.channel}/{r.status.value}" for r in reminders
        ) or "none"
        when = appt.scheduled_for.strftime("%Y-%m-%d %H:%M")
        print(f"#{appt.id:<3} {when}  {name:<20} {appt.status.value:<10} "
              f"[reminders: {sent}]")
    db.close()
    return 0


def _announce_mode(agent: ReminderAgent) -> None:
    active = [
        name for name in agent.priority
        if agent.channels.get(name) and agent.channels[name].available()
    ]
    real = [c for c in active if c != "console"]
    if real:
        print(f"Live channels enabled: {', '.join(real)} "
              f"(fallback: console dry-run).")
    else:
        print("No live channels configured — running in CONSOLE DRY-RUN mode "
              "(reminders are printed, not sent).")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="BritePath Medical automated appointment reminder agent."
    )
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("seed", help="Load demo patients and appointments.")

    p_run = sub.add_parser("run", help="Send all reminders currently due.")
    p_run.add_argument(
        "--loop", type=int, metavar="SECONDS",
        help="Run continuously, sleeping SECONDS between passes.",
    )

    p_reply = sub.add_parser("reply", help="Record a patient's reply.")
    p_reply.add_argument("appointment_id", type=int)
    p_reply.add_argument("text", help="e.g. YES or CANCEL")

    p_status = sub.add_parser("status", help="Set an appointment's outcome.")
    p_status.add_argument("appointment_id", type=int)
    p_status.add_argument(
        "status",
        help="scheduled | confirmed | cancelled | completed | no_show",
    )

    sub.add_parser("report", help="Print the no-show metrics report.")
    sub.add_parser("list", help="List appointments and reminder state.")
    return parser


def main(argv=None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    handlers = {
        "seed": cmd_seed,
        "run": cmd_run,
        "reply": cmd_reply,
        "status": cmd_status,
        "report": cmd_report,
        "list": cmd_list,
    }
    return handlers[args.command](args)


if __name__ == "__main__":
    raise SystemExit(main())
