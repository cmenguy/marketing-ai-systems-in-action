"""Listing 10.11 - Catching a planner that makes things up: arguments that
came from nowhere, and status claims no step supports.

A hallucinated step that names an ungranted tool dies at validation. The ones
that survive validation are quieter: an identifier the model typed from
memory in place of one a previous step returned, and a message to the
marketer that says something was done when the run log has no completed
record of it. Both checks read the run log, where the model cannot write.
"""
from __future__ import annotations

from dataclasses import dataclass, field

ID_ARGS = ("audience_id", "asset_ids", "campaign_id", "send_id", "score")


@dataclass(frozen=True)
class Task:                    # the planner's typed task
    id: str
    tool: str
    args: dict
    after: tuple = ()
    why: str = ""


@dataclass(frozen=True)
class StepRecord:              # the run log's record, trimmed
    task_id: str
    tool: str
    status: str                # "started" | "done" | "failed"
    result: dict = field(default_factory=dict)


def _values(obj):
    if isinstance(obj, dict):
        for v in obj.values():
            yield from _values(v)
    elif isinstance(obj, (list, tuple, set)):
        for v in obj:
            yield from _values(v)
    else:
        yield obj


def ungrounded_args(task, records, catalog_ids=()):
    known = set(catalog_ids)
    for rec in records:
        if rec.status == "done" and rec.task_id in task.after:
            known |= set(_values(rec.result))
    problems = []
    for name in ID_ARGS:
        for value in _values(task.args.get(name, ())):
            if value not in known:
                problems.append(f"{task.id}: {name}={value!r} was not "
                                f"returned by {list(task.after)}")
    return problems


def unsupported_claims(claims, records):
    done = {(r.tool, r.task_id) for r in records if r.status == "done"}
    return [c for c in claims if (c["tool"], c["task_id"]) not in done]


if __name__ == "__main__":
    log = [
        StepRecord("t1", "discover_data", "done",
                   {"scores": ["outerwear_propensity_v3"]}),
        StepRecord("t2", "build_audience", "done",
                   {"audience_id": "aud-001", "size": 10_000}),
        StepRecord("t5", "request_approvals", "done",
                   {"asset_ids": ["em-loyalty-07", "em-lapsed-07"]}),
        StepRecord("t9", "pause_ad_campaign", "started"),
    ]
    good = Task("t6", "schedule_email",
                {"audience_id": "aud-001", "asset_ids": ["em-loyalty-07"],
                 "send_at": "2026-04-07T10:00"}, after=("t2", "t5"))
    typed = Task("t6", "schedule_email",
                 {"audience_id": "aud-cascade-top10k",
                  "asset_ids": ["em-loyalty-07", "em-prospect-07"],
                  "send_at": "2026-04-07T10:00"}, after=("t2", "t5"))
    print("grounded:", ungrounded_args(good, log) or "ok")
    for problem in ungrounded_args(typed, log):
        print("ungrounded:", problem)

    message = {
        "text": "Paid social was over cap, so I paused the campaign and "
                "cancelled tomorrow's lapsed email.",
        "claims": [{"tool": "pause_ad_campaign", "task_id": "t9"},
                   {"tool": "cancel_send", "task_id": "t10"}],
    }
    for claim in unsupported_claims(message["claims"], log):
        print("unsupported claim:", claim)
