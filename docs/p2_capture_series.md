# P2 continuity across capture runs

Implemented 13 September 2026: BUILD_P2_MULTI_CAPTURE_CONTINUITY.

## Outcome

A shadow report can now follow the same signal through several explicitly selected
captures. For example, TP1 closes in run A, the remaining allocation's SL moves to
entry, and run B can close TP2 or stop that allocation. The first entry and TP1 are
not counted again. A later TP2 touch cannot revive an allocation already stopped.
Moving SL to entry still does not guarantee breakeven after costs.

The report rebuilds one chronological replay from the retained source messages
and verified quote files. It does not trust or reload a saved profit figure as
position state. Rebuilding with another run preserves chronology, pending stop
amendments and the existing simulator's initial-risk reservations. Open allocations
at the current end remain unresolved and are labelled awaiting_more_capture.

Every run must have identical captured settings, broker facts and source-clock
convention to support simulation. A series with no settings in any member is
coverage-only. Mixed/mismatched settings are rejected; post-capture --assumptions
cannot be used to rewrite a series. The scope is the union of recorded receipt
windows: a signal first received during downtime cannot become a fresh entry.

Recording gaps are displayed in seconds. The existing declared max_quote_gap_seconds
controls when a price gap makes an open outcome uncertain. Smaller gaps remain
visible and are subject to the same sampling assumptions as other inter-quote
intervals; this does not prove no SL/TP was touched between samples. Once marked
QUOTE_GAP, the case does not become a win because a target is seen later. Any
unusable capture currently blocks simulated results for the whole selected series.

Duplicate run IDs, reversed order, overlapping recording windows, conflicting
same-time quotes and regressing source times are rejected. Only identical source
quotes at a boundary are deduplicated, retaining the earliest recorded receipt;
all raw receipts remain in their original files. Max 24 runs and 100,000 input
quotes, plus the existing simulator work limits. This is bounded offline reporting,
not an indefinite online service or incremental execution engine.
The selected run list itself is not preregistered and need not contain all local
runs. Settings snapshots alone do not establish unbiased provider performance.

## Verification actually performed

Full P2 suite: **341 tests passed in 19.398 seconds**, including 15 new tests.
Invented scenarios verify TP1 then TP2 across runs, entry-stop preservation,
stop before later TP2, large-gap uncertainty, new signals received during downtime,
duplicate/order/overlap checks, settings/specification mismatch, stale captures,
boundary dedup/conflict, retained risk reservation, reproducible output and privacy
deletion/tamper invalidation. The initial test run exposed a dedup comparison that
constructed an invalid temporary quote; fixed by comparing fields without changing
timestamps. All tests passed afterward. These tests are not strategy evidence.

Agent inspected all five existing raw local capture headers/hash chains without
printing Telegram bodies or credentials. Then built/checked a real saved series:

| Run | UTC window | Raw snapshots | Usable distinct quotes |
| --- | --- | ---: | ---: |
| 20260909T173019Z-78f0b0f6 | 9 Sep 17:30:19.103637–17:31:19.108175 | 230 | 173 |
| 20260912T035949Z-4426957a | 12 Sep 03:59:55.535081–04:00:25.542103 | 116 | 0 (stale) |

There are **90.01156 seconds of recording**, not continuous coverage between
those dates. The intervening unrecorded gap is **210,516.426906 seconds** (about
58.48 hours). Build/check returned P2_LIVE_REPORT_OK/P2_LIVE_REPORT_VERIFIED.
47 historical initial signals were excluded; zero live signals, zero completed
simulations and unknown dollar results. Both old runs lack captured settings.
The saved JSON, HTML, run order, raw digests and combined binding were reopened
and verified. This replaces the prior single-capture report in the same managed
live_shadow folder; raw recordings and unrelated files remain preserved.

Conclusion: series reconstruction and checks work. There is no new market sample,
win/loss result or evidence changing the earlier five historical signals. No
connections, order execution, trade-history queries, P1 runs or ML were performed.

## Important files/functions

- src/trading_app/p2/shadow/capture_series.py: combine validates chronology,
  captured policy/facts, windows and quote boundaries; produces a bounded series
  input and explicit downtime ledger. Per-run measurements remain per-run.
- src/trading_app/services/p2_live_report.py: bundle loads/verifies all selected
  raw captures; run binds ordered IDs/digests to saved outputs and independently
  rebuilds them on check. Repeated --run-id selects a series; old single-run calls
  remain supported. No current scenario file is needed when snapshots exist.
