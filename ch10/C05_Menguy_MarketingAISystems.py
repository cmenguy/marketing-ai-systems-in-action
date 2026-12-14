"""Listing 10.5 - Redaction for free text: patterns, a checksum, and an
injected, scored entity detector.

The first two layers are deterministic. The third is a model: `detect(text)`
returns `(start, end, kind, score)` spans and `min_score` decides which ones
count. Any detector with that shape fits: a fine-tuned or zero-shot entity
model, or a language-model pass, run inside your own boundary. `stub_detect`
stands in for one so the file runs on the standard library, and
`gliner_detect` shows the adapter for a real zero-shot model.

`redact` replaces what it finds with typed placeholders, numbered so the same
value gets the same placeholder inside one document, and returns the counts
by type. The counts are safe to log; the values never leave the function.
`leak_recall` measures the redactor the only way that means anything: plant
synthetic identifiers in text and count how many come out the other side.
"""
from __future__ import annotations

import re
from collections import Counter

PATTERNS = [                   # order is priority when two matches overlap
    ("EMAIL", r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+"),
    ("CARD", r"\b\d(?:[ -]?\d){12,18}\b"),
    ("PHONE", r"\+?\d[\d ().-]{8,}\d"),
    ("ORDER", r"\bNP-\d{6,}\b"),
]


def luhn(number):
    digits = [int(d) for d in re.sub(r"\D", "", number)][::-1]
    total = sum(d if i % 2 == 0 else (d * 2 - 9 if d > 4 else d * 2)
                for i, d in enumerate(digits))
    return len(digits) >= 13 and total % 10 == 0


def find_spans(text, detect=None, min_score=0.35):
    spans = []
    for rank, (kind, pattern) in enumerate(PATTERNS):
        for m in re.finditer(pattern, text):
            if kind == "CARD" and not luhn(m.group()):
                continue                  # a long number that is not a card
            spans.append((m.start(), m.end(), kind, rank))
    if detect is not None:                # names, addresses, conditions
        spans += [(a, b, kind, len(PATTERNS))   # below every pattern
                  for a, b, kind, score in detect(text)
                  if score >= min_score]        # low: favour recall
    kept = []
    for span in sorted(spans, key=lambda s: (s[3], s[0])):
        if all(span[1] <= k[0] or span[0] >= k[1] for k in kept):
            kept.append(span)
    return sorted(kept)


def redact(text, detect=None, min_score=0.35):
    out, last, names, counts = [], 0, {}, Counter()
    for start, end, kind, _ in find_spans(text, detect, min_score):
        value = text[start:end]
        if value not in names:
            counts[kind] += 1
            names[value] = f"<{kind}_{counts[kind]}>"
        out += [text[last:start], names[value]]
        last = end
    return "".join(out) + text[last:], dict(counts)


def leak_recall(samples, detect=None, min_score=0.35):
    """samples: [(text, [planted values])] -> share of plants removed."""
    planted = caught = 0
    for text, values in samples:
        clean, _ = redact(text, detect, min_score)
        planted += len(values)
        caught += sum(v not in clean for v in values)
    return caught / planted


def stub_detect(text):
    """Stands in for an entity model run inside your own boundary.

    Returns scored spans the way a real model does: confident on a full
    name, less so on a health mention, and weakly on a product name it
    half-mistakes for a place.
    """
    spans = []
    for kind, pattern, score in (
            ("PERSON", r"\bDana Whitfield\b", 0.97),
            ("HEALTH", r"\b(arthritis|asthma)\b", 0.58),
            ("LOCATION", r"\bCascade\b", 0.21)):
        spans += [(m.start(), m.end(), kind, score)
                  for m in re.finditer(pattern, text)]
    return spans


def gliner_detect(model, labels=("person", "address", "health condition")):
    """Adapter for a zero-shot entity model with a GLiNER-style API.

    `model` is loaded by the caller and runs locally, for example
    `GLiNER.from_pretrained(<a checkpoint you have reviewed>)`. The labels
    are plain language, so adding a type needs no training data.
    """
    kinds = {"person": "PERSON", "address": "ADDRESS",
             "health condition": "HEALTH"}

    def detect(text):
        found = model.predict_entities(text, list(labels), threshold=0.0)
        return [(e["start"], e["end"],
                 kinds.get(e["label"], e["label"].upper()), e["score"])
                for e in found]
    return detect


if __name__ == "__main__":
    ticket = ("Hi, Dana Whitfield here, order NP-482913. The cuff seam on "
              "my Cascade split after two weeks, which matters because of "
              "my arthritis. Card 4539 1488 0343 6467 was charged twice. "
              "Reach me at dana.w@example.com or +1 (206) 555-0142. "
              "Again: dana.w@example.com.")
    clean, counts = redact(ticket, stub_detect)
    print(clean)
    print(counts)
    strict, _ = redact(ticket, stub_detect, min_score=0.6)
    print("at min_score 0.6 the health mention survives:",
          "arthritis" in strict)
    canaries = [
        ("refund to 4539 1488 0343 6467 please", ["4539 1488 0343 6467"]),
        ("mail kit@example.org", ["kit@example.org"]),
        ("my knee replacement makes the hem ride up", ["knee replacement"]),
        ("call 206.555.0199 after 5", ["206.555.0199"]),
    ]
    print(f"canary recall {leak_recall(canaries, stub_detect):.2f}")
