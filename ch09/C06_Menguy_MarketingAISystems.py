"""Listing 9.6 - A skill: Northpeak's campaign-launch procedure as a SKILL.md.

The listing itself is a markdown file, skills/campaign-launch/SKILL.md. This file
runs it the way an agent would: read the skill's name and description, load the
body once the brief calls for it, then run the preflight script the body points to
on a plan before returning that plan.

Two example plans sit next to this file:

- plan.json: the Cascade plan from listing 9.2, which passes.
- plan_bad.json: the same plan with a $600 daily cap and an activation step that
  waits on nothing, which fails with four problems.

`skill_loader.py` holds the loader. Runs with no API key.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

from C01_Menguy_MarketingAISystems import (CAMPAIGN_AGENT_GRANTS,
                                           ToolRegistry, cascade_tools)
from C02_Menguy_MarketingAISystems import CASCADE_PLAN
from skill_loader import activate, index_skills

HERE = Path(__file__).parent


def run_preflight(card, plan_path):
    """Run the skill's bundled script; returns (passed, its output)."""
    script = card.folder / "scripts" / "preflight.py"
    done = subprocess.run([sys.executable, str(script), str(plan_path)],
                          capture_output=True, text=True)
    if done.returncode not in (0, 1):
        raise RuntimeError(done.stderr)
    if done.returncode == 1 and "preflight: FAIL" not in done.stdout:
        raise RuntimeError(done.stderr)      # the script crashed
    return done.returncode == 0, done.stdout.strip()


if __name__ == "__main__":
    launch = next(c for c in index_skills() if c.name == "campaign-launch")
    print(f"{launch.name}: {launch.description}\n")

    registry = ToolRegistry(cascade_tools(), CAMPAIGN_AGENT_GRANTS)
    print(activate(launch, registry))

    assert json.loads((HERE / "plan.json").read_text()) == CASCADE_PLAN, \
        "plan.json no longer matches the plan in listing 9.2"
    for name in ("plan.json", "plan_bad.json"):
        passed, output = run_preflight(launch, HERE / name)
        print(f"\n=== preflight on {name} ===\n{output}")
