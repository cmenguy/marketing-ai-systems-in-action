"""Listing 9.4 - The run log: what the agent did, why, and how not to do it twice.

An agent's memory that matters for safety is the record of its own actions. Every
step writes a record before it calls a tool and another after, keyed by an
idempotency key derived from the run, the task, and its exact arguments. A crash
mid-run, a retry after a timeout, or a resumed run then reads the log and skips
any step that already completed, so an email is never scheduled twice and an ad
campaign never created twice. The same records answer the incident question
later: which step did what, with which arguments, for which stated reason.
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from datetime import datetime, timezone

from C01_Menguy_MarketingAISystems import (CAMPAIGN_AGENT_GRANTS,
                                           ToolRegistry, cascade_tools)
from C03_Menguy_MarketingAISystems import (CASCADE_BRIEF, make_plan, order,
                                           stub_planner)


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


@dataclass(frozen=True)
class StepRecord:
    run_id: str
    task_id: str
    tool: str
    idem_key: str
    status: str               # "started" | "done" | "failed"
    args: dict
    why: str
    result: dict = field(default_factory=dict)
    at: str = field(default_factory=now)
    agent: str = "campaign-agent"   # which agent proposed the step


def idem_key(run_id, task):
    body = json.dumps([run_id, task.id, task.tool, task.args],
                      sort_keys=True)
    return hashlib.sha256(body.encode()).hexdigest()[:16]


class RunLog:
    def __init__(self):
        self.records = []                   # append-only

    def append(self, rec):
        self.records.append(rec)

    def completed(self, key):
        return next((r for r in self.records
                     if r.idem_key == key and r.status == "done"), None)

    def done_steps(self):
        return [r for r in self.records if r.status == "done"]


def run_step(run_id, task, registry, log):
    key = idem_key(run_id, task)
    if (prior := log.completed(key)):
        return prior.result                         # resume: skip, reuse
    rec = dict(run_id=run_id, task_id=task.id, tool=task.tool,
               idem_key=key, args=task.args, why=task.why)
    log.append(StepRecord(status="started", **rec))
    try:
        result = registry.get(task.tool).fn(idem_key=key, **task.args)
    except Exception as err:
        log.append(StepRecord(status="failed",
                              result={"error": str(err)}, **rec))
        raise
    log.append(StepRecord(status="done", result=result, **rec))
    return result


if __name__ == "__main__":
    calls = []

    def schedule_email(idem_key, **args):
        calls.append(idem_key)
        if len(calls) == 1:
            raise TimeoutError("ESP timed out after accepting the request")
        return {"send_id": "send-001"}

    registry = ToolRegistry(cascade_tools({"schedule_email": schedule_email}),
                            CAMPAIGN_AGENT_GRANTS)
    plan = make_plan(CASCADE_BRIEF, 20_000, registry, stub_planner)
    log = RunLog()
    for attempt in (1, 2, 3):
        try:
            for task in order(plan):
                run_step("run-42", task, registry, log)
            print(f"attempt {attempt}: run complete")
            break
        except TimeoutError as err:
            print(f"attempt {attempt}: {err}; resuming from the log")
    print(f"schedule_email called {len(calls)} times, "
          f"same key both times: {len(set(calls)) == 1}")
    before = len(log.records)
    for task in order(plan):
        run_step("run-42", task, registry, log)
    print("a re-run after completion adds",
          len(log.records) - before, "records")
