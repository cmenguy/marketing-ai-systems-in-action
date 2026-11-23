---
name: audience-build
description: How to turn a vague audience ask ("the customers most likely
  to buy X") into a validated CDP audience. Use when a brief names a target
  group by likelihood, value, or behavior instead of by a saved segment.
metadata:
  owner: data-science
  version: "2026.1"
  requires-tools: discover_data build_audience
---

# Audience build

1. Call discover_data with the product and its category. Use only the
   scores it returns, freshest exact match first, then category proxies.
2. Write an AudiencePlan: score, top_k, purpose, exclude_skus, and
   proxy_for whenever the score is not a direct measure of the ask.
3. Exclude customers who already bought the product.
4. One plan per purpose. Consent is a filter, never a judgment call.
5. After build_audience, compare the size to the ask. A gap over 10%
   is reported with its cause before anything is activated.
6. Never sample a population to make a slow job finish. Ask instead.
