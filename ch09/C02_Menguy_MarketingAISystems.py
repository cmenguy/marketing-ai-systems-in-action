"""Listing 9.2 - The planner: the prompt it sends, the model call, and its answer.

The planner turns a marketer's brief into the JSON plan that listing 9.3 types and
validates. Everything in its prompt comes from outside the model: the tool lines
from the registry's grants, the policy lines from the brand's rules, the brief from
the marketer, and on a retry the problems the validator found. The model returns
either a plan or a question, and a question stops planning instead of letting the
model guess at a missing fact.

`llm` is injected: any callable that takes a prompt and a JSON schema and returns
the model's JSON text. In production it wraps the strong tier's structured-output
call. Here `scripted_llm` replays canned answers, so the file runs with no key.
"""
from __future__ import annotations

import json

from C01_Menguy_MarketingAISystems import (CAMPAIGN_AGENT_GRANTS,
                                           ToolRegistry, cascade_tools)

PLANNER_PROMPT = """\
You plan marketing campaigns for Northpeak. Turn the brief
into tasks the campaign agent will execute.

Tools you may use, and nothing else:
{tools}

Brand policy. The validator rejects any plan that breaks it:
{policy}

Rules:
- Each task calls one tool. "after" lists the task ids it waits on.
- Put any media spend in a "budget_usd" argument.
- Create ad campaigns paused and activate them in a separate task.
- Never write copy yourself; order it with a generation tool.
- If the brief lacks something you need to plan, ask a question.
- "why" is one sentence a campaign manager would accept.

<brief>
{brief}
</brief>
{feedback}
Return JSON: {{"tasks": [...]}} or {{"question": "..."}}"""

# The contract between the planner and everything downstream of it. Pass it to
# the model API's structured-output option where the API has one.
PLAN_SCHEMA = {
    "type": "object",
    "oneOf": [
        {"required": ["tasks"], "properties": {"tasks": {
            "type": "array",
            "items": {
                "type": "object",
                "required": ["id", "tool", "args", "why"],
                "properties": {
                    "id": {"type": "string"},
                    "tool": {"type": "string"},
                    "args": {"type": "object"},
                    "after": {"type": "array", "items": {"type": "string"}},
                    "why": {"type": "string"},
                },
            },
        }}},
        {"required": ["question"],
         "properties": {"question": {"type": "string"}}},
    ],
}

CASCADE_POLICY = [
    "Daily ad cap = budget / days in flight, never above $500.",
    "Email sends 08:00-20:00 local time, at least 24 hours ahead.",
    "At most three marketing emails per customer per week.",
    "Every asset is approved before any send or spend step.",
]


class NeedsInput(Exception):
    """The planner cannot plan without an answer from the marketer."""


def make_planner(llm, policy):
    def planner(brief, tools, feedback=()):
        prompt = PLANNER_PROMPT.format(
            tools="\n".join(f"- {t['name']} ({t['effect']}): "
                            f"{t['describe']}" for t in tools),
            policy="\n".join(f"- {p}" for p in policy),
            brief=brief,
            feedback="".join(f"\nYour last plan was rejected: {p}"
                             for p in feedback))
        out = parse_json(llm(prompt, schema=PLAN_SCHEMA))
        if "question" in out:
            raise NeedsInput(out["question"])
        return out
    return planner


def parse_json(text):
    """Models without a structured-output option sometimes wrap JSON in a
    markdown fence; strip it before parsing."""
    text = text.strip()
    if text.startswith("```"):
        text = text.split("\n", 1)[1].rsplit("```", 1)[0]
    return json.loads(text)


CASCADE_BRIEF = ("Push the Cascade this spring to the 10,000 customers most "
                 "likely to buy it. Email plus paid social, $20,000 media "
                 "budget, live April 7, through May 31.")

# The answer a good planning model returns for the Cascade brief.
CASCADE_PLAN = {"tasks": [
    {"id": "t1", "tool": "discover_data",
     "args": {"need": "purchase:cascade"},
     "why": "Find a score that ranks customers for this product."},
    {"id": "t2", "tool": "build_audience", "after": ["t1"],
     "args": {"top_k": 10_000, "purposes": ["email", "advertising"]},
     "why": "The brief asks for the 10,000 most likely buyers."},
    {"id": "t3", "tool": "generate_copy", "after": ["t2"],
     "args": {"segments": ["loyalty", "lapsed_12mo", "prospect"],
              "channels": ["email", "instagram"]},
     "why": "Copy for each segment present in the audience."},
    {"id": "t4", "tool": "generate_visuals",
     "args": {"placements": ["email_hero", "feed_4x5"]},
     "why": "Hero for email and a feed creative for paid social."},
    {"id": "t5", "tool": "request_approvals", "after": ["t3", "t4"],
     "args": {}, "why": "Every asset clears its required flows."},
    {"id": "t6", "tool": "schedule_email", "after": ["t5"],
     "args": {"send_at": "2026-04-07T10:00"},
     "why": "Launch day, mid-morning local time."},
    {"id": "t7", "tool": "create_ad_campaign", "after": ["t5"],
     "args": {"budget_usd": 20_000, "daily_cap_usd": 364},
     "why": "Full budget across 55 days, created paused."},
    {"id": "t8", "tool": "activate_ad_campaign", "after": ["t7"],
     "args": {"go_live": "2026-04-07"},
     "why": "Spend starts on launch day."},
]}


def scripted_llm(*answers):
    """A stand-in model that returns canned JSON answers in order and keeps
    every prompt it was sent, so a demo or a test can inspect them."""
    queue = [json.dumps(a) for a in answers]
    prompts = []

    def llm(prompt, schema=None):
        prompts.append(prompt)
        return queue.pop(0) if len(queue) > 1 else queue[0]
    llm.prompts = prompts
    return llm


if __name__ == "__main__":
    registry = ToolRegistry(cascade_tools(), CAMPAIGN_AGENT_GRANTS)

    strong_tier_llm = scripted_llm(CASCADE_PLAN)   # your model call goes here
    planner = make_planner(strong_tier_llm, CASCADE_POLICY)
    plan = planner(CASCADE_BRIEF, registry.for_planner())
    print("=== prompt sent to the model ===")
    print(strong_tier_llm.prompts[0])
    print("\n=== plan returned ===")
    for t in plan["tasks"]:
        after = ",".join(t.get("after", [])) or "-"
        print(f"  {t['id']} {t['tool']:21} after {after:6} {t['why']}")

    vague = make_planner(scripted_llm({"question":
        "What is the media budget for paid social, and which markets?"}),
        CASCADE_POLICY)
    try:
        vague("Push the Cascade on email and paid social this spring.",
              registry.for_planner())
    except NeedsInput as q:
        print("\nVague brief -> question for the marketer:", q)
