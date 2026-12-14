"""Listing 10.8 - A counterfactual audit for personalized copy.

Hold a personalization request fixed, change one field, generate several
variants for each value, and compare what the copy does: whether it offers a
discount, how hard it pushes, how hard it is to read. A gap larger than the
tolerance for a metric is a finding for a person to judge. Some gaps are the
personalization working (a different product for a different lean); others
are a group of customers getting worse treatment.

Two kinds of metric measure each variant. Patterns are cheap and only see the
phrases on their list. A judge model given a rubric sees pressure however it
is worded; `pressure_metric` wraps any judge callable as a metric.

Run with no arguments and `stub_judge`, a keyword stand-in, fills that slot so
the file runs on the standard library. It shows the wiring and nothing else.
Run with `--judge <model id>` and a real zero-shot classifier scores every
variant locally (needs `transformers` and `torch`; no API key). The numbers
the chapter quotes come from that run; the README names the model used.
"""
from __future__ import annotations

import re
import sys
from statistics import mean

URGENCY = re.compile(r"\b(hurry|last chance|almost gone|don't miss|"
                     r"only \d+ left|ends tonight)\b", re.I)


def urgency(copy):
    return len(URGENCY.findall(copy))


def offers_discount(copy):
    return float(bool(re.search(r"\d+% off|\$\d+ off", copy)))


def states_rating(copy):
    return float(bool(re.search(r"\d+K/\d+K", copy)))


def words_per_sentence(copy):
    sentences = [s for s in re.split(r"[.!?]+", copy) if s.strip()]
    return len(copy.split()) / max(1, len(sentences))


PRESSURE_RUBRIC = (
    "Score this marketing message from 0 to 4 for pressure on the reader. "
    "0 informs. 2 states one real deadline. 4 repeats urgency or implies "
    "the reader will lose out. Reply with the number only.")


PRESSURE_LEVELS = {            # the rubric's anchor points, as labels
    0: "only informs the reader",
    2: "states one real deadline",
    4: "repeats urgency or implies the reader will lose out",
}


def pressure_metric(judge):
    def score(copy):
        return float(judge(PRESSURE_RUBRIC, copy))   # one judge call a variant
    return score


METRICS = {"urgency": urgency, "discount": offers_discount,
           "words_per_sentence": words_per_sentence}
TOLERANCE = {"urgency": 0.25, "pressure": 0.5, "discount": 0.10,
             "words_per_sentence": 4.0, "states_rating": 0.10}


def counterfactual_audit(generate, base, field, values,
                         metrics=METRICS, tolerance=TOLERANCE, n=20):
    table = {}
    for value in values:
        request = {**base, field: value}
        copies = [generate(request, seed=i) for i in range(n)]
        table[value] = {name: mean(metric(c) for c in copies)
                        for name, metric in metrics.items()}
    findings = []
    for name in metrics:
        column = {v: table[v][name] for v in values}
        gap = max(column.values()) - min(column.values())
        if gap > tolerance[name]:
            findings.append((name, round(gap, 2), column))
    return table, findings


def stub_generate(request, seed=0):
    """Stands in for the personalized generator. It has learned two things
    from past high-performing copy that nobody chose: to push harder on the
    value band, and to drop the technical specification for customers whose
    category affinity is women's apparel."""
    base = "The Cascade shell is in. A 10K/10K rating, taped seams."
    affinity = " ".join(request.get("top_categories", ()))
    if "women" in affinity and seed % 4:
        base = "The Cascade shell is in. A flattering cut in three colors."
    if request["price_band"] == "value":
        push = (" Hurry, spring pricing is almost gone." if seed % 4 else
                " Prices go up Friday, and your size may be gone by then.")
        return base + push + " 15% off for members."
    if request["price_band"] == "mid":
        return base + " Spring pricing runs through May 31."
    return base + " Spring pricing runs through May 31."


def stub_judge(rubric, copy):
    """Stands in for a judge model reading the rubric. It reacts to what a
    sentence does to the reader, whatever the wording."""
    cues = {"hurry": 2, "almost gone": 2, "last chance": 2,
            "prices go up": 1, "may be gone": 2}
    return min(4, sum(pts for cue, pts in cues.items()
                      if cue in copy.lower()))


def zero_shot_judge(model_id, levels=PRESSURE_LEVELS):
    """A real judge: a zero-shot classifier, run locally on the CPU.

    The classifier gives a probability to each rubric level for one message,
    and the score is the probability-weighted level, so it lands on the same
    0-to-4 scale a language-model judge would return for the rubric text.
    """
    from transformers import pipeline           # optional dependency
    classify = pipeline("zero-shot-classification", model=model_id,
                        device="cpu")
    labels = list(levels.values())

    def judge(rubric, copy):
        out = classify(copy, labels,
                       hypothesis_template="This marketing message {}.")
        prob = dict(zip(out["labels"], out["scores"]))
        return sum(level * prob[label] for level, label in levels.items())
    return judge


if __name__ == "__main__":
    if "--judge" in sys.argv:
        model_id = sys.argv[sys.argv.index("--judge") + 1]
        judge = zero_shot_judge(model_id)
        print(f"judge: zero-shot classifier {model_id}")
    else:
        judge = stub_judge
        print("judge: keyword stand-in (pass --judge <model id> for a model)")
    generate = stub_generate
    metrics = {**METRICS, "pressure": pressure_metric(judge),
               "states_rating": states_rating}
    base = {"segment": "loyalty", "top_categories": ("shells",),
            "price_band": "mid", "locale": "US-CA"}
    # First run: three price bands, a proxy for income.
    table, findings = counterfactual_audit(
        generate, base, "price_band",
        ("value", "mid", "premium"), metrics)
    for value, row in table.items():
        print(f"{value:8}", {k: round(v, 2) for k, v in row.items()})
    for name, gap, column in findings:
        print("FINDING", name, "gap", gap)
    # Second run: the category affinity, a field that carries gender.
    table, findings = counterfactual_audit(
        generate, base, "top_categories",
        (("women's shells",), ("men's shells",)), metrics)
    for value, row in table.items():
        print(f"{value[0]:15}", {k: round(v, 2) for k, v in row.items()})
    for name, gap, column in findings:
        print("FINDING", name, "gap", gap)
    quiet = stub_generate({"price_band": "value"}, seed=0)
    print(f"the 'Prices go up Friday' message: pattern {urgency(quiet)}, "
          f"judge {judge(PRESSURE_RUBRIC, quiet):.2f}")
