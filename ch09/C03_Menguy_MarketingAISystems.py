"""Listing 9.3 - The planner's output as a typed plan, validated before it runs.

The planner (listing 9.2) is a model call, injected so this file runs with no key.
It reads the brief and the granted tool descriptions and returns JSON: an ordered
set of tasks, each naming one tool, its arguments, the tasks it waits on, and a
one-line reason.
Nothing in that JSON runs until `validate_plan` has checked it against the things
the model cannot be trusted to respect on its own: the tools that exist and are
granted, a dependency graph with no holes or cycles, and the budget the marketer
set. `plan_until_valid` sends the problems back to the planner as corrections,
with a small retry bound, and gives up to a person after that.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from C01_Menguy_MarketingAISystems import (CAMPAIGN_AGENT_GRANTS,
                                           ToolRegistry, cascade_tools)
from C02_Menguy_MarketingAISystems import (CASCADE_BRIEF, CASCADE_PLAN,
                                           CASCADE_POLICY, make_planner,
                                           scripted_llm)


@dataclass(frozen=True)
class Task:
    id: str
    tool: str
    args: dict = field(hash=False)
    after: tuple[str, ...] = ()
    why: str = ""


@dataclass(frozen=True)
class Plan:
    goal: str
    budget_usd: float
    tasks: tuple[Task, ...]


def make_plan(brief, budget_usd, registry, planner):
    raw = planner(brief, registry.for_planner())        # JSON from the model
    tasks = tuple(Task(t["id"], t["tool"], t.get("args", {}),
                       tuple(t.get("after", ())), t.get("why", ""))
                  for t in raw["tasks"])
    return Plan(brief, budget_usd, tasks)


def validate_plan(plan, registry):
    problems = []
    ids = {t.id for t in plan.tasks}
    for t in plan.tasks:
        if t.tool not in registry.grants:
            problems.append(f"{t.id}: tool not granted: {t.tool}")
        for dep in set(t.after) - ids:
            problems.append(f"{t.id}: waits on missing task {dep}")
    spend = sum(t.args.get("budget_usd", 0) for t in plan.tasks)
    if spend > plan.budget_usd:
        problems.append(f"plan commits ${spend:,.0f} of "
                        f"${plan.budget_usd:,.0f}")
    if not problems and order(plan) is None:
        problems.append("task dependencies form a cycle")
    return problems


def order(plan):
    """Topological order of the tasks, or None if the graph has a cycle."""
    done, out = set(), []
    pending = list(plan.tasks)
    while pending:
        ready = [t for t in pending if set(t.after) <= done]
        if not ready:
            return None
        for t in ready:
            out.append(t)
            done.add(t.id)
            pending.remove(t)
    return out


def plan_until_valid(brief, budget_usd, registry, planner, tries=3):
    """Plan, validate, and on failure re-plan with the problems as feedback.
    Returns (plan, problems); non-empty problems go to the marketer."""
    feedback = ()
    for _ in range(tries):
        raw = planner(brief, registry.for_planner(), feedback)
        tasks = tuple(Task(t["id"], t["tool"], t.get("args", {}),
                           tuple(t.get("after", ())), t.get("why", ""))
                      for t in raw["tasks"])
        plan = Plan(brief, budget_usd, tasks)
        feedback = tuple(validate_plan(plan, registry))
        if not feedback:
            return plan, []
    return plan, list(feedback)


# The listing 9.2 planner with a canned model behind it: returns the Cascade
# plan. Swap `scripted_llm` for a call to your strong tier.
stub_planner = make_planner(scripted_llm(CASCADE_PLAN), CASCADE_POLICY)


if __name__ == "__main__":
    registry = ToolRegistry(cascade_tools(), CAMPAIGN_AGENT_GRANTS)
    plan = make_plan(CASCADE_BRIEF, 20_000, registry, stub_planner)
    print("problems:", validate_plan(plan, registry) or "none")
    print("order:", [t.id for t in order(plan)])

    def greedy_planner(brief, tools):
        raw = stub_planner(brief, tools)
        raw["tasks"].append({"id": "t9", "tool": "raise_budget",
                             "after": ["t8"],
                             "args": {"budget_usd": 5_000},
                             "why": "CPA looks strong; scale up."})
        return raw

    bad = make_plan(CASCADE_BRIEF, 20_000, registry, greedy_planner)
    for p in validate_plan(bad, registry):
        print("rejected:", p)

    # The same mistake through the real planner: the first answer adds
    # raise_budget, the validator's problems go back as feedback, and the
    # second answer is the eight-task plan.
    greedy = dict(CASCADE_PLAN, tasks=CASCADE_PLAN["tasks"] + [
        {"id": "t9", "tool": "raise_budget", "after": ["t8"],
         "args": {"budget_usd": 5_000}, "why": "CPA looks strong; scale up."}])
    llm = scripted_llm(greedy, CASCADE_PLAN)
    plan, problems = plan_until_valid(CASCADE_BRIEF, 20_000, registry,
                                      make_planner(llm, CASCADE_POLICY))
    print(f"after {len(llm.prompts)} model calls:",
          f"{len(plan.tasks)} tasks, problems: {problems or 'none'}")
    print("feedback in the retry prompt:",
          [l for l in llm.prompts[1].splitlines() if "rejected" in l])
