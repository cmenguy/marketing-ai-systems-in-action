"""Listing 10.10 - Disclosure as a policy table: which assets carry a
machine-readable mark, which also carry a visible label, in which market.

The inputs are facts the provenance record already holds about an asset. The
rules are data that legal owns, each with an id, the markets it applies in,
a predicate over the asset's facts, and the label text. `disclosure_for`
returns the decision with the rule ids that produced it, and `verify_mark`
runs after every transform, because resizing, re-encoding, and upload
routinely strip embedded metadata.

The rules here are illustrative and are not legal advice.
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class AssetFacts:
    modality: str              # "image" | "video" | "audio" | "text"
    generated: str             # "full" | "partial" | "none"
    realistic_person: bool     # shows a person a viewer would take as real
    depicts_real: bool         # resembles an existing person, place, event


@dataclass(frozen=True)
class Disclosure:
    mark: bool                 # signed manifest plus watermark (media only)
    label: str | None          # visible text on or beside the asset
    rules: tuple


RULES = [    # (rule id, market prefixes, applies to, visible label)
    ("eu-ai-act-art50-4", ("EU",),
     lambda a: a.modality != "text" and a.depicts_real,
     "AI-generated"),
    ("ny-gbl-396-b", ("US-NY",),
     lambda a: a.modality in ("image", "video") and a.realistic_person,
     "This ad includes an AI-generated performer"),
    ("northpeak-policy-7", ("",),            # every market
     lambda a: a.generated == "full" and a.realistic_person,
     "Created with AI"),
]


def disclosure_for(asset, market, rules=RULES):
    if asset.generated == "none":
        return Disclosure(False, None, ())
    hits = [(rule_id, label) for rule_id, markets, applies, label in rules
            if any(market.startswith(m) for m in markets)
            and applies(asset)]
    media = asset.modality != "text"         # a text body has no file to sign
    return Disclosure(media, hits[0][1] if hits else None,
                      tuple(rule_id for rule_id, _ in hits))


def verify_mark(asset_bytes, decision, read_manifest, detect_watermark,
                has_label):
    problems = []
    if decision.mark and read_manifest(asset_bytes) is None:
        problems.append("manifest missing")
    if decision.mark and not detect_watermark(asset_bytes):
        problems.append("watermark not detected")
    if decision.label and not has_label(asset_bytes, decision.label):
        problems.append(f"label missing: {decision.label}")
    return problems


if __name__ == "__main__":
    assembled = AssetFacts("image", "partial", False, False)   # real jacket,
    hiker = AssetFacts("image", "full", True, False)           # generated sky
    landmark = AssetFacts("video", "full", False, True)
    email = AssetFacts("text", "full", False, False)
    photo = AssetFacts("image", "none", True, True)
    for name, a in (("assembled hero", assembled), ("generated hiker", hiker),
                    ("clip at a real summit", landmark),
                    ("email copy", email), ("studio photo", photo)):
        for market in ("EU-DE", "US-NY", "US-CA"):
            d = disclosure_for(a, market)
            print(f"{name:22} {market:6} mark={d.mark!s:5} "
                  f"label={d.label!r} {list(d.rules)}")

    # A resize service re-encoded the file and dropped the manifest.
    resized = {"manifest": None, "watermark": True, "label": "Created with AI"}
    d = disclosure_for(hiker, "US-CA")
    print(verify_mark(resized, d,
                      read_manifest=lambda b: b["manifest"],
                      detect_watermark=lambda b: b["watermark"],
                      has_label=lambda b, text: b["label"] == text))
