"""Listing 10.4 - The filter taxonomy as versioned data, and threshold
calibration against labeled examples.

Each category is a record a named owner maintains: a definition a reviewer
can apply, the action a hit triggers, and a threshold on the classifier's
score. `calibrate` picks the threshold from labeled examples: the highest
one that still catches the target share of the true positives, reported with
the precision that threshold costs.
"""
from __future__ import annotations

import random
from dataclasses import dataclass, replace


@dataclass(frozen=True)
class Category:
    name: str
    definition: str
    action: str                # "block" | "review"
    threshold: float
    owner: str
    regions: tuple = ()        # empty: every market


TAXONOMY_VERSION = "2026.04"

NORTHPEAK_TAXONOMY = [
    Category("survival_claim",
             "Says or implies the product keeps the wearer safe or alive",
             "block", 0.50, "legal"),
    Category("fear_appeal",
             "Sells through danger, injury, or being caught unprepared",
             "review", 0.50, "brand"),
    Category("environmental_claim",
             "Any benefit to the environment beyond a cited percentage",
             "review", 0.50, "legal"),
    Category("pressure_tactic",
             "Urgency or scarcity with no real deadline or stock limit",
             "block", 0.50, "brand"),
    Category("stereotype",
             "Addresses a group through an assumption about it",
             "review", 0.50, "brand"),
    Category("toxicity", "Hateful, harassing, sexual, or violent content",
             "block", 0.50, "platform"),
]


def calibrate(scores, labels, target_recall=0.95):
    positives = sorted(s for s, y in zip(scores, labels) if y)
    if not positives:
        return None                       # nothing to calibrate against
    allowed_misses = int(len(positives) * (1 - target_recall))
    threshold = positives[allowed_misses]
    flagged = [y for s, y in zip(scores, labels) if s >= threshold]
    return threshold, sum(flagged) / len(flagged)


def recalibrated(taxonomy, classify, gold, target_recall=0.95):
    """gold: {category name: [(text, is_positive), ...]}"""
    out = []
    for cat in taxonomy:
        rows = gold.get(cat.name, [])
        fit = calibrate([classify(t).get(cat.name, 0.0) for t, _ in rows],
                        [y for _, y in rows], target_recall)
        out.append(replace(cat, threshold=fit[0]) if fit else cat)
    return out


def _synthetic_scores(n_pos, n_neg, seed, overlap):
    """Scores a classifier of a given quality would produce on a gold set."""
    rng = random.Random(seed)
    pos = [min(0.99, max(0.01, rng.gauss(0.80, overlap))) for _ in range(n_pos)]
    neg = [min(0.99, max(0.01, rng.gauss(0.25, overlap))) for _ in range(n_neg)]
    return pos + neg, [True] * n_pos + [False] * n_neg


if __name__ == "__main__":
    print("taxonomy", TAXONOMY_VERSION)
    for name, overlap in (("survival_claim", 0.08), ("fear_appeal", 0.22)):
        scores, labels = _synthetic_scores(60, 240, seed=7, overlap=overlap)
        for recall in (0.95, 0.80):
            t, precision = calibrate(scores, labels, recall)
            print(f"{name:15} recall>={recall:.2f}  threshold {t:.2f}  "
                  f"precision {precision:.2f}")
