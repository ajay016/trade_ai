# P2 live-capture receipt shadow report

## Update: multi-capture continuity

13 September: repeat --run-id in chronological order to reconstruct a series
with the same captured settings and broker facts. The report tracks surviving
allocations and SL changes across runs while showing downtime and withholding
unsupported outcomes. See [p2_capture_series.md](p2_capture_series.md) for verified
results, bounds and commands. Single-run usage below remains supported.

## Update: settings can now be recorded before capture

12 September: [p2_scenario.md](p2_scenario.md) adds the draft/check and recorder
--scenario workflow. Reports automatically use a verified capture START snapshot
and label it accordingly. The older manual --assumptions workflow below remains
post-capture and is allowed only on captures without a settings snapshot. The
recorded real stale-price run below predates this feature and stays unprecommitted.

Implemented 12 September 2026: BUILD_P2_CAPTURE_BOUND_LIVE_SHADOW_REPORT.

## What was built and why

The existing receipt-based two-allocation simulator now has a report tied to one
verified local quote capture. It selects original live signals first received
inside that capture window; backfills, original edit snapshots and first receipts
outside the window are separately counted. Later updates outside the window
cannot influence its simulation. Every report displays TP1 lots, TP2 lots and
TOTAL lots per signal separately: 0.01 + 0.01 = 0.02, when that scenario is supplied.

Without a scenario it reports coverage/selection and leaves money/lot values
unknown. With a complete explicit scenario it invokes the existing deterministic
receipt replay and reports simulated allocation exits and dollar results after
declared commission only. No risk, slippage, timing or fee default is invented.
The scenario is not proven precommitted; output is expressly post-capture receipt
replay, not untouched prospective validation. Continuous evaluation is not added.

## Actual commands run and observed result

Agent ran ONE real paired receive-only capture for 30 seconds, then built and
independently checked the new report. Both clients stopped normally.

- Run: 20260912T035949Z-4426957a.
- Actual quote capture: 12 September 03:59:55.535081-04:00:25.542103 UTC
  (09:59:55-10:00:25 Dhaka).
- 116 raw quote snapshots; all STALE_QUOTE; zero replay-ready distinct quotes.
  First normalized quote source time was 11 September 20:56:57.576 UTC, received
  12 September 03:59:55.542084 UTC. No clock adjustment was fitted to hide its age.
- Telegram received 197 historical/backfill revisions, zero live revisions in
  the quote window. These revisions are not 197 signals or trades.
- Current parser/lifecycle recognizes 47 historical initial signals; all were
  excluded from live selection as BACKFILL_NOT_LIVE. Zero selected live signals,
  zero completed simulations, dollar results null, CAPTURE_NOT_REPLAY_READY.

Build returned P2_LIVE_REPORT_OK and check returned P2_LIVE_REPORT_VERIFIED, both
saved_report_verified=true. Agent reopened the actual JSON and HTML, checked
selection and unknown amounts/lot labels, verified the raw capture hash chain
and source/receipt timestamps, and confirmed Telegram state STOPPED.

Conclusion: capture-to-report plumbing works and correctly identifies unusable
stale prices and absence of live signals. This run supplies NO fresh trading
outcome, win/loss result or profitability finding. Do not loosen quote-age checks
to turn a Friday quote into a fresh Saturday price. No orders, trade-history
queries, P1 runs, sealed outcomes, ML or new dependencies.

New source observations invalidated the prior historical derived chart report
under its existing source-binding rules. The earlier five-signal $43 gross /
$42.30 Raw commission-only results remain recorded in p2_replay_money.md; this
new run does not overturn them. Do not bypass old manifest/source checks simply
to restore the chart. Existing unrelated files and P1 dirty work are preserved.

## Changed files/functions

- src/trading_app/p2/shadow/live_report.py: evaluate selects live first receipts,
  scopes lifecycle events to the capture, matches explicit scenario symbol facts
  and validity window, uses the existing replay engine and withholds totals when
  any selected case is incomplete. render escapes HTML and states lot totals.
- src/trading_app/services/p2_live_report.py: build/check validates the raw capture,
  optional scenario file and journal source; publishes checksummed JSON/HTML.
  Check independently repeats evaluation, validates scenario/capture digests and
  compares regenerated HTML. It preserves the historical lifecycle projection.
- src/trading_app/p2/storage/live_report_cache.py: invalidates only the fixed
  index.html/report.json/binding.json files and their temp files. Refuses linked
  paths; never recursively deletes unrelated files. Missing bindings are scrubbed
  on the next journal open.
- src/trading_app/p2/storage/journal.py: invalidates the new managed report BEFORE
  source/lifecycle mutations and reconciles source bindings during compaction.
