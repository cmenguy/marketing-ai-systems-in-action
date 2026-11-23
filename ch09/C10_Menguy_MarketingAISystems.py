"""Listing 9.10 - Data discovery: the catalog the audience agent plans against.

An audience agent cannot plan against a CDP it cannot see. The catalog gives it
three things to read: the profile fields (with their meaning, not just their
names), the consent fields that decide who may be used for what, and the score
inventory, every model score the organization maintains with what it predicts,
how fresh it is, and how much of the population it covers.

`discover` answers one question for the planner: which existing scores can rank
customers for this need? It returns exact matches first, then category-level
proxies flagged as proxies, each with its age and a staleness flag. The planner
picks from that list. It never names a score the list did not contain.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date


@dataclass(frozen=True)
class FieldCard:
    path: str
    type: str
    meaning: str


@dataclass(frozen=True)
class ScoreCard:
    name: str
    predicts: str            # "purchase:outerwear", "purchase:cascade", ...
    refreshed: date
    cadence_days: int
    coverage: float          # share of profiles that carry the score
    owner: str


@dataclass(frozen=True)
class Catalog:
    fields: tuple[FieldCard, ...]
    scores: tuple[ScoreCard, ...]

    def score(self, name):
        return next((s for s in self.scores if s.name == name), None)


def discover(catalog, need, product_category, today):
    """Scores that can rank customers for `need`, best evidence first."""
    out = []
    for s in catalog.scores:
        exact = s.predicts == need
        proxy = s.predicts == f"purchase:{product_category}"
        if not (exact or proxy):
            continue
        age = (today - s.refreshed).days
        out.append({"score": s.name, "predicts": s.predicts,
                    "proxy": not exact, "age_days": age,
                    "stale": age > 2 * s.cadence_days,
                    "coverage": s.coverage})
    return sorted(out, key=lambda c: (c["stale"], c["proxy"], c["age_days"]))


NORTHPEAK_CATALOG = Catalog(
    fields=(
        FieldCard("profile.segment", "enum",
                  "loyalty | lapsed_12mo | prospect, from purchase recency"),
        FieldCard("profile.region", "enum", "market the profile lives in"),
        FieldCard("purchases.sku", "string[]", "SKUs bought, all time"),
        FieldCard("consent.email_marketing", "enum",
                  "granted | denied | unknown; required to email"),
        FieldCard("consent.ads_sharing", "enum",
                  "granted | opted_out; opted_out excludes from ad audiences"),
    ),
    scores=(
        ScoreCard("outerwear_propensity_v3", "purchase:outerwear",
                  date(2026, 3, 30), 7, 0.91, "data-science"),
        ScoreCard("email_engagement_v2", "engage:email",
                  date(2026, 3, 31), 7, 0.88, "crm"),
        ScoreCard("churn_risk_v1", "churn:any",
                  date(2026, 3, 1), 30, 0.95, "data-science"),
        ScoreCard("cascade_waitlist_affinity", "purchase:cascade",
                  date(2025, 11, 12), 7, 0.04, "growth"),
    ),
)


if __name__ == "__main__":
    today = date(2026, 4, 1)
    for c in discover(NORTHPEAK_CATALOG, "purchase:cascade", "outerwear",
                      today):
        print(f"{c['score']:26} proxy={c['proxy']!s:5} "
              f"age={c['age_days']:3}d stale={c['stale']!s:5} "
              f"coverage={c['coverage']:.0%}")
