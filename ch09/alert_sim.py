"""A simulated notification history for Northpeak's campaign agent (helper for C13).

Twelve weeks of events across Northpeak's running campaigns, each owned by one of
six people whose habits differ the way real teams' do:

- the media lead acts fast on pacing problems and ignores delivery reports;
- the CRM manager acts within the hour on bounce spikes, even moderate ones the
  default route puts in the digest, and never on routine send completions;
- the creative lead fixes platform rejections fast when the flight is close;
- the copy chief reads the digest every morning and dismisses most pings;
- the campaign manager chases overdue approvals when a send is near.

Everyone answers slower outside working hours, in shared channels, and after a
few pings in one day. These habits are the hidden ground truth: the agent only
sees what each person did with what it surfaced. Because the simulator knows
each person's true response probabilities, it can also score any policy on
events that policy never showed, which a real notification log cannot do.
"""
from __future__ import annotations

import math
import random
from dataclasses import dataclass

from C01_Menguy_MarketingAISystems import Effect
from C12_Menguy_MarketingAISystems import Event, Prefs, classify, must_notify

OWNERS = ["media_lead", "crm_manager", "creative_lead", "copy_chief",
          "campaign_manager", "analyst"]
DIGEST_READ = {"media_lead": 0.5, "crm_manager": 0.6, "creative_lead": 0.6,
               "copy_chief": 0.95, "campaign_manager": 0.7, "analyst": 0.8}


def _u(rng, lo, hi):
    return rng.uniform(lo, hi)


# kind: (owner, effect, events per day, generator of usd, deviation, hours)
KINDS = {
    "pacing_over_cap": ("media_lead", Effect.SPEND, 0.25,
                        lambda r: (_u(r, 20, 250), _u(r, .3, 1), 6)),
    "pacing_under": ("media_lead", Effect.SPEND, 1.0,
                     lambda r: (0, _u(r, 0, 1), 24)),
    "delivery_report": ("media_lead", Effect.READ, 4.0,
                        lambda r: (0, 0, 72)),
    "bounce_spike": ("crm_manager", Effect.PUBLISH, 0.6,
                     lambda r: (0, _u(r, .05, 1), 72)),
    "send_completed": ("crm_manager", Effect.PUBLISH, 3.0,
                       lambda r: (0, 0, 72)),
    "creative_rejected": ("creative_lead", Effect.WRITE, 0.5,
                          lambda r: (0, 0, _u(r, 2, 72))),
    "creative_approved": ("creative_lead", Effect.DRAFT, 2.0,
                          lambda r: (0, 0, 72)),
    "copy_held": ("copy_chief", Effect.DRAFT, 2.0,
                  lambda r: (0, _u(r, .1, 1), _u(r, 4, 96))),
    "audience_short": ("campaign_manager", Effect.WRITE, 0.3,
                       lambda r: (0, _u(r, 0, 1), _u(r, 6, 72))),
    "approval_overdue": ("campaign_manager", Effect.PUBLISH, 0.8,
                         lambda r: (0, 0, _u(r, 1, 48))),
    "weekly_report_ready": ("analyst", Effect.READ, 0.3,
                            lambda r: (0, 0, 120)),
}


def _sig(x):
    return 1 / (1 + math.exp(-x))


def true_response(e, sent_today):
    """(p acts within the hour if notified, p acts at all): the hidden truth."""
    k, dev, hrs = e.kind, e.deviation, e.hours_to_deadline
    fast, any_ = -4.0, -3.0
    if k == "pacing_over_cap":
        fast, any_ = 2.5, 3.0
    elif k == "pacing_under":
        fast, any_ = -2.5 + 5 * dev, -1 + 4 * dev
    elif k == "bounce_spike":
        fast, any_ = -2.0 + 9 * dev, 0 + 6 * dev
    elif k == "creative_rejected":
        fast, any_ = (1.5 if hrs < 24 else -1.5), 2.0
    elif k == "copy_held":
        fast, any_ = (0.5 if hrs < 8 else -2.5), 1.5
    elif k == "audience_short":
        fast, any_ = -2.0 + 3 * dev, -0.5 + 3 * dev
    elif k == "approval_overdue":
        fast, any_ = (2.0 if hrs < 12 else -1.0), 1.5
    elif k == "weekly_report_ready":
        fast, any_ = -3.0, 0.5
    off = e.hour < 8 or e.hour >= 19
    fast -= 0.45 * sent_today + 0.6 * e.shared + 1.3 * off
    p_fast, p_any = _sig(fast), _sig(any_)
    return p_fast, max(p_any, p_fast)