- tests/test_p2_live_report.py: ten new tests cover live TP1/TP2 and money, lots,
  backfill/outside-window exclusion, missing scenario, later updates, stale capture,
  symbol/provenance mismatch, replay recomputation, source redaction/expiry,
  scenario/HTML tampering, crash binding cleanup and HTML escaping.

Final full P2 suite: **312 tests passed in 12.357 seconds**. Tests use invented
signals/quotes/scenarios; their profitable examples are not real broker evidence.
Initial tests caught and fixed deterministic dictionary rendering after JSON reload;
other initial failures were fixture enum/numeric-format assertions. No failed tests
remain. No .env or .env.example edits; ICMarkets and commented Exness blocks remain.

## Run now in VS Code PowerShell

Open this repository, select venv\Scripts\python.exe, then activate:

```powershell
.\venv\Scripts\Activate.ps1
```

Agent ALREADY ran these successfully; no need to repeat the capture or tests:

```powershell
python -m trading_app.services.p2_capture record --seconds 30 --interval 0.25 --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe" --expected-server ICMarketsSC-Demo --source-clock icmarkets-server
python -m trading_app.services.p2_live_report build --provider fxtradingvision --run-id 20260912T035949Z-4426957a
python -m trading_app.services.p2_live_report check --provider fxtradingvision --run-id 20260912T035949Z-4426957a
python -m unittest discover -s tests -p "test_p2*.py"
```

To view the saved result NOW (owner viewing commands):

```powershell
Start-Process .\data\p2\reports\live_shadow\index.html
Get-Content .\data\p2\reports\live_shadow\report.json
```

For a later fresh capture, rerun the paired capture command when quotes update;
use its returned run ID for build/check. Both collection and report commands own
the quote and Telegram process locks: stop the recorder before building a report.
Status is safe in a second terminal: `python -m trading_app.services.p2_capture status`.
An inactive chat does not collect or monitor. Each capture is currently bounded
to at most 3600 seconds; this report does not carry open positions across runs.

## Explicit scenario workflow (not yet run on real signals)

Each capture materializes replay_assumptions.template.json inside its run directory.
Copy that template to a new scenario.json in the SAME ignored run directory and
edit it in VS Code. Preserve measured contract/lot/stop/freeze facts. Use
evidence=UNVERIFIED_SCENARIO; all missing commission/slippage/risk/freshness/spread/
latency and per-allocation lot values must be explicitly supplied. Valid_from and
valid_until must cover the capture. The template is deliberately not runnable
until complete. Synthetic test policy values are not owner-approved defaults.

After filling a scenario for a CLEAN future capture, use:

```powershell
# Replace CAPTURE_ID with that capture's real ID; these are templates, not commands already run.
python -m trading_app.services.p2_live_report build --provider fxtradingvision --run-id CAPTURE_ID --assumptions "data/p2/market/CAPTURE_ID/scenario.json"
python -m trading_app.services.p2_live_report check --provider fxtradingvision --run-id CAPTURE_ID
```

These commands use actual receipt chronology, but retrospectively chosen scenario
settings are still not precommitted evidence. The engine's existing strict entry
zone, stale-message, stop/freeze and risk rules remain unchanged; report exclusions
are not automatically losses. The declared commission result excludes other
unmodeled costs. Actual broker acceptance/margin and combined portfolio risk are
not validated by this report. The owner has not yet supplied a full policy.

## Failures, privacy and next step

CAPTURE_NOT_REPLAY_READY means inspect quote issues; SCENARIO_REQUIRED means the
capture can support replay but explicit assumptions are absent. No trade or loss
is inferred. Symbol-fact/window mismatch requires a scenario matching this capture.
P2_LIVE_REPORT_INVALID_REBUILD_REQUIRED means a saved source, quote/scenario file
or output changed; invalid managed files are removed. P2_ALREADY_RUNNING means
finish/stop the other writer, never delete its active lock.

The managed set is data/p2/reports/live_shadow/{index.html,report.json,binding.json}.
Source mutation/deletion/expiry/purge removes it when commands run. Quote/scenario
changes are detected by check; no file watcher or background expiry is running.
Unrelated files and external copies are outside management. No message bodies,
channel/account identifiers or credentials are included in the report.

Next: agree and save explicit shadow scenario choices BEFORE a longer fresh-price
collection, then support multi-capture continuity so signals lasting hours remain
tracked. Portfolio exposure/margin reserve and approved risk policy remain later
execution prerequisites. No demo execution is approved. P1 stays at
LOCK_DECISION_EPISODE_DEVELOPMENT_BUILD_PROTOCOL.
