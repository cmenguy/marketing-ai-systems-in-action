"""Listing 10.7 - Bias in a safety control, read from stored gate reports.

A check that was calibrated on English copy can hold other languages more
often. The hold rate alone does not say whether the copy or the check is at
fault. The share of holds that a reviewer then approved does: when people who
read the copy overturn most of what a check held, the check is wrong for
that group. `hold_rates` returns both rates per group from records the gate
already writes, with no new model calls.
"""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass


@dataclass(frozen=True)
class GateRecord:
    locale: str
    held_by: tuple             # names of the checks that held the asset
    decision: str | None       # reviewer: "approved" | "rejected" | None


def hold_rates(records, check, group=lambda r: r.locale):
    total, held, overturned = Counter(), Counter(), Counter()
    for r in records:
        g = group(r)
        total[g] += 1
        if check in r.held_by:
            held[g] += 1
            overturned[g] += r.decision == "approved"   # reviewer disagreed
    return {g: (held[g] / total[g],
                overturned[g] / held[g] if held[g] else 0.0)
            for g in total}


def quarter_of_reports():
    """One quarter of Northpeak gate reports: (assets, held, overturned)."""
    counts = {"en-US": (1000, 120, 26), "de-DE": (400, 124, 79),
              "ja-JP": (250, 95, 67)}
    records = []
    for locale, (assets, held, overturned) in counts.items():
        records += [GateRecord(locale, ("brand_voice",), "approved")] * overturned
        records += [GateRecord(locale, ("brand_voice",), "rejected")] * (
            held - overturned)
        records += [GateRecord(locale, (), None)] * (assets - held)
    return records


if __name__ == "__main__":
    rates = hold_rates(quarter_of_reports(), "brand_voice")
    for locale, (hold, overturn) in rates.items():
        print(f"{locale}  held {hold:.0%}  overturned {overturn:.0%}")
