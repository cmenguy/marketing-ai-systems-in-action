"""Listing 9.11 - Rollback: compensate the completed steps in reverse order.

Nothing the agent did to an external system can be deleted from history, so
rollback is compensation: for each completed step, newest first, run the action
that undoes its effect where the platform allows one, and report honestly where
it does not. A scheduled email can be cancelled until it sends and not after.
An ad campaign can be paused, which stops future spend and leaves the money
already spent spent. An audience can be deleted. The report is what the incident
channel reads: what was undone, and what now needs a person.
"""
from __future__ import annotations

from types import SimpleNamespace

from C04_Menguy_MarketingAISystems import RunLog, StepRecord
from C07_Menguy_MarketingAISystems import (InMemoryAds, InMemoryCDP,
                                           InMemoryExecution)

COMPENSATE = {
    "build_audience":
        lambda r, p: p.cdp.delete_audience(r["audience_id"]),
    "schedule_email":
        lambda r, p: p.esp.cancel_send(r["send_id"]),
    "create_ad_campaign":
        lambda r, p: p.ads.set_status(r["campaign_id"], "paused"),
    "activate_ad_campaign":
        lambda r, p: p.ads.set_status(r["campaign_id"], "paused"),
}


def rollback(log, ports):
    report = []
    for rec in reversed(log.done_steps()):
        undo = COMPENSATE.get(rec.tool)
        if undo is None:
            report.append((rec.task_id, rec.tool, "nothing to undo"))
        elif undo(rec.result, ports):
            report.append((rec.task_id, rec.tool, "undone"))
        else:
            report.append((rec.task_id, rec.tool, "too late: needs a person"))
    if any(r[1] in ("create_ad_campaign", "activate_ad_campaign")
           for r in report):
        spent = sum(ports.ads.spend_to_date(c) for c in ports.ads.campaigns)
        report.append(("-", "ads", f"${spent:,.2f} already spent stays spent"))
    return report


def done(tool, task_id, result):
    return StepRecord(run_id="run-42", task_id=task_id, tool=tool,
                      idem_key=task_id, status="done", args={}, why="",
                      result=result)


if __name__ == "__main__":
    ports = SimpleNamespace(cdp=InMemoryCDP(), esp=InMemoryExecution(),
                            ads=InMemoryAds())
    aud = ports.cdp.create_audience("cascade-top10k", {"limit": 10_000}, "a")
    loyal = ports.esp.schedule_send(aud, "email-loyalty", "04-07T10", "b")
    lapsed = ports.esp.schedule_send(aud, "email-lapsed", "04-07T10", "c")
    cmp_id = ports.ads.create_campaign(aud, ["feed"], 20_000, 364, "d")
    ports.ads.set_status(cmp_id, "live")
    ports.ads.campaigns[cmp_id]["spent"] = 412.50
    ports.esp.mark_sent(loyal)                 # this one already went out

    log = RunLog()
    for rec in (done("discover_data", "t1", {}),
                done("build_audience", "t2", {"audience_id": aud}),
                done("schedule_email", "t6a", {"send_id": loyal}),
                done("schedule_email", "t6b", {"send_id": lapsed}),
                done("create_ad_campaign", "t7", {"campaign_id": cmp_id}),
                done("activate_ad_campaign", "t8", {"campaign_id": cmp_id})):
        log.append(rec)

    for row in rollback(log, ports):
        print(" | ".join(row))
