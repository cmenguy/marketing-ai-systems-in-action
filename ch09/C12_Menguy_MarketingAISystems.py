"""Listing 9.12 - The action gate: who signs before a step that publishes or spends.

The gate reads the tool's effect, not the planner's opinion of the step. Steps
below the policy's threshold run on their own. A step at or above it waits for a
human approval, and the approval is bound to a hash of the step's exact
arguments: if the agent changes the budget, the audience, or the send time after
a person signed, the signature no longer matches and the step waits again. A spend
step also has to fit the hard ceiling the policy sets, approval or not.
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass

from C01_Menguy_MarketingAISystems import Effect
from C03_Menguy_MarketingAISystems import Task


@dataclass(frozen=True)
class Policy:
    approve_from: Effect = Effect.PUBLISH
    max_budget_usd: float = 20_000
    max_daily_cap_usd: float = 500


@dataclass(frozen=True)
class Approval:
    task_id: str
    approver: str
    args_hash: str


def args_hash(task):
    body = json.dumps([task.tool, task.args], sort_keys=True)
    return hashlib.sha256(body.encode()).hexdigest()[:16]


def gate_action(task, tool, approvals, policy):
    if tool.effect == Effect.SPEND or "budget_usd" in task.args:
        if task.args.get("budget_usd", 0) > policy.max_budget_usd:
            return "refuse"
        if task.args.get("daily_cap_usd", 0) > policy.max_daily_cap_usd:
            return "refuse"
    if tool.effect < policy.approve_from:
        return "run"
    signed = approvals.get(task.id)
    if signed is None or signed.args_hash != args_hash(task):
        return "wait"
    return "run"


if __name__ == "__main__":
    from C01_Menguy_MarketingAISystems import (CAMPAIGN_AGENT_GRANTS,
                                               ToolRegistry, cascade_tools)
    reg = ToolRegistry(cascade_tools(), CAMPAIGN_AGENT_GRANTS)
    policy = Policy()
    create = Task("t7", "create_ad_campaign",
                  {"budget_usd": 20_000, "daily_cap_usd": 364})
    go = Task("t8", "activate_ad_campaign", {"go_live": "2026-04-07"})
    email = Task("t6", "schedule_email", {"send_at": "2026-04-07T10:00"})

    approvals = {}
    for t in (create, go, email):
        print(f"{t.id} {t.tool:22} -> "
              f"{gate_action(t, reg.get(t.tool), approvals, policy)}")

    approvals["t8"] = Approval("t8", "media-lead", args_hash(go))
    print("t8 after sign-off ->",
          gate_action(go, reg.get(go.tool), approvals, policy))

    moved = Task("t8", "activate_ad_campaign", {"go_live": "2026-04-03"})
    print("t8 with a changed date ->",
          gate_action(moved, reg.get(moved.tool), approvals, policy))

    bigger = Task("t7", "create_ad_campaign",
                  {"budget_usd": 35_000, "daily_cap_usd": 364})
    print("t7 over the ceiling ->",
          gate_action(bigger, reg.get(bigger.tool), approvals, policy))
