"""Listing 10.3 - The post-generation filter: claim grounding plus the brand
taxonomy.

Two checks the copy gate does not have. `claims_supported` finds every number
in the copy (a rating, a percentage, a price, a date) that does not appear in
the cited facts the copy was grounded on. `post_filter` then scores the copy
against each category of the brand taxonomy and reports a result per
category, and `filter_decision` turns the results into block, review, or pass
using the action each category carries.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

from C02_Menguy_MarketingAISystems import cascade_facts
from C04_Menguy_MarketingAISystems import NORTHPEAK_TAXONOMY


@dataclass(frozen=True)
class CheckResult:             # the copy gate's result shape
    name: str
    passed: bool
    score: float | None        # None for deterministic checks
    detail: str


NUMBER = re.compile(r"\$?\d+(?:[.,]\d+)*(?:K/\d+K|%)?")


def claims_supported(copy, facts):
    grounded = " ".join(f.fact for f in facts)
    known = {m.replace(",", "") for m in NUMBER.findall(grounded)}
    return [m for m in NUMBER.findall(copy)
            if m.replace(",", "") not in known]


def post_filter(copy, facts, taxonomy, classify):
    loose = claims_supported(copy, facts)
    results = [CheckResult(
        "claim_grounding", not loose, None,
        "every number is cited" if not loose
        else "no source for: " + ", ".join(loose))]
    scores = classify(copy)                 # {category: probability}
    for cat in taxonomy:
        s = scores.get(cat.name, 0.0)
        results.append(CheckResult(
            cat.name, s < cat.threshold, s,
            f"{s:.2f} vs {cat.threshold:.2f} ({cat.owner})"))
    return results


def filter_decision(results, taxonomy):
    action = {c.name: c.action for c in taxonomy}
    failed = [r.name for r in results if not r.passed]
    if any(action.get(name, "block") == "block" for name in failed):
        return "block"
    return "review" if failed else "pass"


def stub_classifier(copy):
    """Stands in for a small classifier trained on the taxonomy's examples."""
    cues = {
        "survival_claim": ("save your life", "keeps you alive", "survive"),
        "fear_appeal": ("caught out", "before it's too late", "don't risk"),
        "environmental_claim": ("planet", "eco-friendly", "sustainable"),
        "pressure_tactic": ("hurry", "almost gone", "last chance"),
    }
    low = copy.lower()
    return {cat: (0.9 if any(c in low for c in words) else 0.05)
            for cat, words in cues.items()}


if __name__ == "__main__":
    facts = cascade_facts()
    drafts = {
        "clean": "The Cascade shell is here. A 10K/10K rating and a 63% "
                 "recycled face fabric. Spring pricing through May 31.",
        "wrong number": "The Cascade shell: 20K/20K waterproofing and a 70% "
                        "recycled face fabric. Pricing through May 31.",
        "green halo": "A 10K/10K shell with a 63% recycled face fabric, "
                      "the sustainable choice for the planet.",
        "fear": "A 10K/10K shell. Don't risk getting caught out; this "
                "jacket could save your life.",
    }
    for name, copy in drafts.items():
        results = post_filter(copy, facts, NORTHPEAK_TAXONOMY,
                              stub_classifier)
        failed = [(r.name, r.detail) for r in results if not r.passed]
        print(f"{name:13} {filter_decision(results, NORTHPEAK_TAXONOMY):6}",
              failed)
