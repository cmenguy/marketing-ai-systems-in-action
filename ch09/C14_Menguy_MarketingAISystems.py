"""Listing 9.14 - Reflection and an ambient classifier: when to get back to a person.

On each wake the agent compares what it observes with the expectations it wrote
into its checkpoint (reflection), and every observation becomes an event. The
ambient classifier decides what each event deserves:

- log: record it, tell nobody;
- digest: include it in the next scheduled summary to the marketer;
- notify: tell the owner now, with no decision needed;
- ask: stop and wait, because only a person can unblock it.

The classifier is cheap and mostly deterministic: money at risk, how far the
observation sits from the expectation, how hard the involved step is to undo,
and how close the deadline is. An optional learned score (trained on which past
notifications marketers acted on and which they dismissed) blends in. A daily
interruption budget downgrades notifications to the digest once it is spent,
except for anything that needs a decision or touches live spend.
"""
from __future__ import annotations

from dataclasses import dataclass

from C01_Menguy_MarketingAISystems import Effect


def reflect(expectations, observed):
    """Return (metric, deviation 0..1) for each observation outside its range."""
    out = []
    for metric, (lo, hi) in expectations.items():
        value = observed.get(metric)
        if value is None or lo <= value <= hi:
            continue
        span = max(hi - lo, 1e-9)
        gap = (lo - value) if value < lo else (value - hi)
        out.append((metric, min(1.0, gap / span)))
    return out


@dataclass(frozen=True)
class Event:
    kind: str
    usd_at_risk: float
    effect: Effect               # of the step the event concerns
    deviation: float             # 0..1, from reflect()
    hours_to_deadline: float
    needs_decision: bool = False


@dataclass
class Prefs:                     # per marketer, learned and adjustable
    notify_usd: float = 250.0
    urgent_hours: float = 12.0
    max_notifies_per_day: int = 3
    sent_today: int = 0


def classify(e, prefs, learned=None):
    if e.needs_decision:
        return "ask"                                  # only a person unblocks
    risk = (e.usd_at_risk / prefs.notify_usd + e.deviation
            + (0.5 if e.effect >= Effect.PUBLISH else 0.0))
    if learned:
        risk = 0.5 * risk + 0.5 * learned(e)          # past acted/dismissed
    if risk < 0.3:
        return "log"
    if risk < 1.0 and e.hours_to_deadline > prefs.urgent_hours:
        return "digest"
    if (prefs.sent_today >= prefs.max_notifies_per_day
            and e.effect < Effect.SPEND):
        return "digest"                               # budget spent
    prefs.sent_today += 1
    return "notify"


if __name__ == "__main__":
    expect = {"daily_spend_usd": (300, 400), "email_delivered": (9_500, 10_000),
              "bounce_rate_pct": (0, 2)}
    seen = {"daily_spend_usd": 502, "email_delivered": 9_712,
            "bounce_rate_pct": 0.8}
    print("reflection:", reflect(expect, seen))
    prefs = Prefs()
    events = [
        Event("send_completed", 0, Effect.PUBLISH, 0.0, 48),
        Event("creative_approved", 0, Effect.DRAFT, 0.0, 72),
        Event("audience_short_7pct", 0, Effect.WRITE, 0.7, 30),
        Event("pacing_over_cap", 138, Effect.SPEND, 1.0, 6),
        Event("stories_placement_unanswered", 0, Effect.SPEND, 0.0, 20,
              needs_decision=True),
    ]
    for e in events:
        print(f"{e.kind:30} -> {classify(e, prefs)}")
