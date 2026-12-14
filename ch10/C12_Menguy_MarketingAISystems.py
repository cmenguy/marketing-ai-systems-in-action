"""Listing 10.12 - Tracing an agent run as spans, and answering "why did this
asset ship" from the trace.

A span is one unit of work: the run, the plan, a step, a model call, a tool
call. Spans link to their parent, carry the identifiers an investigation
joins on (tenant, run, agent, prompt fingerprint, model version, approval),
and store digests of payloads in place of the payloads, so the trace can be
kept for years without becoming a second copy of customer data. `explain`
walks up from the span that produced an asset and collects the decision
trail.
"""
from __future__ import annotations

import hashlib
import itertools
import json
from dataclasses import dataclass, field


def digest(payload):
    body = json.dumps(payload, sort_keys=True, default=str)
    return hashlib.sha256(body.encode()).hexdigest()[:12]


@dataclass
class Span:
    trace_id: str
    span_id: str
    parent_id: str | None
    kind: str                  # "run" | "plan" | "step" | "model" | "tool"
    name: str
    attrs: dict = field(default_factory=dict)
    status: str = "ok"         # "ok" | "error" | "retried" | "waiting"


class Tracer:
    def __init__(self, trace_id, base):
        self.trace_id, self.base = trace_id, base
        self.spans, self._ids = [], itertools.count(1)

    def span(self, kind, name, parent=None, status="ok", **attrs):
        s = Span(self.trace_id, f"s{next(self._ids):02d}",
                 parent.span_id if parent else None, kind, name,
                 {**self.base, **attrs}, status)
        self.spans.append(s)
        return s


def explain(spans, asset_id):
    by_id = {s.span_id: s for s in spans}
    here = next((s for s in reversed(spans)       # the deepest producer
                 if asset_id in s.attrs.get("produced", ())), None)
    trail = []
    while here is not None:
        keep = {k: v for k, v in here.attrs.items()
                if k in ("why", "approval", "model_version",
                         "prompt_fingerprint", "sources", "agent")}
        trail.append((here.kind, here.name, here.status, keep))
        here = by_id.get(here.parent_id)
    return trail


def cascade_trace():
    t = Tracer("run-cascade-0401",
               {"tenant_id": "northpeak", "agent": "campaign-agent"})
    run = t.span("run", "cascade-spring-2026",
                 brief=digest("Push the Cascade this spring ..."))
    plan = t.span("plan", "plan v2", run, model_version="strong-2026-03",
                  prompt_fingerprint="planner@7c1e", rejected_first=1)
    copy = t.span("step", "t3 generate_copy", plan,
                  why="Copy for each segment present in the audience.",
                  approval="legal#41aa, brand#77d0, creative#0c3e",
                  produced=("em-loyalty-07", "em-lapsed-07"))
    t.span("model", "final tier", copy, model_version="final-2026-02",
           prompt_fingerprint="email@a41f",
           sources=("cascade-spring-2026:brief#2",
                    "cascade-spring-2026:brief#3",
                    "cascade-spring-2026:brief#4"),
           produced=("em-loyalty-07",), tokens_in=1840, tokens_out=212)
    send = t.span("step", "t6 schedule_email", plan,
                  why="Launch day, mid-morning local time.",
                  approval="crm-lead#9f2c", effect="PUBLISH")
    t.span("tool", "esp.schedule_send", send, status="retried",
           error="timeout after send", idem_key="5b1d0c7e9a34f210")
    t.span("tool", "esp.schedule_send", send, idem_key="5b1d0c7e9a34f210",
           result=digest({"send_id": "send-001"}))
    return t.spans


if __name__ == "__main__":
    spans = cascade_trace()
    depth = {None: -1}
    for s in spans:
        depth[s.span_id] = depth[s.parent_id] + 1
        print("  " * depth[s.span_id] + f"{s.kind:5} {s.name:22} {s.status}")
    print()
    for kind, name, status, keep in explain(spans, "em-loyalty-07"):
        print(f"{kind:5} {name:22} {keep}")
