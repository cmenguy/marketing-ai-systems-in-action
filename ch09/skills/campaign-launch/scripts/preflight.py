"""Preflight for a campaign-launch plan, bundled with the campaign-launch skill.

The skill's instructions tell the planner to run this before returning a plan.
It is deterministic and reads only the plan, so it is a READ tool: it changes
nothing and reports problems for the planner to fix. Usage:

    python preflight.py plan.json        # exit 1 and list problems if any
"""
from __future__ import annotations

import json
import sys
from datetime import date, datetime

MAX_DAILY_CAP = 500
PUBLISH_OR_SPEND = {"schedule_email", "activate_ad_campaign"}


def preflight(plan, launch=date(2026, 4, 7), end=date(2026, 5, 31)):
    problems = []
    tasks = {t["id"]: t for t in plan["tasks"]}
    approvals = {t["id"] for t in plan["tasks"]
                 if t["tool"] == "request_approvals"}

    def upstream(tid, seen=None):
        seen = seen or set()
        for dep in tasks[tid].get("after", []):
            if dep not in seen:
                seen.add(dep)
                upstream(dep, seen)
        return seen

    for t in plan["tasks"]:
        if t["tool"] in PUBLISH_OR_SPEND and not (upstream(t["id"]) & approvals):
            problems.append(f"{t['id']}: {t['tool']} does not wait on approvals")
        if t["tool"] == "schedule_email":
            hour = datetime.fromisoformat(t["args"]["send_at"]).hour
            if not 8 <= hour < 20:
                problems.append(f"{t['id']}: send at {hour}:00 is outside 08-20")
        if t["tool"] == "create_ad_campaign":
            days = (end - launch).days + 1
            budget, cap = t["args"]["budget_usd"], t["args"]["daily_cap_usd"]
            if cap > MAX_DAILY_CAP:
                problems.append(f"{t['id']}: daily cap ${cap} over ${MAX_DAILY_CAP}")
            if cap != round(budget / days):
                problems.append(f"{t['id']}: daily cap ${cap} should be "
                                f"${round(budget / days)}")
        if t["tool"] == "activate_ad_campaign":
            deps = [tasks[d]["tool"] for d in t.get("after", [])]
            if "create_ad_campaign" not in deps:
                problems.append(f"{t['id']}: activation must follow creation")
    return problems


if __name__ == "__main__":
    plan = json.load(open(sys.argv[1]))
    found = preflight(plan)
    for p in found:
        print("problem:", p)
    print("preflight:", "FAIL" if found else "ok")
    sys.exit(1 if found else 0)
