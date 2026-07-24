# BritePath No-Show Reduction Agent

An automated agent that reminds patients about upcoming appointments to reduce
the no-show rate at **BritePath Medical**.

It watches the appointment schedule, and as each appointment enters a reminder
window (by default **72h, 24h, and 2h** before the visit) it sends the patient
a reminder over the best channel it can reach them on — **SMS**, **email**, or
a **console dry-run** fallback. Patients can reply `YES` to confirm or `CANCEL`
to free the slot, and the agent tracks outcomes so you can measure the no-show
rate move over time.

> **Runs safely out of the box.** With no credentials configured, the agent
> runs in **console dry-run mode** — it prints exactly what it *would* send
> without contacting anyone. Add Twilio/SMTP credentials to go live.

---

## Why this reduces no-shows

- **Multi-touch cadence** — a gentle heads-up days out, then a firm nudge the
  day before and hours before, which is when most forgetting happens.
- **Confirm / cancel loop** — a one-word reply confirms the visit or releases
  the slot early so it can be rebooked instead of being wasted.
- **Best-channel routing** — reaches patients where they actually respond
  (text first, then email), honoring per-patient preferences and opt-outs.
- **Measurable** — a built-in no-show report so you can prove the impact.

---

## Quick start

```bash
# (optional) create a virtualenv, then:
pip install -r requirements.txt      # only needed to run the tests

python cli.py seed        # load demo patients + appointments
python cli.py run         # send every reminder that's due right now
python cli.py list        # see appointments and which reminders went out
python cli.py report      # no-show metrics
```

Because it starts in dry-run mode, `run` prints the reminders to your terminal.

### Run continuously

In production you'd run the agent on a schedule so reminders go out as
appointments cross each window:

```bash
python cli.py run --loop 300         # re-check every 5 minutes, forever
```

Or drive `python cli.py run` from cron / a systemd timer every few minutes.

---

## Going live

Copy `.env.example` to `.env` and fill in credentials for the channels you
want:

- **SMS (Twilio):** set `TWILIO_ACCOUNT_SID`, `TWILIO_AUTH_TOKEN`,
  `TWILIO_FROM_NUMBER`.
- **Email (SMTP):** set `SMTP_HOST`, `SMTP_PORT`, `SMTP_USERNAME`,
  `SMTP_PASSWORD`, `SMTP_FROM_EMAIL`.

`CHANNEL_PRIORITY` (default `sms,email,console`) controls which channel is
tried first; the agent uses the first one that is configured *and* that the
patient has contact info for. `console` always remains as a final safe
fallback.

Tune the cadence with `REMINDER_OFFSETS_HOURS` (e.g. `168,48,3`).

---

## Everyday commands

| Command | What it does |
| --- | --- |
| `python cli.py seed` | Load demo patients and appointments. |
| `python cli.py run` | Send all reminders currently due. |
| `python cli.py run --loop 300` | Run forever, checking every 300s. |
| `python cli.py reply 3 YES` | Record patient reply for appointment #3. |
| `python cli.py status 3 no_show` | Set an appointment outcome. |
| `python cli.py report` | Print the no-show metrics report. |
| `python cli.py list` | List appointments and reminder state. |

Appointment statuses: `scheduled`, `confirmed`, `cancelled`, `completed`,
`no_show`.

---

## How it fits into a real clinic

The demo uses a local SQLite store and manual `status` / `reply` commands. To
wire it into a live practice you'd replace two seams:

1. **Appointment source** — instead of `seed.py`, sync appointments from your
   EHR / scheduling system into the `appointments` table (or point the
   `Database` layer at your own store).
2. **Inbound replies** — connect your SMS/email provider's inbound webhook to
   `ReminderAgent.handle_reply(...)` so patient `YES`/`CANCEL` replies update
   appointment status automatically.

Everything else — cadence, routing, dedupe, opt-out handling, and metrics —
works unchanged.

---

## Project layout

```
cli.py                     Command-line interface
seed.py                    Demo data loader
reminder_agent/
  config.py                Env-driven configuration (+ .env loader)
  models.py                Patient / Appointment / Reminder types
  database.py              SQLite persistence
  scheduler.py             Pure "which reminders are due" logic
  agent.py                 Orchestration: schedule -> route -> send -> record
  templates.py             Reminder message copy
  metrics.py               No-show / confirmation reporting
  channels/
    base.py                Channel interface
    console_channel.py     Dry-run (default, always available)
    sms_channel.py         Twilio SMS
    email_channel.py       SMTP email
tests/                     pytest suite
```

---

## Tests

```bash
pip install -r requirements.txt
python -m pytest -q
```

---

## Compliance note

Patient reminders are subject to regulations such as **HIPAA** and, for SMS,
**TCPA** consent rules. The agent supports per-patient opt-out
(`patients.opted_out`) and keeps message content minimal, but you are
responsible for obtaining consent, honoring opt-outs, and reviewing message
content and data handling with your compliance team before going live.
