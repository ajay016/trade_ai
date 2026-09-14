# P2 bounded market-entry comparison — 15 September 2026

## Actual result and conclusion

Reused the five September 9 signals in run 20260913T150809Z-2ce3bb73; no data
download or native MT5 connection was needed. Four scenarios persisted and
independently recomputed successfully. Original-policy counts match the September
13 benchmark. These are the SAME signals, not additional independent examples.

| Policy | Entries | Both targets | TP1 then SL | Still open at 115 min | No entry/rejected |
| --- | ---: | ---: | ---: | ---: | ---: |
| Strict-zone | 0 | 0 | 0 | 0 | 5 |
| Touch-market benchmark | 4 | 2 | 0 | 2 | 1 |
| Market now, cap 1.00 | 2 | 1 | 0 | 1 | 3 |
| Market now, cap 2.00 | 5 | 2 | 1 | 2 | 0 |

No scenario here has an SL exit BEFORE TP1. Cap 2 introduces the first observed
historical simulated STOP exit in these comparisons, AFTER TP1 on the final BUY.
The prior statement that no tested path stopped was correct for the earlier
policies; it must now be qualified by this new result. Existing synthetic tests
already include losing trades and are not historical market findings.

The 17:00:58 BUY had no exact 4409 ask touch under the old rule. With cap 2:

| Event | UTC, September 9 | Seconds after publication | Simulated price |
| --- | --- | ---: | ---: |
| Entry | 17:01:00.014 | 2.014 | 4410.65 |
| TP1 exit | 17:02:15.913 | 77.913 | 4412.90 |
| Survivor SL to entry | 17:02:16.951 | 78.951 | 4410.65 |
| Survivor STOP exit | 17:02:43.563 | 105.563 | 4410.55 |
| Later archive TP2 touch | 17:05:42.569 | 284.569 | Not an exit |

The .10 loss in price units on the remaining allocation is the declared adverse
stop slippage. TP1 gains 2.25 price units; the two equal allocations' gross score
is +1.075 price units. That is positive before unknown fees, but not two completed
targets or account dollars. It illustrates why moving SL to entry is not guaranteed
breakeven after costs. TP2 later appearing cannot reopen the stopped allocation.

All first-attempt fill deviations, in chronological publication order:
07:48:09 -> 1.95; 08:55:18 -> .78; 12:38:36 -> .61; 14:36:57 -> 1.21;
17:00:58 -> 1.65. Cap 1 rejects three and never retries; cap 2 accepts all five.
For cap 2 the two both-target paths finish at 408.643s and 1436.544s after
publication. Two morning paths stay open; do not infer their eventual outcome
from an older experiment with different entry fills.

Conclusion: bounded market entry can act on a signal the exact-touch policy
misses, and changes trade outcomes. This small, previously examined sample does
not select an optimal cap, prove profitability, or approve deployment/trading.
No new dollar calculation was run; current charts intentionally contain no money
section. All full-sample net/account results remain unknown. Earlier dollar
illustrations must not be attached to these changed entry prices.

Agent ran offline comparison, cap-2 chart build and offline check. Reopened actual
JSON and HTML, verified all five PNGs, and visually inspected the new TP1-then-SL
case. Report check returned P2_SIGNAL_REPORT_VALID / saved_report_verified=true.

## What was implemented

Historical replay now supports `market-on-availability`: attempt a simulated
entry at the first actionable recorded quote after retained edit/publication plus
declared delay. BUY uses ask, SELL uses bid; scenario widening and adverse slippage
apply. The actual simulated fill must be within an explicitly supplied absolute
distance of the provider entry zone. Both favorable and unfavorable deviations
are bounded. For a single entry 4409, a 2.00 cap allows fills from 4407 to 4411;
this is a gold price difference per ounce, not a $2 account risk budget.

An excessive deviation rejects that signal's entry attempt permanently. It does
not wait for a favorable future quote. Existing cancellation, provider expiry,
protection geometry, stop-before-amendment processing and TP1/TP2 allocation rules
remain. Same-timestamp alternatives are preserved rather than selecting a winning
ordering. This is a source-time historical experiment, not a live receipt policy.
There is no quote-age guarantee, actual broker acceptance or account-risk approval.

`compare-market` retains strict-zone, touch-market and each requested market cap
in the same saved comparison. The existing `both` option still means the original
two policies. Limits must be finite/nonnegative and explicitly supplied; supplying
one to an old policy is rejected. Repeated equivalent limits are deduplicated;
the existing 24-scenario bound remains. No .env/default live setting was added.

Changed files/functions:

