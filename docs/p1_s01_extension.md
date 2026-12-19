# P1 · Phase 4.3 · S01 separate history check

## Local PC · registered before counting · 19 December 2026

This is the [strategy-first plan](xauusd_research_plan.md), following
[the evidence audit](p1_s01_evidence.md), not the September roadmap's
management comparison. Question: can the earlier, **already inspected
development** chart archive support a separate A/B/D comparison? It
is not an untouched test. A count alone is never a profit result.

- Fix UTC periods [2024-01-01, 2025-01-01) and [2025-01-01, 2025-12-29).
  Use the two preceding calendar years, ending **before** the late
  December 2025 split in older lifecycle research. No extension into
  2026 or cherry-picked sessions. Neither interval shares a date with
  the April–July 2026 study. No TEST, holdout, prospective outcomes,
  other broker or P2. Use only protocol-bound ICMarkets Standard XAUUSD
  M1 and shapes-02 for the count. Earlier history can supply past context.
- Use [the exact 4.1 clock](p1_s01.md): A breakout and confirmed retest,
  B also M5 rejection, D also aligned closed H1. Both directions. Count
  weekday UTC decisions as in the native daily tick collector. Require
  the breakout and confirmation in the same period. No later choice of
  side, subset, delay or rule. Count breakouts and each arm separately,
  including repeated levels (at least two prior visits), unique dates,
  and decisions deliberately skipped. Do not sum nested arms.
- **Stop before opening any new quotes** if either period lacks 30
  breakouts or either direction, or either the broad or repeated sample
  cannot possibly reach 30 settled groups per arm with both sides and
  30 skips vs A for B and D. Counts are upper bounds before fills,
  unknowns and overlap removal. Report B-only differences vs D; they
  determine what adding the hour filter can change.
- An eligible import must be a separately authorized, read-only native
  ICMarkets-Demo Standard XAUUSD export for exactly those dates, named
  `icmarkets-xauusd-standard-s01-20240101-20251228-01`. Require the
  pinned seasonal clock audit, complete UTC day chunks for **all**
  weekdays with bound M1 bars (not just days with setups), verified
  identity, hashes, chronology and valid two-sided prices. Reconstruct
  bid OHLC from ticks. Per day require ≥99% exact agreement across
  the union of minute keys and exact agreement for the five minutes
  forming each confirmation. Reject missing or mismatched coverage,
  never substitute candle paths. An existing July 2, 2026 duplicate is
  for a separate import integration check only, never new evidence.
- Only after admission: reuse the 4.1 two-target group simulator with
  the original costs, gap, latency, tie and protection rules. Keep the
  earliest global representative per transitive overlap group before
  filtering. Purge split-crossing groups. Require per period, broad and
  repeated: ≥30 settled per arm, ≥80% settlement among fills, both
  sides and both first events, ≥30 known skips vs A for each filter.
  Positive net and positive improvement over A for filters in each
  period; report D vs B too. No tuning. Failure of support or missing
  data parks S01. Even a pass warrants independent replication only.
  No ML, no automatic acquisition and no trading.

**Live server** · No connection, deployment, terminal or P2 change.
**Payment + email** · No change.
