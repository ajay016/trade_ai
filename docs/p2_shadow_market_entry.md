# P2 receipt-based shadow entry policy — 15 September 2026

## Outcome

Implemented the agreed prospective shadow entry-policy integration. The evaluator
can simulate a bounded market entry from actual signal receipt plus configured
latency, instead of requiring an exact provider-zone quote. This extends the
existing captured-live-data replay; it is not a continuously running decision
service, a historical-source-time entry or an order sender.

All **378 P2 tests passed in 16.704s**, including nine new tests. No new market
outcomes were collected; earlier historical findings are unchanged. No Telegram,
MT5, account-money, deployment or P1 research call was made. No orders or ML.
No .env/example/dependency changes; ICMarkets and commented Exness blocks retained.

## Implementation

- `p2/shadow/inputs.py`: Assumptions gains `entry_policy` (default strict-zone)
  and `max_entry_deviation_price_units` (default null). Market entry requires an
  explicit finite nonnegative cap; a cap on strict-zone is rejected.
- `p2/shadow/replay.py`: receipt replay v1.1.0 adds market-on-availability. After
  existing freshness/session/gap/update checks, its first actionable quote must
  pass spread and slipped-fill distance checks. Either failure is terminal, with
  no later retry at a better price. BUY uses ask; SELL uses bid. Broker geometry,
  volume validation, combined reserved risk and simulated rejects remain enforced.
  Existing strict-zone behavior remains unchanged. Captured backfill/initial edit
  snapshots remain excluded; the policy does not make old signals fresh.
- `p2/shadow/scenario.py`: draft includes both fields; validation allows legacy
  plans lacking BOTH fields. Legacy plans retain strict-zone without rewriting
  their bytes/digests. New parameters are snapshotted before quotes; later draft
  edits cannot change a capture, and tampering with its binding is rejected.
- `tests/test_p2_shadow_market_entry.py`: receipt/delay chronology, slippage and
  no retry, spread rejection, risk, cancellation, backfill, SELL stop exits,
  frozen/legacy binding, missing/invalid cap.

An initial test mistakenly treated a quote within the fixture's entry range plus
cap as out of bounds. Corrected that fixture; final full suite passed. No execution
rule was relaxed to pass it. Tests use invented messages/prices, not strategy data.

## Actual local check and settings

Agent ran `p2_scenario check` on the existing ignored
`data/p2/market/shadow_scenario.json`. It returned P2_SCENARIO_INCOMPLETE and
saved_file_verified=true. Nine existing choices remain unset: adverse_slippage,
commission_per_lot_per_side, latency_seconds, lots_per_allocation,
max_combined_risk_usd, max_quote_age_seconds, max_quote_gap_seconds,
max_signal_age_seconds and max_spread. The file was NOT changed or overwritten.

To select the new rule later, add both fields inside that file's `parameters`:

```json
"entry_policy": "market-on-availability",
"max_entry_deviation_price_units": "2"
```

Here 2 means a $2/ounce distance from the provider entry zone, including simulated
slippage, not account dollars at risk. This snippet is an explicit experimental
choice, not an approved production default. Strict-zone uses null for the cap.
All other required values must also be set before capture. Standalone assumptions
JSON used by existing replay/report --assumptions takes these fields at top level.
Do not supply an assumptions override to a capture that already has frozen settings.

## Commands

Open the existing repo in VS Code and select venv\Scripts\python.exe. The agent
used that executable. No install, .env edit or PYTHONPATH is required.

```powershell
.\venv\Scripts\Activate.ps1
# ALREADY RUN: local file validation; currently expected to report INCOMPLETE.
python -m trading_app.services.p2_scenario check --file data/p2/market/shadow_scenario.json
# ALREADY RUN: targeted tests during development, then passing full P2 suite.
python -m unittest discover -s tests -p "test_p2_shadow_market_entry.py" -q
python -m unittest discover -s tests -p "test_p2*.py" -q
```

No need to repeat passing tests. INCOMPLETE is an unfinished configuration, not a
recorder failure; READY indicates settings validate, not profit or live approval.

The following operational commands were NOT run. Use only after the scenario
check says READY and the configured Telegram/MT5 clients are available:

```powershell
# One bounded read-only paired trial, NOT continuous monitoring:
python -m trading_app.services.p2_capture record --seconds 60 --scenario data/p2/market/shadow_scenario.json --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe" --expected-server ICMarketsSC-Demo --source-clock icmarkets-server
# Replace the placeholder with the run ID printed by capture:
$p2CaptureRun = 'PASTE_PRINTED_RUN_ID_HERE'
python -m trading_app.services.p2_live_report build --provider fxtradingvision --run-id $p2CaptureRun
python -m trading_app.services.p2_live_report check --provider fxtradingvision --run-id $p2CaptureRun
Start-Process .\data\p2\reports\live_shadow\index.html
```

Stop other P2 writers first. ALREADY_RUNNING means a writer owns the lock. A
missing cap or invalid scenario prevents starting; no inferred risk values.
Source/binding changes can require rebuilding a report; never bypass validation.
A 60-second trial may contain no new signals and therefore no trade outcome.
Existing reports built with the older replay representation may require rebuilding.

## Next and limits

Complete explicit operating settings and implement automatic bounded capture
rotation/recovery for an extended local shadow trial. Current capture commands
are bounded and the evaluator builds results from saved data; this turn does not
start continuous collection, inline decisions, alerts, VPS hosting or demo orders.
Portfolio margin/equity integration remains pending; the existing combined-risk
check is not a claim that all account constraints are complete.
Historical context research continues alongside operational work, without a
Telegram-derived training-data join. P1 next remains
LOCK_DECISION_EPISODE_DEVELOPMENT_BUILD_PROTOCOL.
