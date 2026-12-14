"""Listing 10.14 - Lineage from a source fact to every placement, and recall
by channel.

`Lineage` records, when an asset is released, which sources it was grounded
on and where it was placed. Indexed by source, it answers the first question
of an incident: what carries this claim, and where is it. `recall` then
applies the action each channel allows and reports the outcome per
placement: recalled (gone), stopped (no further exposure), or out (already
delivered, so a person decides what follows).
"""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from types import SimpleNamespace


@dataclass(frozen=True)
class Placement:
    channel: str      # onsite | email | sms | paid_social | dam
    ref: str          # cache key, send id, ad id, DAM asset id


class Lineage:
    def __init__(self):
        self.by_source = defaultdict(set)
        self.placements = defaultdict(list)

    def record(self, asset_id, sources, placements):
        for source_id in sources:
            self.by_source[source_id].add(asset_id)
        self.placements[asset_id] += placements

    def affected_by(self, source_id):
        return {a: self.placements[a]
                for a in sorted(self.by_source[source_id])}


RECALL = {                                  # channel -> (action, if True)
    "onsite": (lambda p, ref: p.cache.invalidate(ref), "recalled"),
    "dam": (lambda p, ref: p.dam.mark_recalled(ref), "recalled"),
    "paid_social": (lambda p, ref: p.ads.set_status(ref, "paused"),
                    "stopped"),
    "email": (lambda p, ref: p.esp.cancel_send(ref), "recalled"),
}


def recall(source_id, lineage, ports):
    report = []
    for asset_id, placements in lineage.affected_by(source_id).items():
        for pl in placements:
            action, outcome = RECALL.get(pl.channel, (None, None))
            if action is None or not action(ports, pl.ref):
                outcome = "out"             # delivered: needs a person
            report.append((asset_id, pl.channel, pl.ref, outcome))
    return report


# --- in-memory stand-ins for the ports, enough to run the incident ---------
class _Cache:
    def __init__(self):
        self.keys = set()

    def invalidate(self, key):
        self.keys.discard(key)
        return True


class _Esp:
    def __init__(self, sends):
        self.sends = sends                  # send id -> state

    def cancel_send(self, send_id):
        if self.sends[send_id] == "sent":
            return False
        self.sends[send_id] = "cancelled"
        return True


class _Ads:
    def __init__(self):
        self.status = {}

    def set_status(self, ad_id, status):
        self.status[ad_id] = status
        return True


class _Dam:
    def __init__(self):
        self.recalled = set()

    def mark_recalled(self, asset_id):
        self.recalled.add(asset_id)
        return True


def cascade_lineage():
    claim = "cascade-spring-2026:brief#3"       # "63% recycled face fabric"
    rating = "cascade-spring-2026:brief#2"
    lin = Lineage()
    lin.record("em-loyalty-07", [rating, claim],
               [Placement("email", "send-001")])
    lin.record("em-lapsed-09", [rating, claim],
               [Placement("email", "send-002")])
    lin.record("em-reminder-05", [rating, claim],
               [Placement("email", "send-003")])
    lin.record("sms-loyalty-07", [rating, claim],
               [Placement("sms", "sms-001")])
    for i in range(1, 7):
        lin.record(f"hero-cascade-{i:02d}", [rating, claim],
                   [Placement("onsite", f"northpeak:variant:hero:{i:02d}")])
    for i in range(1, 5):
        lin.record(f"ad-feed-{i:02d}", [claim],
                   [Placement("paid_social", f"ad-{i:03d}")])
    for i in range(1, 3):
        lin.record(f"banner-recycled-{i:02d}", [claim],
                   [Placement("dam", f"dam-banner-{i:02d}"),
                    Placement("onsite", f"northpeak:variant:banner:{i:02d}")])
    lin.record("em-tarn-restock", ["tarn-restock-2026:brief#1"],
               [Placement("email", "send-004")])
    ports = SimpleNamespace(
        cache=_Cache(), ads=_Ads(), dam=_Dam(),
        esp=_Esp({"send-001": "sent", "send-002": "sent",
                  "send-003": "scheduled", "send-004": "scheduled"}))
    return claim, lin, ports


if __name__ == "__main__":
    from collections import Counter
    claim, lineage, ports = cascade_lineage()
    affected = lineage.affected_by(claim)
    print(len(affected), "assets carry", claim)
    report = recall(claim, lineage, ports)
    tally = Counter((channel, outcome) for _, channel, _, outcome in report)
    for (channel, outcome), n in sorted(tally.items()):
        print(f"  {channel:12} {outcome:9} {n}")
    for asset_id, channel, ref, outcome in report:
        if outcome == "out":
            print("  needs a person:", asset_id, channel, ref)
