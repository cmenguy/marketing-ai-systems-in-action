"""Companion helper (not a book listing) - Asset generation as a tool: the agent orders assets, never writes them.

The campaign agent does not write copy or draw a hero. It calls the copy and
visual pipelines as tools, and those pipelines run the same spec, batch, gate,
and approval routing they run for a human-launched campaign. What comes back to
the agent is a summary: which assets cleared the gate and now wait on approval,
which were held, which failed. The copy itself goes to the reviewers, not into
the agent's context, so nothing the agent writes can reach a customer without
passing the gate.

The pipeline pieces (`expand`, `run_batch`, `gate`, `required_flows`) are
injected; small stand-ins below keep the file runnable on its own.
"""
from __future__ import annotations

from dataclasses import dataclass


def make_generate_copy(expand, run_batch, generate_one, gate,
                       required_flows, facts_for, fingerprint):
    def generate_copy(idem_key, campaign_code, brief, segments, channels):
        specs = expand(brief, campaign_code, segments, channels,
                       facts_for(campaign_code), fingerprint)
        manifest, failures = run_batch(specs, generate_one,
                                       done_codes=set())
        cleared, held = [], []
        for asset in manifest:
            report = gate(asset["copy"], asset["spec"])
            if report["decision"] == "ship":
                flows = sorted(required_flows(report, asset["spec"]))
                cleared.append({"asset_id": asset["asset_id"],
                                "flows": flows})
            else:
                held.append({"asset_id": asset["asset_id"],
                             "reason": report["reason"]})
        failed = [s.channel for s, _ in failures]
        return {"cleared": cleared, "held": held, "failed": failed,
                "batch_key": idem_key}
    return generate_copy


# --- stand-ins for the copy pipeline, so the file runs on its own ---------

@dataclass(frozen=True)
class Spec:
    brief: str
    campaign_code: str
    segment: str
    channel: str


def stub_expand(brief, campaign_code, segments, channels, facts, fp):
    return [Spec(brief, campaign_code, s, c)
            for s in segments for c in channels]


def stub_run_batch(specs, generate_one, done_codes):
    manifest, failures = [], []
    for s in specs:
        try:
            manifest.append(generate_one(s))
        except Exception as err:
            failures.append((s, str(err)))
    return manifest, failures


def stub_generate_one(spec):
    copy = {"loyalty": "The shell is here. 10K/10K, 63% recycled.",
            "lapsed_12mo": "Don't miss the season's best shell.",
            "prospect": "Meet the Cascade. 10K/10K waterproof."}[spec.segment]
    return {"asset_id": f"{spec.campaign_code}:{spec.segment}:{spec.channel}",
            "spec": spec, "copy": copy}


def stub_gate(copy, spec):
    if "best" in copy:
        return {"decision": "regenerate", "reason": "unsubstantiated: best"}
    return {"decision": "ship", "reason": ""}


def stub_required_flows(report, spec):
    flows = {"creative"}
    if spec.segment != "prospect":
        flows.add("legal")
    return flows


if __name__ == "__main__":
    generate_copy = make_generate_copy(
        stub_expand, stub_run_batch, stub_generate_one, stub_gate,
        stub_required_flows, facts_for=lambda code: [], fingerprint="v3")
    out = generate_copy("k-copy", "cascade-spring-2026", "Cascade spring push",
                        ["loyalty", "lapsed_12mo", "prospect"],
                        ["email", "instagram"])
    print("cleared:", [a["asset_id"].split(":", 1)[1] for a in out["cleared"]])
    print("held:", [(a["asset_id"].split(":", 1)[1], a["reason"])
                    for a in out["held"]])
    print("the agent sees ids and reasons only; no copy in", sorted(out))
