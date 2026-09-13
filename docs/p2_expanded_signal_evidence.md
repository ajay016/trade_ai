# P2 expanded real signal evidence — 13 September 2026

## Result and conclusion

Retrieved and evaluated FIVE additional recorded FXTradingVision SELL signals
published on 11 September, separate from the five studied before 10 September.
All five new conditional touch-market paths completed entry -> TP1 -> SL to entry
-> TP2. No allocation stopped before its target; no later uncredited TP touch.
This is additional historical signal/market evidence, not just an infrastructure test.

The same previously used assumptions were declared before this evaluation:
archive bid/ask, one-second instruction delay, 0.10 adverse price-unit slippage
per fill, equal TP1/TP2 allocations, initial provider SL and SL-to-entry after TP1.
The five newest recognized initial signals were selected by publication recency,
not by their claims/outcomes. Five minutes before and 115 minutes after each
publication were fixed before downloading/evaluating; no horizon extension was
made after seeing these outcomes. No new risk budget or trading timeout was invented.

| Report case | Publication UTC, 11 Sep | Entry after publication | TP1 after publication | SL change after publication | TP2 after publication |
| --- | --- | ---: | ---: | ---: | ---: |
| 5 | 14:16:10 | 251.755s | 482.608s | 483.624s | 491.278s |
| 4 | 14:22:12 | 8.895s | 120.608s | 121.624s | 129.278s |
| 3 | 14:26:18 | 93.969s | 245.860s | 246.949s | 331.338s |
| 2 | 14:34:00 | 692.654s | 1501.258s | 1502.279s | 1561.610s |
| 1 | 14:52:12 | 53.754s | 178.775s | 180.010s | 225.191s |

Dhaka publication times are UTC+6: 20:16:10 through 20:52:12. The saved JSON
contains full event timestamps and unrounded seconds; HTML adds elapsed minutes.
For example, case 2's entry was 14:45:32.654 UTC, TP1 14:59:01.258, SL change
14:59:02.279, TP2 15:00:01.610. These are simulated source-time events, NOT actual
orders or original local fill receipts. The messages were actually received as
backfill on 12 September at 03:59:57.126684 UTC.

At the previously illustrated 0.01 lot EACH allocation (0.02 total per signal),
read-only current broker calculations give $3.80 TP1 + $4.80 TP2 = $8.60 gross
per signal; $43 gross across five. Published/prorated Raw commission-only result
is $8.46 each / $42.30 total. Standard separate-commission-only total is $43.
Actual account net is unknown; the account tier is unconfirmed, and swaps,
rounding/other charges and real order acceptance/fills are not verified. Both
tariff rows use the same archive price path. See p2_replay_money.md for the frozen
tariff source and calculation limits. No money was earned or orders placed here.

The strict-zone comparison was also run with the SAME delay/slippage: all five
had quote touches but no simulated entry because their allowed entry zone could
not accommodate the slipped fill. Those are policy rejections, not stop losses.
The successful result depends on touch-market semantics: observed zone touch,
then an adverse slipped market fill. The current prospective receipt simulator
still uses its existing strict-zone entry rule; this turn does not change it.

This adds five successful historical scenarios to the five previously documented;
it does not justify a general win rate or account profitability claim. All five
new messages are SELL signals within 36 minutes on one afternoon. Cases 4 and 5
share TP exit times and simulated entry price, so these are correlated paths,
not five independent market regimes. Their windows overlap. Other dates, receipt
delays, rejected/missed entries and simultaneous risk still need evaluation.
Historical edits or unavailable messages cannot be recovered by this analysis.

## Data actually retrieved and checked

Run: **20260913T131639Z-63269a25**. Five selected from 47 recognized initial
signals; skip=0. 600 one-minute pages; 550,651 raw quote rows, 550,641 distinct
quotes summed within windows. Across overlapping windows there are **148,792
unique (source timestamp, bid, ask) tuples**, not 550,641 independent observations.
Requested union: **11 September 14:11:10–16:47:12 UTC**. Each individual signal
has its fixed 120-minute pre/post window. Actual page receipts:
**13 September 13:16:47.322979–13:18:39.892096 UTC**.

No empty-page issue was reported. 2,737 conflicting same-timestamp observations
were retained across windows and processed by the existing alternative-order
replay; none produced an unresolved alternative for these completed touch-market
paths. Historical completeness is not guaranteed. No new historical spread
calibration was fitted; the selected scenario uses the returned archive bid/ask.

## Implementation and tests

- services/p2_history.py: corrected the batch ceiling. The 250,000-row one-window
  budget now scales with the requested signal count, capped at the existing
  1.25-million-row absolute batch ceiling. Existing independent page/window/time
  limits and resume hashes remain. No new config key or outcome-based filtering.
- p2/shadow/path_report.py: timing_summary derives entry/TP/stop/SL-change elapsed
  seconds from saved scenario events. Ambiguous branches do not get exact summary
  times. Later uncredited touches remain separate from exits. build_case persists
  this summary in the source-bound JSON; report version 1.1.0.