- `p2/shadow/historical_replay.py`: Scenario validates the optional
  max_entry_deviation_price_units field. reconstruct bounds the slipped fill,
  records MARKET_ENTRY_ATTEMPT diagnostics and terminal ENTRY_DEVIATION_LIMIT
  rejection. Version 1.2.0. Old policy execution semantics are unchanged.
- `services/p2_historical_replay.py`: entry_variants builds the bounded comparison;
  run persists all policies and independently recomputes saved outcomes. CLI adds
  market-on-availability/compare-market and repeatable deviation arguments.
- `p2/shadow/path_report.py`: classify identifies deviation rejection as
  ENTRY_REJECTED_BY_POLICY, not a losing trade or a missing quote.
- `tests/test_p2_market_entry.py`: ten tests cover both sides, slipped-fill bounds,
  no retry, favorable deviations, edit/latency/expiry, invalid protection, stop
  losses, uncertain first-quote order, argument validation and saved report checks.

Ten targeted tests passed in 0.478s; the full **369 P2 tests passed in 18.232s**.
Software correctness is distinct from the historical results. No new price or
Telegram downloads, ML, orders or P1 runs. Existing dirty/untracked work preserved.
No .env, .env.example or dependencies changed; both broker example blocks remain.

## Experiment and commands

Use saved September 9 five-signal run **20260913T150809Z-2ce3bb73**. Keep the
same 5-minute pre/115-minute post windows, archive bid/ask, 1s delay and .10
slippage. The owner delegated the experimental cap choice: compare 1.00 and 2.00.
These are exploratory values, not measured execution limits or optimized/live
defaults. The known missed-entry example informed this investigation; this is not
an untouched validation sample. The separate sixth signal was not rerun this turn.

Open the existing repository in VS Code, select venv\Scripts\python.exe and activate
as below. The agent uses that same executable without activation/PYTHONPATH.

```powershell
.\venv\Scripts\Activate.ps1
# Offline comparison: no MT5 needed, no downloads. Already run by the agent.
python -m trading_app.services.p2_historical_replay --provider fxtradingvision --run-id 20260913T150809Z-2ce3bb73 --spread-scenario archive --latency-seconds 1 --slippage-price-units 0.1 --entry-policy compare-market --max-entry-deviation-price-units 1 --max-entry-deviation-price-units 2
# Scenario order: 1 strict-zone, 2 touch-market, 3 market cap 1, 4 market cap 2.
# Offline charts for cap 2, without another native broker money calculation:
python -m trading_app.services.p2_signal_report build --provider fxtradingvision --run-id 20260913T150809Z-2ce3bb73 --scenario-index 4
python -m trading_app.services.p2_signal_report check --provider fxtradingvision --run-id 20260913T150809Z-2ce3bb73
# Targeted tests and then full suite were run:
python -m unittest discover -s tests -p "test_p2_market_entry.py" -q
python -m unittest discover -s tests -p "test_p2*.py" -q
```

## Viewing now and interpreting failures

```powershell
.\venv\Scripts\Activate.ps1
Start-Process .\data\p2\reports\signal_paths\index.html
# Optional repeat of the offline saved-report check:
python -m trading_app.services.p2_signal_report check --provider fxtradingvision --run-id 20260913T150809Z-2ce3bb73
```

Do not repeat replay/build/tests just to view the finished output. No broker
login, install or .env edit is needed. Expected check: P2_SIGNAL_REPORT_VALID and
saved_report_verified=true. Market cap 2 is displayed for a fixed, documented
comparison—not declared the winning policy. To view another saved scenario,
repeat build with its index; this replaces the single managed chart folder.
All four scenario records remain in the current journal projection, and their
summary is data/p2/reports/historical_replay_summary.json. Historical raw pages
and manifests remain unchanged; source-binding/retention rules still apply.

Stop other P2 writers before replay/report commands. P2_ALREADY_RUNNING means
another writer owns the lock. ENTRY_DEVIATION_REQUIRED means supply an explicit
cap; ENTRY_DEVIATION_NOT_APPLICABLE means it was supplied to an old policy.
SOURCE_CHANGED means source maintenance changed inputs; never bypass the binding.
REPLAY_REQUIRED means the requested run needs replay before report building.
Saved older scenarios lack the new optional field; rebuild via replay if their
report verification requires the new scenario representation. Do not reinterpret
this schema change as a change in historical prices or old execution rules.

## Following work

Carry an explicitly selected, bounded entry policy into prospective shadow with
complete risk/lot/age/spread/margin settings and continuous capture/recovery.
Historical research continues in parallel through bounded pre-signal market
context comparisons; it need not hold up the operational completion milestone.
P1 can receive hypotheses and measurement limitations in the shared handoff, but
there is no Telegram-derived ML training or automatic training-data join. P1's
next step remains LOCK_DECISION_EPISODE_DEVELOPMENT_BUILD_PROTOCOL.