- src/trading_app/p2/shadow/live_report.py: evaluate selects receipts in the union
  of actual recording windows and invokes the existing simulator once; render
  shows recording windows, gaps, entry times, active SL and each allocation's
  exit reason/time. Version 1.2.0, so older rendered reports should be rebuilt.
- tests/test_p2_capture_series.py: 15 new offline tests. The existing replay engine
  itself was not changed. Its risk reservation now naturally spans selected runs.
- docs/p2_scenario.md: corrected the risk-field explanation: the simulator already
  reserves initial risk across open/uncertain signals, not just the current signal.
  Account equity, margin and broker execution remain unverified.

The existing fixed-file cache handles source revision/deletion/expiry invalidation.
The same managed index.html/report.json/binding.json serves single or series reports;
only the latest build is retained there. Check must use the same ordered run IDs.
External copies are outside managed deletion. Retention is applied when commands
run, not by an inactive chat. Replay requires retained source inputs and all runs.

## Commands already run — no need to repeat

Existing repository and venv, no installation or .env changes:

```powershell
.\venv\Scripts\python.exe -m unittest discover -s tests -p test_p2_capture_series.py -q
.\venv\Scripts\python.exe -m unittest discover -s tests -p "test_p2*.py" -q
.\venv\Scripts\python.exe -m trading_app.services.p2_live_report build --provider fxtradingvision --run-id 20260909T173019Z-78f0b0f6 --run-id 20260912T035949Z-4426957a
.\venv\Scripts\python.exe -m trading_app.services.p2_live_report check --provider fxtradingvision --run-id 20260909T173019Z-78f0b0f6 --run-id 20260912T035949Z-4426957a
```

## Owner commands now and later

Open the repository in VS Code and select venv\Scripts\python.exe. View the result:

```powershell
.\venv\Scripts\Activate.ps1
Start-Process .\data\p2\reports\live_shadow\index.html
```

For NEW collection, complete the existing local shadow_scenario.json using the
field explanations in [p2_scenario.md](p2_scenario.md); no missing choice has been
turned into a default. Keep the same settings for all runs in a series. Check first:

```powershell
python -m trading_app.services.p2_scenario check
```

Only after P2_SCENARIO_READY and while MT5 demo gold quotes update:

```powershell
python -m trading_app.services.p2_capture record --seconds 1800 --interval 0.25 --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe" --expected-server ICMarketsSC-Demo --source-clock icmarkets-server --scenario data/p2/market/shadow_scenario.json
```

The 30-minute recording command above was NOT run this turn. Repeat sequentially
for another run and retain the printed IDs. Never start two paired/standalone
Telegram recorders together. Status is safe in a second terminal:

```powershell
python -m trading_app.services.p2_capture status
```

After both runs stop, use their actual IDs, earliest first. The PowerShell variables
below are only names for those IDs, not secrets or configuration changes:

```powershell
$p2FirstRun = 'REPLACE_WITH_FIRST_RUN_ID'
$p2SecondRun = 'REPLACE_WITH_SECOND_RUN_ID'
python -m trading_app.services.p2_live_report build --provider fxtradingvision --run-id $p2FirstRun --run-id $p2SecondRun
python -m trading_app.services.p2_live_report check --provider fxtradingvision --run-id $p2FirstRun --run-id $p2SecondRun
Start-Process .\data\p2\reports\live_shadow\index.html
```

Add further --run-id arguments to extend the same series. Do not use latest twice:
it resolves to the same capture and is rejected. Stop writers before build/check;
P2_ALREADY_RUNNING means finish/stop the other process, never delete active locks.

Success is P2_LIVE_REPORT_VERIFIED with the expected ordered run_ids. Missing
settings yield SCENARIO_REQUIRED; stale/bad captures yield CAPTURE_NOT_REPLAY_READY.
Neither means a trading loss. P2_SERIES_SETTINGS_CHANGED/BROKER_FACTS_CHANGED means
the runs cannot share one fixed-policy simulation. OVERLAP_OR_ORDER/DUPLICATE_RUN
means fix the selected list. INVALID_REBUILD means source/capture/output changed.

## Next step and limits

Operationally: finish explicit settings and obtain fresh paired captures. Next
implementation: automatic bounded capture rotation inside one foreground paired
collector, reducing manual restarts and recording gaps. Then add measured account
margin/equity checks and fuller exposure policy before any separately approved
demo execution. No server, scheduler, real-time order placement, actual account
net calculation, TP3/TP4 or ML was added. .env/example preserve ICMarkets and
commented Exness. P1 next remains LOCK_DECISION_EPISODE_DEVELOPMENT_BUILD_PROTOCOL.
