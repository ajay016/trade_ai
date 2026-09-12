# P2 settings saved before collection

## Update: use the same settings for a capture series

13 September: [p2_capture_series.md](p2_capture_series.md) implements continuity
across selected runs. Each member must have the same captured parameters; reports
rebuild from source inputs and display recording gaps. The old next-step text
below is historical. Account margin/equity checks and automatic collector rotation
remain planned; no execution is approved.

Implemented 12 September 2026: BUILD_P2_PRE_CAPTURE_SCENARIO_BINDING.

## Outcome and purpose

The recorder can now save explicit simulation settings in the first durable
capture record, before it samples a quote. The later shadow report uses that
snapshot. Editing the original settings file cannot rewrite the recorded choice;
an external replacement scenario is rejected. This makes future comparisons more
meaningful because cost, lot, freshness and risk settings are recorded before the
price path is collected. It does not establish profitability or approve execution.

The workflow is draft -> edit -> check -> paired capture with --scenario ->
report build -> report check. Merely creating/checking a file is NOT a precommit.
Only a capture containing the START snapshot gets scenario_precommitted=true.
This flag means local settings chronology only: it is not a trusted external
timestamp, cryptographic protection against rewriting all local files, frozen
parser/engine code, an untouched holdout or proof of correct broker fills.

Scope THIS_CAPTURE is fixed in advance. The existing replay input's validity
dates are resolved from actual capture START/END. They describe observed coverage,
not a forced liquidation timeout. Open allocations remain unresolved at the end;
no result or cross-capture position carry is invented. No TP3/TP4 implementation.

## What actually ran

- Full P2 suite: **326 tests passed in 12.635 seconds**, including 14 new tests.
  After draft-directory/path and capture completeness-label adjustments, the 14 targeted tests
  were rerun. Invented signals/quotes exercise both targets and frozen settings;
  these are software tests, not additional market wins.
- Created data/p2/market/shadow_scenario.json using the verified START broker facts
  from run 20260912T035949Z-4426957a. Reopened its actual saved JSON and formatted it
  for editing. Check correctly returns P2_SCENARIO_INCOMPLETE with nine missing
  choices. No existing owner file was overwritten; draft refuses an existing path.
- Rebuilt and independently checked the saved real capture report, including its
  raw hash chain and regenerated JSON/HTML. P2_LIVE_REPORT_VERIFIED, 47 backfill
  initial signals excluded, zero live signals, zero completed simulations and
  unknown dollars. Its existing 116 stale snapshots remain unusable for replay.
  This OLD capture correctly retains scenario_precommitted=false.
- CLI help, whitespace and Git-ignore checks passed. Actual saved JSON/HTML,
  raw START/END times and digest were inspected; both client status files say
  STOPPED. Git emitted advisory CRLF/global-ignore warnings; repo ignores matched.
- No new Telegram/MT5 connection, signal/price collection, trade-history query,
  order, ML, P1 run, sealed-outcome inspection or dependency installation.

Conclusion: the settings-to-capture-to-report workflow is implemented and tested.
There is no new win/loss or profit conclusion. Earlier five historical TP1/TP2
findings are unchanged; they are not repeated or enlarged by these tests.

## Files and functions

- p2/shadow/scenario.py: draft copies only whitelisted measured symbol facts;
  validate/load enforce the exact bounded schema and explicit numeric values;
  bind copies settings into the capture START record and checks current symbol
  facts; resolve/bound_assumptions reconstruct coverage dates and verify the
  provider, snapshot fingerprint and timestamp.
- services/p2_scenario.py: offline draft/check CLI; no-overwrite creation, local
  paths and quote-writer lock, readable JSON, missing-field list and lot total.
- p2/shadow/quote_capture.py: capture accepts a complete optional scenario; the
  snapshot is fsynced before the first poll. materialize rechecks it against the
  original START specification and exposes it to the report.
- services/p2_capture.py: --scenario validates before constructing the MT5 adapter,
  requires paired capture and an already allowlisted provider. Fresh broker facts
  must match before sampling. Existing commands without --scenario still work.
- services/p2_live_report.py: loads captured settings automatically, refuses
  overrides, rechecks the saved report independently. A stale capture still gets
  an honest coverage report with unknown money even when settings were supplied.
- p2/shadow/live_report.py: verifies settings/provider identity and labels whether
  settings were recorded at START. Version 1.1.0; old reports need rebuilding.
- tests/test_p2_scenario.py: 14 tests covering draft/validation/lot total, no
  connection with missing settings, allowlist/paired requirements, before-poll
  durability, independent snapshot, changed broker facts, invalid binding/hash,
  edit/override handling, stale prices and complete invented TP1/TP2 replay.

Managed report privacy/invalidation rules remain in effect. The settings draft
and START snapshot contain no Telegram message bodies or account credentials.
Local draft settings remain in ignored data/p2/market; no new .env variables.
Both the ICMarkets and commented Exness .env.example blocks are preserved.

## Fill the local draft

Open the repo in VS Code; select venv\Scripts\python.exe with Python: Select
Interpreter. Open data/p2/market/shadow_scenario.json in the Explorer. Keep the
measured facts, broker, symbol, evidence, provider and scope as generated. Replace
these nine null values with explicit decimal strings, for example "0.01" for a
deliberately selected per-allocation lot scenario. Test fixture values are not
approved defaults. Zero is accepted for commission/slippage/latency only; it is
an explicit assumption, never a claim that a missing charge was measured as zero.

