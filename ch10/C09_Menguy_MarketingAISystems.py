"""Listing 10.9 - A representation audit for generated imagery.

Sample many generations for one brief, tag who appears in each (by trained
annotators, or a tagging model checked against them), and compare the shares
with the range the brand set for that attribute. The comparison uses a Wilson
interval, so a small sample cannot produce a finding from noise, and the
audit refuses to run below a minimum sample.
"""
from __future__ import annotations

import random
from collections import Counter
from math import sqrt


def wilson(k, n, z=1.96):
    p = k / n
    centre = p + z * z / (2 * n)
    spread = z * sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return ((centre - spread) / (1 + z * z / n),
            (centre + spread) / (1 + z * z / n))


def representation_audit(tags, target, min_n=200):
    n = len(tags)
    if n < min_n:
        return [("sample", n, f"need at least {min_n} tagged images")]
    counts = Counter(tags)
    findings = []
    for group, (floor, ceiling) in target.items():
        low, high = wilson(counts[group], n)
        if high < floor:
            findings.append((group, counts[group] / n, f"under {floor:.0%}"))
        elif low > ceiling:
            findings.append((group, counts[group] / n, f"over {ceiling:.0%}"))
    return findings


# Northpeak's target for the perceived age of people in lifestyle imagery,
# set by the brand team from who buys the product.
AGE_TARGET = {"18-34": (0.25, 0.45), "35-54": (0.30, 0.50),
              "55+": (0.15, 0.35)}


def stub_tags(n, shares, seed=11):
    rng = random.Random(seed)
    groups, weights = zip(*shares.items())
    return rng.choices(groups, weights=weights, k=n)


if __name__ == "__main__":
    default_model = {"18-34": 0.78, "35-54": 0.19, "55+": 0.03}
    cast_brief = {"18-34": 0.36, "35-54": 0.40, "55+": 0.24}
    print("60 images:", representation_audit(
        stub_tags(60, default_model), AGE_TARGET))
    for name, shares in (("default prompt", default_model),
                         ("casting in the brief", cast_brief)):
        tags = stub_tags(400, shares)
        found = representation_audit(tags, AGE_TARGET)
        print(f"{name:21}", [(g, f"{s:.0%}", why) for g, s, why in found]
              or "within target")
