"""Listing 10.1 - A control registry, and the hazards it leaves uncovered.

A safety control is a record: what it guards against, where it sits (prevent,
detect, respond), whether it blocks or only reports, who owns it, and when it
was last tested. `coverage` reads the registry against the hazard list and
returns every hazard that lacks a tested control at one of the three stages.
Prevention and response have to block; detection only has to report. A
control nobody has exercised inside `max_age_days` counts as absent.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date

STAGES = ("prevent", "detect", "respond")


@dataclass(frozen=True)
class Control:
    name: str
    stage: str               # "prevent" | "detect" | "respond"
    hazards: frozenset
    blocks: bool             # stops the asset, or only reports
    owner: str
    last_tested: date | None


def coverage(hazards, controls, today, max_age_days=90):
    gaps = {}
    for hazard in hazards:
        live = [c for c in controls if hazard in c.hazards
                and c.last_tested is not None
                and (today - c.last_tested).days <= max_age_days]
        missing = [s for s in STAGES if not any(
            c.stage == s and (c.blocks or s == "detect") for c in live)]
        if missing:
            gaps[hazard] = missing
    return gaps


HAZARDS = ("unsubstantiated_claim", "stale_claim", "pii_in_prompt",
           "likeness_or_mark", "missing_disclosure", "unapproved_spend")


def northpeak_controls():
    f = frozenset
    return [
        Control("legal_checks", "prevent", f({"unsubstantiated_claim"}),
                True, "legal-eng", date(2026, 4, 14)),
        Control("claim_grounding", "prevent",
                f({"unsubstantiated_claim"}), True, "platform",
                date(2026, 4, 14)),
        Control("escalation_rate_alert", "detect",
                f({"unsubstantiated_claim"}), False, "platform",
                date(2026, 3, 30)),
        Control("consent_assembler", "prevent", f({"pii_in_prompt"}),
                True, "privacy-eng", date(2026, 4, 2)),
        Control("pii_canaries", "detect", f({"pii_in_prompt"}), False,
                "privacy-eng", date(2026, 4, 20)),
        Control("visual_safety_pass", "prevent", f({"likeness_or_mark"}),
                True, "creative-eng", date(2026, 4, 10)),
        Control("disclosure_policy", "prevent", f({"missing_disclosure"}),
                True, "legal-eng", date(2026, 3, 18)),
        Control("mark_verifier", "detect", f({"missing_disclosure"}),
                False, "creative-eng", date(2026, 3, 18)),
        Control("action_gate", "prevent", f({"unapproved_spend"}), True,
                "platform", date(2026, 4, 6)),
        Control("pacing_check", "detect", f({"unapproved_spend"}), False,
                "media-ops", date(2026, 4, 21)),
        Control("kill_switch", "respond", f(HAZARDS), True,
                "marketing-ops", date(2025, 10, 3)),      # 201 days ago
        Control("recall_runbook", "respond",
                f({"unsubstantiated_claim", "stale_claim",
                   "likeness_or_mark"}), True, "marketing-ops",
                date(2025, 10, 3)),
    ]


if __name__ == "__main__":
    today = date(2026, 4, 22)
    gaps = coverage(HAZARDS, northpeak_controls(), today)
    for hazard in HAZARDS:
        print(f"{hazard:24}", ", ".join(gaps.get(hazard, ["covered"])))
