# Owner-requested equity sizing schedule

## Stop-cap implementation update — 24 September 2026

CAP_BELOW_500_V1 is now implemented and saved separately; see p2_vip_stop_overlap.md.
This changes eligible new-pair SLs below $500 equity, not lot sizes. The lot schedule
below remains planned and inactive. Normal execution remains 0.01 + 0.01. Owner must
restart the stopped controller to load the cap; normal run command is sufficient.

Recorded 24 September 2026. This is the owner's requested future policy, not
implemented sizing or a claim that equity will grow. Current execution remains
two allocations of 0.01 lot each. No risk settings, signed approval or loss anchor
were changed when recording this schedule.

## Requested schedule

Amounts below are USD account equity; lot values are PER allocation (TP1 and TP2).
Boundary interpretation for implementation: lower bound inclusive.

| Equity at a new signal | Normal lots per allocation | Double-note lots per allocation | Total normal / double lots |
|---|---:|---:|---:|
| Below $300 | 0.01 | 0.01 (doubling disabled) | 0.02 / 0.02 |
| $300 to below $500 | 0.01 | 0.02 | 0.02 / 0.04 |
| $500 to below $1,000 | 0.02 | 0.04 | 0.04 / 0.08 |
| $1,000 to below $2,000 | 0.05 | 0.10 | 0.10 / 0.20 |
| $2,000 to below $3,000 | 0.08 | 0.16 | 0.16 / 0.32 |
| $3,000 or more | 0.10 | 0.20 | 0.20 / 0.40 |

Implementation interpretation: use current verified equity before a new pair,
including downward tier changes if equity falls. Freeze that decision for BOTH
allocations so a price change between the two sends cannot select different tiers.
Existing open positions are not resized. These implementation details are recorded
assumptions to make the requested schedule precise; no dynamic sizing is active.

DOUBLE LOT, DOUBLE LOTSIZE and USE DOUBLE LOTSIZE are recognized VIP suffixes.
Parser 1.4.1 accepts the third phrase reported by the owner; all three currently
produce metadata only. The existing fixed lot size remains authoritative.

## Bounded implementation within the existing roadmap

This is a deterministic Phase 2 execution-policy change, not an ML phase or a new
unnamed research package. Implement tier selection, frozen pair-volume persistence,
restart/account binding, native volume steps, combined risk/margin checks and
clear report explanations. Boundary/decrease/duplicate/partial-fill/restart tests
must pass before activating the requested schedule. Preserve account history and
loss budget; update the signed policy version coherently rather than editing its
current approved fixed-lot field by hand.

Existing dollar risk/margin/loss caps still apply. Higher requested volume can be
rejected by those caps. The owner has requested the tier schedule; no extra approval
of those same tier values should be demanded later. No higher risk cap, loss-budget
reset, real-money deployment or arbitrary account change is implied.

The nine-phase roadmap and named subphases remain in p2_delivery_roadmap.md.
Actual demo observation/acceptance proceeds separately from conditional ML work.
More VIP history can support deterministic comparisons; it does not automatically
make the earlier independent broker-only ML dataset ready. Any reopened ML attempt
needs an eligible dataset and explicit bounded protocol revision, retaining the
two-family/12-fit limit and no automatic P1 training-data join.

## Work completed when this plan was recorded

Parser-only patch for USE DOUBLE LOTSIZE; no tier executor/configuration change.
59 focused tests passed: 9 VIP, 29 parser, 21 controller. The fake controller still sends
0.01+0.01 for that phrase. No broker call, source download, real order or controller
start/stop. Saved status showed STOPPED with the existing $79.53 balance; this is
last saved evidence, not a fresh broker balance inquiry.

Owner starts VIP with the existing command; no repeat approval/resume is needed
unless a separate fault requires recovery:

```powershell
python -m trading_app.services.p2_demo_run run --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"
```

Read status in another terminal with `python -m trading_app.services.p2_demo_run status`.
Only one controller; no .env changes are needed for the parser patch or this plan.