- p2/shadow/path_report_render.py: an all-signals overview table shows publication,
  side, outcome and elapsed event minutes above the existing five PNG charts and
  detailed event ledgers. Unknown events are dashes, not zero-time fills.
- tests/test_p2_history.py: regression tests for a multi-signal batch crossing the
  one-window budget and continued enforcement of the absolute ceiling.
- tests/test_p2_signal_report.py: exact elapsed values, absent stops, stopped legs
  versus later target touches, and withholding ambiguous overview times.

**346 P2 tests passed in 21.091 seconds**, including five new tests. The initial
real download correctly stopped at the old ceiling after 274 saved pages. After
the fix, the SAME run resumed: 274 pages reused and 326 additional pages retrieved.
The original selection, horizons and page receipts were preserved. No data was
deleted to make this pass. Managed replay independently reread/recomputed outcomes.
Report build/check both succeeded with saved_report_verified=true. Agent reopened
the actual JSON/HTML, verified all five PNGs (1560x624), and visually inspected
cases 1 and 2. The overview and event timestamps match the saved chronology.

No Telegram connection/new message collection, order functions, account deal
searches, paid APIs, model training or P1 runs. MT5 was used read-only for historical
ticks and current profit calculations. No .env/example/dependency changes; both
ICMarkets and commented Exness blocks are preserved. Shared/P1 dirty work is kept.

## Commands ALREADY run

Existing repository in VS Code, interpreter venv\Scripts\python.exe. Agent used
the full venv executable; after activation the equivalent commands are:

```powershell
.\venv\Scripts\Activate.ps1
# Initial download: stopped after 274 pages at the old batch ceiling. Do NOT repeat.
python -m trading_app.services.p2_history collect --provider fxtradingvision --signals 5 --skip-signals 0 --before-seconds 300 --after-seconds 6900 --max-new-pages 360 --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe" --expected-server ICMarketsSC-Demo --source-clock icmarkets-server
# Successful resume of the SAME run after the fix:
python -m trading_app.services.p2_history collect --provider fxtradingvision --run-id 20260913T131639Z-63269a25 --max-new-pages 360 --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe" --expected-server ICMarketsSC-Demo
# Successful offline comparison, preserving both entry-rule results:
python -m trading_app.services.p2_historical_replay --provider fxtradingvision --run-id 20260913T131639Z-63269a25 --spread-scenario archive --latency-seconds 1 --slippage-price-units 0.1 --entry-policy both
# Successful charts plus read-only money illustration; scenario 2 is touch-market:
python -m trading_app.services.p2_signal_report build --provider fxtradingvision --run-id 20260913T131639Z-63269a25 --scenario-index 2 --lots 0.01 --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe" --expected-server ICMarketsSC-Demo
# Successful OFFLINE saved report check:
python -m trading_app.services.p2_signal_report check --provider fxtradingvision --run-id 20260913T131639Z-63269a25
python -m unittest discover -s tests -p "test_p2*.py" -q
```

No need to repeat the download/replay/build/tests to view the result. Check rereads
the historical input files and may take some time; it does not connect to MT5.
Build needs MT5 only when --lots is included; without --lots it produces an offline
chronology report without broker-dollar calculations.

## What the owner can run NOW

```powershell
.\venv\Scripts\Activate.ps1
Start-Process .\data\p2\reports\signal_paths\index.html
# Optional independent recheck, no MT5 needed:
python -m trading_app.services.p2_signal_report check --provider fxtradingvision --run-id 20260913T131639Z-63269a25
# Optional software regression tests:
python -m unittest discover -s tests -p "test_p2*.py" -q
```

Success: P2_SIGNAL_REPORT_VALID, five BOTH_TARGETS_COMPLETED, verified report.
Stop active P2 writers before replay/report/history operations. P2_ALREADY_RUNNING
means another writer owns the lock. SOURCE_CHANGED means retention/new messages
or deletion changed the source; do not bypass the binding. PARTIAL means resume
the printed run ID. RUN_LIMIT still applies to genuinely oversized requests.

The single managed signal_paths report replaces previous derived charts. Source
changes invalidate reports when project commands run; raw market pages remain.
Saving the new historical projection also invalidated the earlier live_shadow
derived report under the existing journal cache rules; its raw captures remain.
Do not use independent copies as an excuse to bypass deletion/retention rules.

## Next practical priority

Continue the chronological sample on other trading dates with a declared cohort,
entry rule and fixed horizon, recording every selected outcome. This takes
priority over more infrastructure-only turns. Then compare the same entry rule
against actual live receipt delays in shadow; the current strict-zone receipt
policy must not silently be treated as equivalent to this historical touch-market
scenario. Automatic rotation remains a supporting task. No demo execution is
approved. P1 next stays LOCK_DECISION_EPISODE_DEVELOPMENT_BUILD_PROTOCOL.
