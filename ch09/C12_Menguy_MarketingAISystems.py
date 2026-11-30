"""Listing 9.12 - Reflection and an ambient classifier: when to get back to a person.

On each wake the agent compares what it observes with the expectations it wrote
into its checkpoint (reflection), and every observation becomes an event. The
ambient classifier decides what each event deserves:

- log: record it, tell nobody;
- digest: include it in the next scheduled summary to the marketer;
- notify: tell the owner now, with no decision needed;
- ask: stop and wait, because only a person can unblock it.

The order matters. Two hard rules run first and nothing can override them: an
event that needs a decision is an ask, and spend running over its cap is a
notification. Only then does a policy choose among log, digest, and notify for
everything else: on day one, the campaign team's default route per event kind
(digest items close to their deadline become notifications), and once there is
enough history, a trained model (C13). A daily interruption budget then moves excess notifications to the
digest, and a small exploration share surfaces events the policy would have held
back, recording the probability of each decision so training can correct for
what the policy never showed.

The classifier returns (decision, propensity) and does not change any state; the
notifier counts what was actually sent.
"""
from __future__ import annotations

import random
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
    owner: str                   # who acts on it
    effect: Effect               # of the step the event concerns
    usd_at_risk: float
    deviation: float             # 0..1, from reflection
    hours_to_deadline: float
    hour: int = 10               # local hour the event fires
    shared: bool = False         # shared channel, or a direct message
    needs_decision: bool = False


@dataclass
class Prefs:                     # per marketer, adjustable
    urgent_hours: float = 12.0
    max_notifies_per_day: int = 3
    notify_at: float = 0.3       # model: P(acts within the hour)
    digest_at: float = 0.15      # model: P(acts at all)


DEFAULT_ROUTE = {                # set by the campaign team; others log
    "pacing_under": "notify",
    "bounce_spike": "digest",
    "approval_overdue": "digest",
    "creative_rejected": "digest",
    "copy_held": "digest",
    "audience_short": "digest",
}


def rule_choice(e, prefs):       # the day-one policy
    route = DEFAULT_ROUTE.get(e.kind, "log")
    if route == "digest" and e.hours_to_deadline <= prefs.urgent_hours:
        return "notify"                               # close to its deadline
    return route


EXPLORE = {"log": [("notify", 0.02), ("digest", 0.04)],
           "digest": [("notify", 0.03)]}


def must_notify(e):              # the incident list, written as rules
    if e.effect == Effect.SPEND:
        return e.usd_at_risk > 0                      # spend over its cap
    return e.effect == Effect.PUBLISH and (
        e.deviation >= 0.5 or e.hours_to_deadline < 4)


def classify(e, prefs, sent_today, model=None, rng=random,
             hard=must_notify):
    if e.needs_decision:
        return "ask", 1.0                             # only a person unblocks
    if hard(e):
        return "notify", 1.0                          # no model, no budget
    if model is None:
        choice = rule_choice(e, prefs)
    else:
        p_now, p_any = model(e, sent_today)
        choice = ("notify" if p_now >= prefs.notify_at else
                  "digest" if p_any >= prefs.digest_at else "log")
    if (choice == "notify"
            and sent_today >= prefs.max_notifies_per_day):
        choice = "digest"                             # budget spent
    u, arms = rng.random(), EXPLORE.get(choice, [])
    for up, rate in arms:
        if u < rate:
            return up, rate                           # explored
        u -= rate
    return choice, 1.0 - sum(rate for _, rate in arms)


if __name__ == "__main__":
    expect = {"daily_spend_usd": (300, 400), "email_delivered": (9_500, 10_000),
              "bounce_rate_pct": (0, 2)}
    seen = {"daily_spend_usd": 502, "email_delivered": 9_712,
            "bounce_rate_pct": 0.8}
    print("reflection:", reflect(expect, seen))
    prefs = Prefs()
    rng = random.Random(7)
    events = [
        Event("send_completed", "crm_manager", Effect.PUBLISH, 0, 0.0, 48),
        Event("creative_approved", "creative_lead", Effect.DRAFT, 0, 0.0, 72),
        Event("audience_short", "campaign_manager", Effect.WRITE, 0, 0.7, 30),
        Event("pacing_over_cap", "media_lead", Effect.SPEND, 138, 1.0, 6),
        Event("stories_placement_unanswered", "media_lead", Effect.SPEND,
              0, 0.0, 20, needs_decision=True),
    ]
    sent = 0
    for e in events:
        decision, propensity = classify(e, prefs, sent, rng=rng)
        sent += decision == "notify"
        print(f"{e.kind:30} -> {decision:7} (p={propensity:.2f})")
    # The hard rule holds even when the interruption budget is spent.
    print("pacing, budget spent      ->",
          classify(events[3], prefs, sent_today=9, rng=rng)[0])
