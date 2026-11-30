"""Listing 9.13 - Training the alert model on what marketers did with past alerts.

The ambient classifier (C12) starts on hand-set rules. This file replaces the
middle of it, the choice among log, digest, and notify, with a model trained on
the agent's own notification history.

One training row is one event the agent surfaced: its features at the time
(kind, effect, money at risk, deviation, deadline, owner, hour, channel, pings
already sent that day) and what the owner then did, joined from the platforms'
action logs: acted within the hour, acted later, or dismissed (no action within
a day). Logged events have no label, because nobody saw them.

Two corrections make the history usable:

- Exploration. The classifier surfaces a small random share of events it would
  have held back and records the probability of every decision. Each row is
  weighted by the inverse of that probability (clipped), so the few explored
  rows stand in for the many events like them that the rules never showed.
- Weak digest labels. An action taken from the digest says the event deserved
  surfacing, not that it deserved an interruption, so it counts as "acted
  later" at half weight.

The model is a multinomial logistic regression with an offset per owner and
owner-by-kind crosses. L2 regularization pulls each person's terms toward zero,
so a new hire starts from the team-wide behavior. It outputs two probabilities:
acts within the hour if notified now, and acts at all.

Run it to train on twelve simulated weeks (alert_sim.py), check calibration, and
replay four fresh weeks through the rules and the candidate: the promotion gate
needs zero missed critical events, fast recall above the rules', precision within
three points of theirs, and notification volume inside the budget. The first candidate keeps only the
spend rule in front of the model and fails the gate; the second puts the whole
incident list in front and passes. A third model, trained on a history with no
exploration, shows what selection bias costs: it pings people about event kinds
the rules never surfaced, because it never saw what anyone did with them.
"""
from __future__ import annotations

import math
from collections import Counter

import numpy as np
from sklearn.feature_extraction import DictVectorizer
from sklearn.linear_model import LogisticRegression

from alert_sim import replay, run_history, true_response
from C01_Menguy_MarketingAISystems import Effect

ACTED_1H, ACTED_LATER, DISMISSED = 2, 1, 0
LABEL = {"acted_1h": ACTED_1H, "acted_later": ACTED_LATER,
         "dismissed": DISMISSED}


def features(e, sent_today):
    k = e.kind
    return {f"kind={k}": 1.0,
            f"dev|kind={k}": e.deviation,
            f"urgent|kind={k}": float(e.hours_to_deadline < 12),
            f"hours|kind={k}": math.log1p(e.hours_to_deadline),
            "log_usd": math.log1p(e.usd_at_risk),
            "off_hours": float(e.hour < 8 or e.hour >= 19),
            "shared": float(e.shared),
            "sent_today": float(sent_today),
            f"owner={e.owner}": 1.0,                  # <1>
            f"owner={e.owner}|kind={k}": 1.0}


def training_rows(log, clip=20.0, digest_weight=0.5):
    X, y, w = [], [], []
    for r in log:
        if r.action == "log":
            continue                                  # <2>
        weight = min(clip, 1.0 / r.propensity)        # <3>
        label = LABEL[r.response]
        if r.action == "digest":
            weight *= digest_weight                   # <4>
            label = min(label, ACTED_LATER)
        X.append(features(r.event, r.sent_today))
        y.append(label)
        w.append(weight)
    return X, np.array(y), np.array(w)


def train(log, C=0.5):
    X, y, w = training_rows(log)
    vec = DictVectorizer()
    clf = LogisticRegression(C=C, max_iter=5000)      # <5>
    clf.fit(vec.fit_transform(X), y, sample_weight=w)
    return vec, clf


def as_model(vec, clf):
    """The callable the classifier takes: (P(acts within 1h), P(acts))."""
    col = {c: i for i, c in enumerate(clf.classes_)}

    def model(e, sent_today):
        p = clf.predict_proba(vec.transform([features(e, sent_today)]))[0]
        p_now = p[col[ACTED_1H]]
        return p_now, p_now + p[col[ACTED_LATER]]
    return model


