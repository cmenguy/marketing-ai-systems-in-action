"""Listing 10.6 - A record of every use of customer data in a prompt, built
for access requests and erasure.

Each generation that used customer attributes writes one row: a keyed
pseudonym for the customer, the purpose and basis the consent assembler
returned, the names of the fields sent (never their values), the region the
call ran in, and the model endpoint. The pseudonym is an HMAC under a
per-customer key, so an access request is a lookup and erasure is deleting
the key, after which no one can link the rows to a person.
"""
from __future__ import annotations

import hashlib
import hmac
import secrets
from dataclasses import dataclass


@dataclass(frozen=True)
class DataUse:
    subject: str               # keyed pseudonym, never the user id
    purpose: str
    basis: str
    fields: tuple              # names only: ("segment", "price_band")
    region: str
    endpoint: str
    asset_id: str
    at: str


class DataUseLog:
    def __init__(self):
        self.keys, self.rows = {}, []

    def _subject(self, user_id):
        key = self.keys.setdefault(user_id, secrets.token_bytes(32))
        return hmac.new(key, user_id.encode(),
                        hashlib.sha256).hexdigest()[:16]

    def record(self, user_id, purpose, basis, fields, region,
               endpoint, asset_id, at):
        self.rows.append(DataUse(self._subject(user_id), purpose, basis,
                                 tuple(sorted(fields)), region, endpoint,
                                 asset_id, at))

    def access_report(self, user_id):
        if user_id not in self.keys:
            return []                     # erased, or never processed
        subject = self._subject(user_id)
        return [r for r in self.rows if r.subject == subject]

    def erase(self, user_id):
        return self.keys.pop(user_id, None) is not None


if __name__ == "__main__":
    log = DataUseLog()
    log.record("u-1042", "personalization", "personalization:permitted",
               {"segment", "top_categories", "price_band"}, "eu",
               "final-tier@eu-west", "hero-cascade-0412", "2026-04-12T09:14Z")
    log.record("u-1042", "advertising", "advertising:withheld", (), "eu",
               "none", "display-cascade-0413", "2026-04-13T16:02Z")
    log.record("u-2077", "personalization", "personalization:permitted",
               {"segment"}, "us", "draft-tier@us-east", "hero-cascade-0412",
               "2026-04-12T09:15Z")
    for row in log.access_report("u-1042"):
        print(row.at, row.purpose, row.basis, row.fields, row.endpoint)
    print("erased:", log.erase("u-1042"))
    print("after erasure:", log.access_report("u-1042"))
    print("rows kept for aggregate audit:", len(log.rows))
