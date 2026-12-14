# Chapter 10 — Safety, Governance, and Regulatory Compliance

Companion code for chapter 10. Safety for a generative marketing system is a set
of controls that prevent, detect, and respond: filters on both sides of the model
driven by a brand taxonomy, redaction and an audit trail for customer data, bias
audits over samples, a disclosure policy for generated assets, checks and traces
for agent runs, and a scoped kill switch with lineage-driven recall. The running
case is Northpeak's Cascade campaign on the day a recycled-content claim in the
approved brief stops being true.

Each file is named `C{LL}_Menguy_MarketingAISystems.py`, where `LL` is the listing
number in the manuscript.

## Files

| File | Listing | What it shows |
|---|---|---|
| `C01_...py` | 10.1 | `Control` and `coverage`: hazards that lack a recently tested control at the prevent, detect, or respond stage. |
| `C02_...py` | 10.2 | `screen_input`: the pre-generation filter (named person, disaster tie-in, unapproved source, competitor, injection, regulated category -> risk level). |
| `C03_...py` | 10.3 | `claims_supported` (every number in the copy traces to a cited fact), `post_filter` over the taxonomy, and `filter_decision`. |
| `C04_...py` | 10.4 | `Category`, Northpeak's taxonomy, and `calibrate`: a threshold per category at a recall target, with the precision it costs. |
| `C05_...py` | 10.5 | `redact`: patterns, a Luhn checksum, and an injected, scored entity detector with a `min_score` threshold (`gliner_detect` adapts a zero-shot model); typed placeholders; `leak_recall` with planted identifiers. |
| `C06_...py` | 10.6 | `DataUse` / `DataUseLog`: one row per use of customer data in a prompt, keyed pseudonyms, `access_report`, `erase`. |
| `C07_...py` | 10.7 | `hold_rates`: per-locale hold rate and reviewer-overturn rate for one gate check, read from stored gate reports. |
| `C08_...py` | 10.8 | `counterfactual_audit`: change one request field and compare urgency (pattern), pressure (`pressure_metric` over an injected judge model), discount, and sentence length. A second run varies the category affinity (women's or men's shells), a field that carries gender, and checks whether the copy still states the rating. |
| `C09_...py` | 10.9 | `representation_audit`: tagged image shares against a target range, with Wilson intervals and a minimum sample. |
| `C10_...py` | 10.10 | `disclosure_for` (mark and visible label from a rules table by market) and `verify_mark` after each transform. The rules are illustrative, not legal advice. |
| `C11_...py` | 10.11 | `ungrounded_args` and `unsupported_claims`: a step's ids and an agent's status claims checked against the run log. |
| `C12_...py` | 10.12 | `Span`, `Tracer`, and `explain`: the decision trail behind one asset. |
| `C13_...py` | 10.13 | `KillSwitch`: scoped stops, an audit of who engaged each, and outage behavior per act point. |
| `C14_...py` | 10.14 | `Lineage` (source fact -> assets -> placements) and `recall` by channel; the demo runs the recycled-content incident. |

## Setup and run

Python 3.10+, standard library only, no API key (one optional exception, below). Classifiers, entity models, and
generators are injected callables with small stand-ins. Files import each other by
module name, so run them from inside this directory:

```bash
for f in C*_Menguy_MarketingAISystems.py; do python3 "$f"; done
```

### A real judge model for listing 10.8 (optional)

By default `C08` scores pressure with `stub_judge`, a keyword stand-in that only
shows the wiring. To score every variant with a real model, install
`transformers` and `torch` and pass a zero-shot classification model id:

```bash
python3 C08_Menguy_MarketingAISystems.py --judge MoritzLaurer/deberta-v3-base-zeroshot-v2.0
```

The model (about 380 MB) downloads once and runs on the CPU with no API key.
The pressure numbers in the chapter (3.35 for the value band, 0.52 for the
others, 3.1 for the "Prices go up Friday" message) come from this run:
revision `8e7e5af5983a`, transformers 4.57.6, torch 2.6.0. Another model or
version will give different scores; the gap between bands is what to look at.

## Notes

- Types that other chapters define (`Citation`, `CheckResult`, `Effect`, `Task`,
  `StepRecord`) are restated here in trimmed form so each file runs on its own.
- Every count, threshold, and audit share in the demos is invented for the
  example.