def calibration(model, log, bins=5):
    """Predicted vs. true P(acts within the hour), by band of prediction."""
    rows = [(model(r.event, r.sent_today)[0],
             true_response(r.event, r.sent_today)[0]) for r in log]
    table = []
    for b in range(bins):
        lo, hi = b / bins, (b + 1) / bins
        band = [(p, t) for p, t in rows if lo <= p < hi or (b == bins - 1
                                                            and p == 1.0)]
        if band:
            table.append((lo, hi, len(band),
                          sum(p for p, _ in band) / len(band),
                          sum(t for _, t in band) / len(band)))
    return table


def gate(candidate, current, budget_per_day=1.5, precision_slack=0.03):
    checks = {
        "zero missed critical": not candidate["missed_critical"],
        "fast recall above current":
            candidate["fast_recall"] > current["fast_recall"],
        "precision within 3 points of current":
            candidate["precision"] >= current["precision"] - precision_slack,
        "volume inside budget":
            candidate["notify_per_person_day"] <= budget_per_day,
    }
    return all(checks.values()), checks


def spend_only(e):
    """The first candidate's floor: only spend over its cap skips the model."""
    return e.effect == Effect.SPEND and e.usd_at_risk > 0


def _show(name, r):
    print(f"  {name:24} precision {r['precision']:.2f}  "
          f"fast recall {r['fast_recall']:.2f}  "
          f"pings/person/day {r['notify_per_person_day']:.2f}  "
          f"missed critical {len(r['missed_critical'])}")


if __name__ == "__main__":
    history = run_history(days=84)                    # 12 weeks, rules
    surfaced = Counter(r.action for r in history)
    explored = sum(r.propensity < 0.5 for r in history)
    X, y, w = training_rows(history)
    print(f"history: {len(history)} events, {dict(surfaced)}; "
          f"{explored} explored; {len(y)} training rows")
    print("labels:", {k: int((y == v).sum()) for k, v in LABEL.items()})

    vec, clf = train(history)
    model = as_model(vec, clf)

    print("\ncalibration on the last two training weeks "
          "(predicted vs true P(acts within 1h)):")
    for lo, hi, n, pred, true in calibration(
            model, [r for r in history if r.day >= 70]):
        print(f"  {lo:.1f}-{hi:.1f}  n={n:4}  predicted {pred:.2f}  "
              f"true {true:.2f}")

    blind = as_model(*train(run_history(days=84, explore=False)))

    print("\nreplay on four fresh weeks:")
    current = replay(days=28)
    first = replay(days=28, model=model, hard=spend_only)
    candidate = replay(days=28, model=model)
    no_explore = replay(days=28, model=blind)
    _show("rules (current)", current)
    _show("model, spend rule only", first)
    _show("model", candidate)
    _show("model, no exploration", no_explore)

    def top_pings(r):
        c = Counter(e.kind for e, d in r["decisions"] if d == "notify")
        return ", ".join(f"{k} {n}" for k, n in c.most_common(4))
    print("  most pinged, model:        ", top_pings(candidate))
    print("  most pinged, no exploration:", top_pings(no_explore))

    for name, r in [("model, spend rule only", first), ("model", candidate)]:
        ok, checks = gate(r, current)
        print(f"\npromotion gate, {name}:", "PASS" if ok else "FAIL")
        for check, passed in checks.items():
            print(f"  {'ok  ' if passed else 'FAIL'} {check}")
        for e in r["missed_critical"]:
            print(f"       missed: {e.kind}, deviation {e.deviation:.2f}, "
                  f"{e.hours_to_deadline:.1f}h to deadline, {e.hour}:00")

    print("\nshadow mode: where the model would change the decision")
    moves = Counter((e.kind, a, b) for (e, a), (_, b) in
                    zip(current["decisions"], candidate["decisions"])
                    if a != b)
    for (kind, a, b), n in moves.most_common(8):
        print(f"  {kind:20} {a:>6} -> {b:6} {n:4}")
