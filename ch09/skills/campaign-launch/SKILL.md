---
name: campaign-launch
description: Northpeak's procedure for launching a product across email
  and paid social from an approved brief. Use when a brief asks to
  launch, push, or promote a product on more than one channel.
metadata:
  owner: marketing-ops
  version: "2026.2"
  requires-tools: discover_data build_audience generate_copy
    generate_visuals request_approvals schedule_email
    create_ad_campaign activate_ad_campaign
---

# Campaign launch

## Order of work
1. Run discover_data first. Rank customers only by a score it returns.
   If the best score is a category proxy, set proxy_for in the plan.
2. Build one audience per purpose (email, advertising). Never sample.
3. Order copy for the segments present in the audience and visuals
   per placement. Never write copy or headlines yourself.
4. Request approvals for every asset before any send or spend step.
5. Schedule email at least 24 hours ahead, 08:00 to 20:00 local time.
6. Create ad campaigns paused. Activation is always its own step.

## Budget
- Daily cap = budget / days in flight, to the nearest dollar.
- Never plan a daily cap above $500 or add budget mid-flight.
  Propose the change to the media lead instead.

## Before returning the plan
Run `scripts/preflight.py <plan.json>` and fix every problem it lists.
Market-specific send windows and holidays: `reference/send-windows.md`.