def is_critical(e):
    """Ground truth for the gate: events that must reach a person now."""
    return (e.kind == "pacing_over_cap"
            or (e.kind == "bounce_spike" and e.deviation >= 0.5)
            or (e.kind == "approval_overdue" and e.hours_to_deadline < 4))


CAMPAIGNS = 4                    # live at once; rates above are per campaign


def day_events(rng, day):
    out = []
    for kind, (owner, effect, rate, gen) in KINDS.items():
        for _ in range(_poisson(rng, rate * CAMPAIGNS)):
            usd, dev, hrs = gen(rng)
            hour = min(23, max(0, int(rng.gauss(12.5, 3.5))))
            out.append(Event(kind, owner, effect, round(usd, 2),
                             round(dev, 3), round(hrs, 1), hour,
                             shared=rng.random() < 0.3))
    out.sort(key=lambda e: e.hour)
    return [(day, e) for e in out]


def _poisson(rng, lam):
    n, p, limit = 0, 1.0, math.exp(-lam)
    while True:
        p *= rng.random()
        if p < limit:
            return n
        n += 1


@dataclass(frozen=True)
class Surfaced:
    day: int
    event: Event
    sent_today: int
    action: str                  # log, digest, notify
    propensity: float
    response: str | None         # acted_1h, acted_later, dismissed, None


def run_history(days, policy_model=None, seed=11, explore=True):
    """Play `days` of events through the classifier; return the log."""
    rng = random.Random(seed)            # the world: events, responses
    choose = random.Random(seed + 1)     # the agent's exploration draws
    prefs = Prefs()
    log = []
    for day in range(days):
        sent = {o: 0 for o in OWNERS}
        for _, e in day_events(rng, day):
            decision, prop = classify(
                e, prefs, sent[e.owner], model=policy_model,
                rng=choose if explore else _NoExplore())
            p_fast, p_any = true_response(e, sent[e.owner])
            u, u_read, u_act = rng.random(), rng.random(), rng.random()
            response = None
            if decision == "notify":
                sent[e.owner] += 1
                response = ("acted_1h" if u < p_fast else
                            "acted_later" if u < p_any else "dismissed")
            elif decision == "digest":
                acted = u_read < DIGEST_READ[e.owner] and u_act < p_any
                response = "acted_later" if acted else "dismissed"
            log.append(Surfaced(day, e, sent[e.owner] - (decision == "notify"),
                                decision, prop, response))
    return log


class _NoExplore:
    def random(self):
        return 1.0


def replay(days, model=None, seed=99, hard=None):
    """Score a policy on fresh days with the true response probabilities.

    Returns notify precision (expected share of notifications acted on within
    the hour), fast recall (expected share of all within-the-hour actions that
    were notified), notifications per person per working day, critical events
    not notified, and the decisions made, for a shadow-mode comparison.
    """
    rng = random.Random(seed)
    prefs = Prefs()
    hard = hard or must_notify
    hits = n_notify = fast_total = fast_caught = 0.0
    missed, decisions = [], []
    for day in range(days):
        sent = {o: 0 for o in OWNERS}
        for _, e in day_events(rng, day):
            d, _ = classify(e, prefs, sent[e.owner], model=model,
                            rng=_NoExplore(), hard=hard)
            p_fast, _ = true_response(e, sent[e.owner])
            fast_total += p_fast
            if d == "notify":
                n_notify += 1
                hits += p_fast
                fast_caught += p_fast
                sent[e.owner] += 1
            elif is_critical(e):
                missed.append(e)
            decisions.append((e, d))
    return {"precision": hits / max(n_notify, 1),
            "fast_recall": fast_caught / max(fast_total, 1e-9),
            "notify_per_person_day": n_notify / (days * len(OWNERS)),
            "missed_critical": missed, "decisions": decisions}
