"""Listing 9.1 - Tools classified by effect, behind a registry of grants.

A marketing agent's tools differ less in what they compute than in what they do
to the world. Reading a catalog changes nothing; drafting copy produces something
no customer sees yet; building an audience changes state you can revert; sending
an email reaches customers and cannot be unsent; activating an ad campaign
commits budget. The `Effect` ladder makes that difference a field on every tool,
so the approval gate and the rollback logic can read it instead of guessing.

The registry holds the grants: the tools one agent role may call at all. A tool
outside the grants is never shown to the planner and cannot be called, whatever
the plan says. Runs with no API key.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import IntEnum
from typing import Callable


class Effect(IntEnum):
    READ = 0      # catalogs, schemas, reports: changes nothing
    DRAFT = 1     # produces work nobody outside the team sees yet
    WRITE = 2     # changes internal state you can revert
    PUBLISH = 3   # reaches customers; cannot be unsent
    SPEND = 4     # commits media budget


@dataclass(frozen=True)
class Tool:
    name: str
    effect: Effect
    reversible: bool
    describe: str             # what the planner reads about the tool
    fn: Callable = field(compare=False, repr=False, default=None)


class ToolRegistry:
    def __init__(self, tools, grants):
        self.tools = {t.name: t for t in tools}
        self.grants = frozenset(grants)

    def for_planner(self):
        """The only tool descriptions the planner ever sees."""
        return [{"name": t.name, "effect": t.effect.name,
                 "describe": t.describe}
                for t in self.tools.values() if t.name in self.grants]

    def get(self, name):
        if name not in self.grants:
            raise PermissionError(f"tool not granted: {name}")
        return self.tools[name]


def cascade_tools(fns=None):
    """The tool set the campaign agent in this chapter uses. `fns` maps a tool
    name to its implementation; unmapped tools get a no-op stub."""
    fns = fns or {}

    def stub(name):
        return fns.get(name, lambda **kw: {"tool": name, "ok": True})

    specs = [
        ("discover_data", Effect.READ, True,
         "List the catalog fields and scores that can answer an audience ask."),
        ("build_audience", Effect.WRITE, True,
         "Create an audience in the CDP from a validated audience plan."),
        ("generate_copy", Effect.DRAFT, True,
         "Run the copy pipeline for segments x channels; returns gated assets."),
        ("generate_visuals", Effect.DRAFT, True,
         "Run the visual pipeline for the hero and its variants."),
        ("request_approvals", Effect.WRITE, True,
         "Open approval tasks for every gated asset."),
        ("schedule_email", Effect.PUBLISH, False,
         "Schedule an approved email to an audience at a send time."),
        ("create_ad_campaign", Effect.WRITE, True,
         "Create a paid-social campaign, paused, with a budget and daily cap."),
        ("activate_ad_campaign", Effect.SPEND, False,
         "Switch a paused ad campaign live. Spend starts immediately."),
        ("raise_budget", Effect.SPEND, False,
         "Increase an ad campaign's budget."),
    ]
    return [Tool(n, e, r, d, stub(n)) for n, e, r, d in specs]


CAMPAIGN_AGENT_GRANTS = {
    "discover_data", "build_audience", "generate_copy", "generate_visuals",
    "request_approvals", "schedule_email", "create_ad_campaign",
    "activate_ad_campaign",
}   # raise_budget is deliberately absent


if __name__ == "__main__":
    registry = ToolRegistry(cascade_tools(), CAMPAIGN_AGENT_GRANTS)
    print("The planner sees:")
    for t in registry.for_planner():
        print(f"  {t['effect']:8} {t['name']}")
    try:
        registry.get("raise_budget")
    except PermissionError as err:
        print("Calling an ungranted tool:", err)
