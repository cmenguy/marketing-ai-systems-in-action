"""Helper (described in the text, not listed) - The publish step: approvals, channel format, send window, once.

Scheduling is the step where the campaign leaves the building, so it re-checks
what it can check cheaply before it calls the execution platform, whatever the
plan and earlier steps said: every required approval has cleared, the asset still
fits its channel's ceiling, and the send time falls inside the brand's allowed
window in the recipient's market. Then it schedules through the port with the
step's idempotency key, so a retry cannot double-send.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, time, timedelta

from C07_Menguy_MarketingAISystems import InMemoryExecution

CHANNEL_CEILING = {"email": 900, "sms": 160, "instagram": 2200}
SEND_WINDOW = (time(8, 0), time(20, 0))     # local time, brand policy


class Blocked(Exception):
    pass


@dataclass(frozen=True)
class Asset:
    asset_id: str
    channel: str
    copy: str


def in_window(send_at):
    start, end = SEND_WINDOW
    return start <= send_at.time() <= end


def next_window_open(send_at):
    start, _ = SEND_WINDOW
    day = send_at if send_at.time() < start else send_at + timedelta(days=1)
    return datetime.combine(day.date(), start)


def publish(asset, audience_id, send_at, approvals, port, idem_key):
    pending = [f for f, state in approvals.items() if state != "approved"]
    if pending:
        raise Blocked(f"{asset.asset_id}: waiting on {pending}")
    if len(asset.copy) > CHANNEL_CEILING[asset.channel]:
        raise Blocked(
            f"{asset.asset_id}: over the {asset.channel} ceiling")
    if not in_window(send_at):
        send_at = next_window_open(send_at)
    return port.schedule_send(audience_id, asset.asset_id,
                              send_at.isoformat(), idem_key)


if __name__ == "__main__":
    esp = InMemoryExecution()
    email = Asset("cascade-email-loyalty", "email",
                  "The shell is here. A 10K/10K waterproof-breathable rating.")
    try:
        publish(email, "aud-001", datetime(2026, 4, 7, 10),
                {"creative": "approved", "legal": "pending"}, esp, "k1")
    except Blocked as err:
        print("blocked:", err)
    sid = publish(email, "aud-001", datetime(2026, 4, 7, 22),
                  {"creative": "approved", "legal": "approved"}, esp, "k1")
    print("scheduled", sid, "for", esp.sends[sid]["send_at"])
    again = publish(email, "aud-001", datetime(2026, 4, 7, 22),
                    {"creative": "approved", "legal": "approved"}, esp, "k1")
    print("retry with the same key returns", again, "and", len(esp.sends),
          "send exists")
