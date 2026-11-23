"""Listing 9.5 - Memory for an agent that runs for weeks: checkpoint and resume.

A long-running agent is asleep most of the time. It wakes on an event (an ad
platform webhook, a send finishing, a marketer's reply) or on a schedule (check
pacing every hour), does a little work, and sleeps again. Nothing survives in the
model between wakes, so each wake rebuilds the context from memory outside it:

- the checkpoint: the goal, decisions with their reasons, open questions, and
  the expectations the agent set for what it should see next (session memory);
- the tail of the run log: the last few actions it took (episodic memory);
- fresh facts read at wake time: spend to date, delivery, approvals
  (never remembered, always re-read);
- the skills it uses (procedural memory) load on demand as usual.

`resume_context` assembles those in priority order under a token budget, so the
goal and the open questions survive even when the log is long. `compact` folds
old transcript turns into the checkpoint with an injected summarizer, keeping
ids and decisions verbatim. Runs with no API key.
"""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Checkpoint:
    goal: str
    decisions: list[str] = field(default_factory=list)   # what and why
    open_questions: list[str] = field(default_factory=list)
    expectations: dict = field(default_factory=dict)     # metric -> range
    ids: dict = field(default_factory=dict)              # audience, sends


def tokens(text):
    return len(text.split()) * 4 // 3                    # rough estimate


def resume_context(cp, log_tail, fresh, budget):
    sections = [                                         # priority order
        ("Goal", [cp.goal]),
        ("Open questions", cp.open_questions),
        ("Expectations", [f"{k}: {v}"
                          for k, v in cp.expectations.items()]),
        ("Fresh facts", [f"{k}: {v}" for k, v in fresh.items()]),
        ("Decisions", cp.decisions),
        ("Recent actions", log_tail),
    ]
    out, used = [], 0
    for title, items in sections:
        kept = []
        newest_first = title == "Recent actions"
        for item in reversed(items) if newest_first else items:
            if used + tokens(item) > budget:
                break
            kept.append(item)
            used += tokens(item)
        if kept:
            out.append(f"## {title}\n"
                       + "\n".join(f"- {i}" for i in kept))
    return "\n\n".join(out), used


def compact(cp, transcript, summarize, keep_last=4):
    old, recent = transcript[:-keep_last], transcript[-keep_last:]
    if old:
        cp.decisions.append(summarize(old))
    return cp, recent


if __name__ == "__main__":
    cp = Checkpoint(
        goal="Cascade spring push: 10,000 likely buyers, email and paid "
             "social, $20,000, Apr 7 to May 31.",
        decisions=["Ranked by outerwear_propensity_v3 as a declared proxy; "
                   "marketer accepted on Apr 2.",
                   "Lapsed email dropped from the Apr 7 send; held at the "
                   "gate twice."],
        open_questions=["Media lead has not answered: add stories "
                        "placements?"],
        expectations={"daily_spend_usd": "300 to 400",
                      "email_delivered": ">= 9,500",
                      "bounce_rate": "< 2%"},
        ids={"audience_email": "aud-001", "campaign": "cmp-001"})
    log_tail = [f"Apr {d}: hourly pacing check, within range"
                for d in range(8, 20)]
    fresh = {"daily_spend_usd": 502, "email_delivered": 9_712,
             "bounce_rate": "0.8%"}
    ctx, used = resume_context(cp, log_tail, fresh, budget=180)
    print(ctx)
    print(f"\n~{used} tokens; the oldest log lines were dropped first")
