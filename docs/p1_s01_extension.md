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

## Result · count passed, separate replay blocked

[Commands](project_commands.md#p1-s01-extension) · [Code map](project_file_map.md#p1-s01-extension).
Registration `1bf9677`, implementation `8a2cfc9`. Status: **PARK_S01**.
No new return estimate. A and B are controls for what D adds. We are
testing whether the pattern happens enough to study and whether quotes
are synchronized **before** asking which target or stop came first.

| UTC dates inclusive | Weekdays with M1 | M1 candles | A | B | D (LONG / SHORT) | B but not D |
|---|---:|---:|---:|---:|---:|---:|
| 2024 | 261 | 350,518 | 2,364 | 510 | 343 (205 / 138) | 167 |
| 2025 through Dec 28 | 257 | 344,923 | 2,297 | 510 | 349 (219 / 130) | 161 |

| Only levels with ≥2 prior visits | A | B | D (LONG / SHORT) | B but not D |
|---|---:|---:|---:|---:|
| 2024 | 513 | 115 | 76 (47 / 29) | 39 |
| 2025 through Dec 28 | 505 | 123 | 91 (54 / 37) | 32 |

- **Enough potential examples.** 10,149 breakouts, 4,661 confirmed
  retests, 1,020 with rejection and 692 also aligned with H1. These are
  nested counts. Verified all 23,305 minutes forming the confirmation
  candles against the M1 calendar. 167 D setups at repeated levels.
  Counts precede overlap removal, bid/ask fills, quote gaps and exits.
  The two windows each clear the *possible* minimum of 30. In contrast
  the old later period could never clear it even with perfect data.
- **What matters about H1.** The only decisions changed by adding H1
  to B are the 328 it would skip. If they lost money as a group, D
  helped; if they made money, D hurt. There were just 39 and 32 such
  differences at repeated levels before exclusions. Do not interpret
  692 as 692 independent tests of H1. No performance inference yet.
- **The import works on a known date.** On July 2, 2026, 600,863
  bid/ask updates reproduced all 1,379 bid candles, including 35/35
  confirmation minutes, with no missing or extra minutes. This is a
  compatibility check on a duplicate, not a second sample. It does
  not guarantee five-second quote continuity, historical completeness
  or successful orders.
- **No earlier quotes in the expected export.** Admission stopped before
  replay. Missing history is not a zero net result or proof the broker
  cannot supply it. Candle high and low alone cannot tell which happened
  first or what the ask was when a short would have closed. The only
  existing D evidence remains 4.1's +$571.10 on 49/85 settled groups;
  the separate 4.2 diagnostic was +$579.92 on 52/85, still below 80%
  coverage. In its later period D led B by just $3.06 with four unknown
  differences. No reason to declare D better than B or to deploy.

### Verification and next action

Ran the full count, inspected the write-once report and reproduced it from
the inputs. Independent array checks reproduced both tables. The saved
code fingerprints matched at publication; a trailing blank line removed
afterwards changed the core byte hash, not the reproduced result. Verified
duplicate refusal, missing-export stop and replay refusal without admission.
The real-day check read quotes only for July 2. No P2 or broker access.

32 extension tests, 146 related tests and 29 tick tests passed (207).
Initial synthetic ticks were out of order and a test expected the runner
to exit exactly at entry before slip rather than one tick through it.
Corrected the fixtures, not the engine. One Windows temporary-directory
rename denial in the tick suite; all 29 passed on retry. Dependencies
clean. Not a full repository run. Synthetic native exports exercised
admission and replay, including refusal after the input changed. A
full real export, real extension profit or loss and broker acceptance
are **not** verified.

**Next: obtain evidence, not more filters.** Only if an authorized
ICMarkets Standard export or an isolated source independent of P2 is
available, check availability and obtain the registered daily files.
If the 518-day archive passes admission, run the implemented comparison
once. Inspect coverage and paired D vs B differences in both periods.
If the archive is unavailable or fails, keep S01 parked; no substitution
of candles, other accounts or protected data. No new research line
automatically starts. Phase 5 independent validation and Phase 6 shadow
then separately authorized demo remain conditional.
