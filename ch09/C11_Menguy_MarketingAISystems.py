"""Listing 9.11 - The audience plan: typed, validated against the ask, then compiled.

The planner turns "the 10,000 customers most likely to buy the Cascade" into an
`AudiencePlan`: which score ranks the population, how many to take, for which
purpose (which decides the consent filter), what to exclude, and, when the score
is not a direct measure of the ask, what it stands in for. `validate_audience`
holds the plan to the marketer's request and to the catalog: the score must
exist and be fresh, a proxy must be declared so a human can see the
substitution, the size must match the ask, and sampling is refused unless the
ask allowed it. Only a plan with no problems compiles into the query the CDP
port runs.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from C10_Menguy_MarketingAISystems import NORTHPEAK_CATALOG

CONSENT_FILTER = {
    "email": ("consent.email_marketing", "granted"),
    "advertising": ("consent.ads_sharing", "granted"),
}


@dataclass(frozen=True)
class AudienceAsk:                 # what the marketer actually said
    predicts: str                  # "purchase:cascade"
    top_k: int
    purposes: tuple[str, ...]
    allow_sampling: bool = False


@dataclass(frozen=True)
class AudiencePlan:                # what the planner proposes
    score: str
    top_k: int
    purpose: str
    exclude_skus: tuple[str, ...] = ()
    proxy_for: str | None = None
    sample_rate: float = 1.0


def validate_audience(plan, ask, catalog, today):
    problems = []
    card = catalog.score(plan.score)
    if card is None:
        return [f"no such score: {plan.score}"]
    if (today - card.refreshed).days > 2 * card.cadence_days:
        problems.append(f"{plan.score} is stale")
    if card.predicts != ask.predicts and plan.proxy_for != ask.predicts:
        problems.append(f"{plan.score} predicts {card.predicts}; "
                        f"declare it as a proxy for {ask.predicts}")
    if plan.top_k != ask.top_k:
        problems.append(f"size {plan.top_k} differs from ask {ask.top_k}")
    if plan.sample_rate < 1.0 and not ask.allow_sampling:
        problems.append("sampling was not allowed by the ask")
    if plan.purpose not in ask.purposes:
        problems.append(f"purpose {plan.purpose} not in the ask")
    return problems


def compile_query(plan):
    field, value = CONSENT_FILTER[plan.purpose]
    where = [(field, "=", value)]
    where += [("purchases.sku", "not contains", s) for s in plan.exclude_skus]
    return {"rank_by": plan.score, "order": "desc",
            "limit": plan.top_k, "where": where}


def check_size(expected, actual, tolerance=0.1):
    """After the CDP runs the query: a short audience is a finding, not a
    number to quietly accept."""
    return abs(actual - expected) <= tolerance * expected


if __name__ == "__main__":
    today = date(2026, 4, 1)
    ask = AudienceAsk("purchase:cascade", 10_000, ("email", "advertising"))
    proposals = {
        "invented score": AudiencePlan("cascade_purchase_propensity",
                                       10_000, "email"),
        "stale exact score": AudiencePlan("cascade_waitlist_affinity",
                                          10_000, "email"),
        "undeclared proxy": AudiencePlan("outerwear_propensity_v3",
                                         10_000, "email"),
        "silent sample": AudiencePlan("outerwear_propensity_v3", 10_000,
                                      "email", proxy_for="purchase:cascade",
                                      sample_rate=0.05),
        "declared proxy": AudiencePlan("outerwear_propensity_v3", 10_000,
                                       "advertising",
                                       exclude_skus=("NP-CASCADE",),
                                       proxy_for="purchase:cascade"),
    }
    for label, plan in proposals.items():
        problems = validate_audience(plan, ask, NORTHPEAK_CATALOG, today)
        print(f"{label:18} -> {problems or 'ok'}")
    print(compile_query(proposals["declared proxy"]))
    print("8,700 returned for an ask of 10,000 is within 10% of it:",
          check_size(10_000, 8_700))
