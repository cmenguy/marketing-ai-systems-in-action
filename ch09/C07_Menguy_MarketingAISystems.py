"""Listing 9.7 - Ports the agent's tools call, and adapters that implement them.

The agent's tools never call a vendor SDK directly. They call a port: a small
interface named for the job (audiences, sends, ad campaigns), not for the vendor.
Each vendor gets an adapter that implements the port, and the adapter is the only
code that knows the vendor's API, its field names, and its quirks. Swapping an
email platform or adding a second CDP is a new adapter; the tools, the plan, and
the gates do not change.

Two properties every port carries: an idempotency key on each mutating call, so
a retried request does not act twice, and an explicit undo where the platform
allows one, which rollback reads later. The in-memory adapters below are the
runnable stand-ins the other listings use.
"""
from __future__ import annotations

import itertools
from typing import Protocol


class CDPPort(Protocol):
    def describe(self) -> dict: ...
    def create_audience(self, name, query, idem_key) -> str: ...
    def audience_size(self, audience_id) -> int: ...
    def delete_audience(self, audience_id) -> bool: ...


class ExecutionPort(Protocol):
    def schedule_send(self, audience_id, asset_id, send_at,
                      idem_key) -> str: ...
    def cancel_send(self, send_id) -> bool: ...   # False once sent


class AdsPort(Protocol):
    def create_campaign(self, audience_id, creative_ids, budget_usd,
                        daily_cap_usd, idem_key) -> str: ...  # paused
    def set_status(self, campaign_id, status) -> bool: ...
    def spend_to_date(self, campaign_id) -> float: ...


class _Idempotent:
    """Shared by the stand-in adapters: a repeated key returns the first id."""

    def __init__(self, prefix):
        self._seen, self._ids = {}, itertools.count(1)
        self._prefix = prefix

    def _once(self, key):
        if key not in self._seen:
            self._seen[key] = f"{self._prefix}-{next(self._ids):03d}"
            return self._seen[key], True
        return self._seen[key], False


class InMemoryCDP(_Idempotent):
    def __init__(self, sizes=None):
        super().__init__("aud")
        self.audiences, self._sizes = {}, sizes or {}

    def describe(self):
        return {"vendor": "in-memory", "entities": ["profile"]}

    def create_audience(self, name, query, idem_key):
        aid, new = self._once(idem_key)
        if new:
            self.audiences[aid] = {"name": name, "query": query}
        return aid

    def audience_size(self, audience_id):
        q = self.audiences[audience_id]["query"]
        return self._sizes.get(audience_id, q.get("limit", 0))

    def delete_audience(self, audience_id):
        return self.audiences.pop(audience_id, None) is not None


class InMemoryExecution(_Idempotent):
    def __init__(self):
        super().__init__("send")
        self.sends = {}

    def schedule_send(self, audience_id, asset_id, send_at, idem_key):
        sid, new = self._once(idem_key)
        if new:
            self.sends[sid] = {"audience": audience_id, "asset": asset_id,
                               "send_at": send_at, "state": "scheduled"}
        return sid

    def mark_sent(self, send_id):              # the platform's clock fires
        self.sends[send_id]["state"] = "sent"

    def cancel_send(self, send_id):
        send = self.sends[send_id]
        if send["state"] == "sent":
            return False                       # nothing can unsend it
        send["state"] = "cancelled"
        return True


class InMemoryAds(_Idempotent):
    def __init__(self):
        super().__init__("cmp")
        self.campaigns = {}

    def create_campaign(self, audience_id, creative_ids, budget_usd,
                        daily_cap_usd, idem_key):
        cid, new = self._once(idem_key)
        if new:
            self.campaigns[cid] = {"audience": audience_id,
                                   "creatives": list(creative_ids),
                                   "budget": budget_usd,
                                   "daily_cap": daily_cap_usd,
                                   "status": "paused", "spent": 0.0}
        return cid

    def set_status(self, campaign_id, status):
        self.campaigns[campaign_id]["status"] = status
        return True

    def spend_to_date(self, campaign_id):
        return self.campaigns[campaign_id]["spent"]


class VendorEmailAdapter:
    """Shape of a real adapter: translate the port call into the vendor's
    request and map its response back. Illustrative; `client` is whatever HTTP
    or SDK client the vendor ships, and the endpoint names are placeholders."""

    def __init__(self, client):
        self.client = client

    def schedule_send(self, audience_id, asset_id, send_at, idem_key):
        headers = {"Idempotency-Key": idem_key}
        resp = self.client.post(
            "/campaigns/schedule",
            json={"segment_id": audience_id, "template_id": asset_id,
                  "send_at": send_at},
            headers=headers)
        return resp["schedule_id"]

    def cancel_send(self, send_id):
        resp = self.client.post(f"/campaigns/schedule/{send_id}/cancel")
        return resp.get("cancelled", False)


if __name__ == "__main__":
    cdp, esp, ads = InMemoryCDP(), InMemoryExecution(), InMemoryAds()
    aud = cdp.create_audience("cascade-spring-top10k",
                              {"rank_by": "outerwear_propensity_v3",
                               "limit": 10_000}, idem_key="k1")
    again = cdp.create_audience("cascade-spring-top10k", {}, idem_key="k1")
    print("same key, same audience:", aud == again, aud)
    send = esp.schedule_send(aud, "cascade-email-loyalty", "2026-04-07T10:00",
                             idem_key="k2")
    print("cancel before the send:", esp.cancel_send(send))
    send2 = esp.schedule_send(aud, "cascade-email-lapsed", "2026-04-07T10:00",
                              idem_key="k3")
    esp.mark_sent(send2)
    print("cancel after the send:", esp.cancel_send(send2))
    cmp_id = ads.create_campaign(aud, ["feed-4x5"], 20_000, 364, "k4")
    print("ad campaign created as:", ads.campaigns[cmp_id]["status"])