| Field | Plain-English meaning and units |
| --- | --- |
| lots_per_allocation | Lots for EACH leg; 0.01 means 0.01 for TP1 + 0.01 for TP2 = 0.02 total. |
| max_combined_risk_usd | Combined modelled USD risk ceiling for a candidate's two allocations plus initial risk still reserved by open/uncertain signals in the replay. Does not measure margin, account equity or guarantee a stop-loss cap. |
| commission_per_lot_per_side | USD charge for one lot on ONE side; the existing published Raw scenario of $7 round turn corresponds to 3.50 here, conditional on that tariff applying. Actual account tier/charges remain unconfirmed; see p2_broker_feasibility.md. |
| adverse_slippage | Assumed adverse price movement per fill, in XAUUSD price units. |
| max_spread | Largest acceptable ask-minus-bid difference in XAUUSD price units. |
| max_signal_age_seconds | Oldest original signal allowed when a quote could trigger its entry. |
| max_quote_age_seconds | Maximum age of a quote at its recorded local receipt. |
| max_quote_gap_seconds | Largest allowed gap between quote source times during evaluation. |
| latency_seconds | Assumed delay before an instruction becomes usable by the simulator. |

The recorder also retains its existing independent quote-quality checks. Increasing
a scenario limit cannot rehabilitate a raw STALE_QUOTE. These choices do not need
account numbers, credentials, a manual trade or another search of trade history.

## Commands already run this turn

Using the existing venv directly (activation is optional):

```powershell
.\venv\Scripts\python.exe -m trading_app.services.p2_scenario draft --provider fxtradingvision --run-id 20260912T035949Z-4426957a
.\venv\Scripts\python.exe -m trading_app.services.p2_scenario check
.\venv\Scripts\python.exe -m trading_app.services.p2_live_report build --provider fxtradingvision --run-id 20260912T035949Z-4426957a
.\venv\Scripts\python.exe -m trading_app.services.p2_live_report check --provider fxtradingvision --run-id 20260912T035949Z-4426957a
.\venv\Scripts\python.exe -m unittest discover -s tests -p "test_p2*.py" -q
.\venv\Scripts\python.exe -m unittest discover -s tests -p test_p2_scenario.py -q
```

Do not repeat draft: the file now exists and the command will refuse to replace
it. Repeating check/tests is safe and optional. Incomplete check intentionally
returns exit code 2; the draft creation itself succeeds with exit code 0.

## Owner commands now and for the next fresh capture

No .env edits, editable reinstall or new environment needed. In VS Code PowerShell:

```powershell
.\venv\Scripts\Activate.ps1
# View the saved coverage report now; this does not collect anything.
Start-Process .\data\p2\reports\live_shadow\index.html
# After editing the nine draft choices in VS Code:
python -m trading_app.services.p2_scenario check
```

Wait for P2_SCENARIO_READY before using --scenario. While the ICMarkets demo
terminal is connected and gold quotes are updating, the following is a NEW,
30-minute foreground collection example, **not run this turn**:

```powershell
python -m trading_app.services.p2_capture record --seconds 1800 --interval 0.25 --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe" --expected-server ICMarketsSC-Demo --source-clock icmarkets-server --scenario data/p2/market/shadow_scenario.json
# Safe in a second terminal while collection runs:
python -m trading_app.services.p2_capture status
# After capture stops, inspect and evaluate that run:
python -m trading_app.services.p2_capture inspect --run-id latest
python -m trading_app.services.p2_live_report build --provider fxtradingvision --run-id latest
python -m trading_app.services.p2_live_report check --provider fxtradingvision --run-id latest
Start-Process .\data\p2\reports\live_shadow\index.html
```

Use the printed explicit run ID instead of latest if another capture has since
run. Success: clean capture reports P2_QUOTES_CAPTURED; report check returns
P2_LIVE_REPORT_VERIFIED and scenario_precommitted=true. Zero live signals remains
a valid empty observation, not a trading failure. Every capture is bounded to
1-3600 seconds; --seconds is recording duration, not a trading timeout.

One paired recorder at a time. Stop any standalone p2_recorder record before
starting p2_capture. Stop collection before inspect/build/check/scenario commands;
they use writer locks. Status alone is safe concurrently. Ctrl+C stops collection;
inspect interrupted data before interpreting it. No inactive chat monitors.

## Failures and next implementation

P2_SCENARIO_INCOMPLETE lists missing settings. SYMBOL_FACTS_MISMATCH means the
broker's current contract/lot/stop/freeze facts differ; create a new draft from
new measured facts, review it, then start a new run. PROVIDER_NOT_ALLOWLISTED
requires the already authorized provider mapping; do not add arbitrary channels.
OVERRIDE_FORBIDDEN protects the captured choice; a new scenario belongs to a new
capture. INVALID_REBUILD means a binding/source/artifact changed. P2_ALREADY_RUNNING
means stop/finish the other writer; never delete an active lock file.

Next operational step: complete the explicit scenario, collect fresh paired data
and inspect the receipt-based report. Next implementation: multi-capture continuity
so an open TP2 allocation can be followed across collection runs without double
counting or hiding gaps. Portfolio exposure/margin reserve and approved demo
execution remain later. P1 stays at LOCK_DECISION_EPISODE_DEVELOPMENT_BUILD_PROTOCOL.
