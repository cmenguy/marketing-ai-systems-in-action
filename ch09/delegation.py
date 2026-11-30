"""Companion helper (not a book listing) - Delegating to specialist agents under an effect ceiling.

An orchestrator agent splits the Cascade push across specialists: an audience
agent and a creative agent the brand runs itself, and a media-planning agent run
by the brand's agency on the agency's own infrastructure. Each specialist
publishes an agent card (name, skills, endpoint), the shape agent-to-agent
protocols such as A2A standardize, and work moves between them as tasks with a
lifecycle (submitted, working, input-required, completed, failed, canceled).

Two rules keep delegation safe. Every delegation carries a ceiling on the effect
the delegate may plan for, and a remote agent run by another party gets DRAFT at
most: it proposes, and the brand's own agent acts. And nothing a delegate
returns is trusted as done: its result is a proposed sub-plan that goes through
the orchestrator's own validation, with the ceiling and budget slice checked
on every task, before it merges into the parent plan.

`send` is injected (in production, the A2A client or your own transport), so
this file runs with no network and no key.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from C01_Menguy_MarketingAISystems import (Effect, ToolRegistry,
                                           cascade_tools)

TERMINAL = {"completed", "failed", "canceled", "rejected"}


@dataclass(frozen=True)
class AgentCard:
    name: str
    skills: tuple[str, ...]
    url: str
    remote: bool                  # run by another party?


@dataclass(frozen=True)
class Delegation:
    task_id: str
    skill: str
    brief: dict
    max_effect: Effect            # highest effect the delegate may plan
    budget_usd: float = 0.0


@dataclass
class TaskResult:                 # what comes back over the wire
    task_id: str
    state: str                    # submitted | working | input-required | ...
    question: str = ""
    plan: list = field(default_factory=list)   # proposed tasks


def delegate(d, card, send):
    if d.skill not in card.skills:
        raise ValueError(f"{card.name} does not offer {d.skill}")
    if card.remote and d.max_effect > Effect.DRAFT:
        raise PermissionError(
            "a remote agent proposes; it does not act")
    return send(card.url, d)


def accept(result, d, registry):
    if result.state == "input-required":
        return "ask", [result.question]
    if result.state != "completed":
        return "failed", [result.state]
    problems = []
    for t in result.plan:
        effect = registry.tools[t["tool"]].effect
        if effect > d.max_effect:
            problems.append(f"{t['tool']} is {effect.name}, ceiling "
                            f"{d.max_effect.name}")
    spend = sum(t.get("args", {}).get("budget_usd", 0) for t in result.plan)
    if spend > d.budget_usd:
        problems.append(f"plans ${spend:,.0f} of ${d.budget_usd:,.0f}")
    return ("merge", result.plan) if not problems else ("reject", problems)


AUDIENCE = AgentCard("audience-agent", ("audience-build",),
                     "internal://agents/audience", remote=False)
CREATIVE = AgentCard("creative-agent", ("asset-order",),
                     "internal://agents/creative", remote=False)
MEDIA = AgentCard("agency-media-agent", ("media-plan",),
                  "https://agency.example/a2a", remote=True)


def stub_send(url, d):
    """Stands in for the transport. The agency's agent overreaches: it plans
    to create and also activate the campaign, and at a higher budget."""
    if d.skill == "audience-build":
        return TaskResult(d.task_id, "completed", plan=[
            {"tool": "discover_data", "args": {}},
            {"tool": "build_audience", "args": {"top_k": 10_000}}])
    if d.skill == "media-plan":
        return TaskResult(d.task_id, "completed", plan=[
            {"tool": "create_ad_campaign",
             "args": {"budget_usd": 24_000, "daily_cap_usd": 436}},
            {"tool": "activate_ad_campaign", "args": {}}])
    return TaskResult(d.task_id, "input-required",
                      question="Which placements: feed only, or stories too?")


if __name__ == "__main__":
    registry = ToolRegistry(cascade_tools(), set())
    jobs = [
        (Delegation("d1", "audience-build", {"top_k": 10_000}, Effect.WRITE),
         AUDIENCE),
        (Delegation("d2", "asset-order", {"channels": ["email", "instagram"]},
                    Effect.DRAFT), CREATIVE),
        (Delegation("d3", "media-plan", {"channel": "paid social"},
                    Effect.DRAFT, budget_usd=20_000), MEDIA),
    ]
    for d, card in jobs:
        verdict, detail = accept(delegate(d, card, stub_send), d, registry)
        print(f"{card.name:20} -> {verdict}: {detail}")
    try:
        delegate(Delegation("d4", "media-plan", {}, Effect.SPEND, 20_000),
                 MEDIA, stub_send)
    except PermissionError as err:
        print("granting SPEND to the agency's agent:", err)
