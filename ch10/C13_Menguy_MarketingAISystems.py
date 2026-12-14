"""Listing 10.13 - A scoped kill switch, checked wherever the system acts.

A stop names a scope and a value: one campaign, one channel, one asset, one
source fact, one model version, one prompt, a tenant, or everything. Every
act point (generate, publish, serve, spend) asks the switch before it acts,
passing what it is about to do. When the flag store cannot be read, the
switch answers by the kind of action: steps that publish or spend stop, and
the serving path falls back to the approved static default.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone


@dataclass(frozen=True)
class Stop:
    scope: str     # global|tenant|campaign|channel|asset|source|model|prompt
    value: str
    reason: str
    by: str
    at: str


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class StoreDown(Exception):
    pass


class KillSwitch:
    def __init__(self, store):
        self.store = store                  # anything with load() and save()

    def engage(self, scope, value, reason, by):
        stop = Stop(scope, value, reason, by, now())
        self.store.save(self.store.load() + [stop])
        return stop

    def release(self, scope, value):
        self.store.save([s for s in self.store.load()
                         if (s.scope, s.value) != (scope, value)])

    def check(self, action, on_outage="stop"):
        try:
            stops = self.store.load()
        except StoreDown:
            return on_outage, None          # "stop" or "fallback"
        for s in stops:
            target = action.get(s.scope, ())
            hit = (s.scope == "global" or s.value == target
                   or (isinstance(target, (tuple, list, set))
                       and s.value in target))
            if hit:
                return "stop", s
        return "go", None


class MemoryStore:
    def __init__(self):
        self.stops, self.down = [], False

    def load(self):
        if self.down:
            raise StoreDown()
        return list(self.stops)

    def save(self, stops):
        self.stops = list(stops)


if __name__ == "__main__":
    store = MemoryStore()
    switch = KillSwitch(store)
    hero = {"tenant": "northpeak", "campaign": "cascade-spring-2026",
            "channel": "onsite", "asset": "hero-cascade-0412",
            "source": ("cascade-spring-2026:brief#2",
                       "cascade-spring-2026:brief#3"),
            "model": "final-2026-02", "prompt": "hero@19be"}
    tarn = {**hero, "campaign": "tarn-restock-2026", "asset": "hero-tarn-01",
            "source": ("tarn-restock-2026:brief#1",)}
    print("before:", switch.check(hero)[0], switch.check(tarn)[0])
    switch.engage("source", "cascade-spring-2026:brief#3",
                  "recycled content is 52% on run 2, not 63%",
                  "marketing-ops:jlee")
    verdict, stop = switch.check(hero)
    print("after: ", verdict, f"({stop.reason}; {stop.by})",
          "| other campaign:", switch.check(tarn)[0])
    store.down = True
    print("flag store down: publish ->", switch.check(hero)[0],
          "| serve ->", switch.check(hero, on_outage="fallback")[0])
