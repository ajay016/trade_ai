# P2 money calculations attached to signal chronology

Implemented 12 September 2026: BUILD_P2_REPLAY_MONEY_REPORT, the historical-report
slice of BIND_P2_BROKER_FEASIBILITY_TO_REPLAY_AND_SHADOW. Prospective integration
and portfolio exposure/margin/risk gates remain pending.

## What was built

The existing signal-path report accepts an explicit `--lots` per allocation and
optionally a combined `--risk-budget-usd`. After verifying history and rebuilding
the selected saved replay, it calls the existing ICMarkets USD demo terminal's
read-only profit calculator at each allocation's simulated entry/exit prices.
The report displays per-leg money, total complete-path gross USD, and separate
Standard/Raw published commission scenarios beside the original chronology/charts.

No order, order-check, trade-history or Telegram access is added. No automatic
lot sizing, approved risk default or fresh-signal order eligibility is introduced.
Default builds without --lots remain offline chronology reports; money-enabled
builds need the connected terminal. Check stays offline in both cases.

Important files/functions:
- `src/trading_app/p2/shadow/replay_money.py`: MoneySource.profit wraps only broker
  profit calculations with connection/identity/finite-value checks. case_money
  values real simulated allocation exits, validates requested lots/tick grid,
  keeps partial/ambiguous totals unknown, and excludes later uncredited targets.
  attach_money records the current broker specification, receipt time, account
  mode and unknown pricing tier. summarize withholds whole-sample sums if any
  case lacks a complete money outcome. It never averages away unresolved cases.
- `src/trading_app/services/p2_signal_report.py`: new optional --lots,
  --risk-budget-usd, --terminal-path and --expected-server; calculate under the
  existing writer locks and publish inside the existing source-bound report.
  check_files now also recomputes money totals from stored per-case results.
- `src/trading_app/p2/shadow/path_report_render.py`: escaped overall and per-case
  money tables in the same local HTML, with current-vs-historical and cost limits.
- `tests/test_p2_replay_money.py`: nine tests for allocation sums, stopped-then-TP,
  incomplete/ambiguous cases, lot/budget boundaries, SELL/breakeven, API/identity
  failure, HTML escaping, actual managed-file verification/redaction and failed
  build preservation. Full P2 suite: 302 tests passed in 11.854 seconds.

## Real run and saved artifacts inspected

Agent built the money-enabled report for run 20260910T103112Z-598a3155,
scenario 4 (touch-market, one-second declared delay, 0.10 adverse fill slippage),
with 0.01 lot per allocation. Build returned P2_SIGNAL_REPORT_OK with
saved_report_verified=true. The separately executed offline check returned
P2_SIGNAL_REPORT_VALID with the same verified money totals. All five existing
paths remain BOTH_TARGETS_COMPLETED.
Broker calculation time: 11 September 20:13:56 UTC / 12 September 02:13:56 Dhaka.

| Case | TP1 gross USD | TP2 gross USD | Total gross USD | Raw commission-only result USD | Original SL gross-loss diagnostic USD |
|---|---:|---:|---:|---:|---:|
| 1 | 3.80 | 4.80 | 8.60 | 8.46 | 54.20 |
| 2 | 3.80 | 4.80 | 8.60 | 8.46 | 50.20 |
| 3 | 3.80 | 4.80 | 8.60 | 8.46 | 46.20 |
| 4 | 3.80 | 4.80 | 8.60 | 8.46 | 52.20 |
| 5 | 3.80 | 4.80 | 8.60 | 8.46 | 54.20 |

Total gross is $43.00; Standard separate-commission-only total $43.00; Raw
commission-only total $42.30 (five times $0.14). Account net stays unknown.
Original-SL diagnostics exclude an additional adverse stop fill/gap; they are
not guaranteed loss caps and differ from a full slipped-stop scenario. No risk
budget was supplied. Do not add per-case exposure to infer simultaneous account risk.

Agent reopened JSON, checked all five per-leg and per-case amounts and their
relationship to the existing 4.30 average gross price-unit score. HTML contains
five new money tables; all five PNG files passed image validation. Chart plotting
itself is unchanged; no new visual screenshot review is claimed. No new signal or
price download, orders, trade-history search, ML or P1 run. The interpretation is
positive for this sample under the specified conditions, not prospective profitability.

## Interpretation and bounds

Each of two allocations has the full requested lot size. The money total sums
their individual profits; the earlier equal-weight average price-unit score is
not directly a dollar total. Existing simulated spread/slippage is already in
the fill prices and is not charged again. Published commission scenarios replace
the separate optional upstream price-unit fee for this display; that fee is not
added again. Original replay outcomes/net-price-unit fields remain unchanged.

Commission is the frozen published reference reviewed 11 September 2026, with
source links stored in JSON: Standard $0 separate commission; Raw Spread $7 per
round-turn lot for USD gold. This is conditional linear proration, not measured
account charges. Broker rounding, rebates, swap and other fees remain unknown.
Both tariff rows use the SAME saved price path; they do not compare total trading
costs of two different account types. The owner thinks the account may be Raw,
but is unsure; shared configuration says STANDARD. Neither is treated as proof.

Current broker calculations at old simulated prices are not evidence of the
contract/tariff that applied historically, nor actual trade execution. Dollar
results are conditional illustrations at an explicit lot size. The original
five-signal sample is unchanged and does not become new independent evidence.

Original-SL exposure is two times the broker loss from simulated entry to the
ORIGINAL provider SL. It is explicitly a diagnostic, not the effective stop after
edits or a guaranteed maximum loss including gaps. If the original SL no longer
lies on the loss side, this exposure remains unknown. Optional risk comparison
uses that diagnostic plus published commission only, with other costs excluded.
It never approves account risk or evaluates overlapping signals/portfolio margin.

Uncertain alternatives are not collapsed to a chosen winning path. Open or
unfilled cases do not receive a made-up final result. Partial legs can be displayed,
but their total and completed-path commission remain unknown. Stop exits remain
stop exits even if a target is touched later. Off-grid/invalid lots are not rounded.

## Persistence and privacy

Money lives only inside existing managed report.json/index.html in
data/p2/reports/signal_paths; there are no detached signal-money files. Existing
source revision, deletion, expiry, provider purge and replay replacement rules
invalidate the entire managed set when project commands/processes run. All PNGs
and JSON/HTML are checksummed together. A failed broker calculation before publish
leaves the prior valid report with its old generated_at; render/publish failures
scrub the partial managed output. Check verifies integrity and dependency binding,
not current market freshness or a repeated MT5 calculation. Copies already opened
or saved elsewhere cannot be recalled. No background expiry runs in an inactive chat.

## PowerShell commands

Open the same repository in VS Code; select venv\Scripts\python.exe. No dependency
installation or .env changes are needed; both example broker blocks remain intact.

```powershell
.\venv\Scripts\Activate.ps1
python -m trading_app.services.p2_signal_report build --provider fxtradingvision --run-id 20260910T103112Z-598a3155 --scenario-index 4 --lots 0.01 --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe" --expected-server ICMarketsSC-Demo
python -m trading_app.services.p2_signal_report check --provider fxtradingvision --run-id 20260910T103112Z-598a3155
python -m unittest discover -s tests -p "test_p2*.py"
Start-Process .\data\p2\reports\signal_paths\index.html
```

--lots 0.01 means 0.01 EACH, total 0.02 lots; this is a reporting scenario, not an
approved trading size. Scenario 4 is the already-saved touch-market replay with
declared delay/slippage. Do not run build/check alongside another P2 writer.
MT5 connection/identity errors require the documented connected demo terminal;
missing broker calculations fail rather than inventing money. Source/hash errors
require investigation, not bypassing retention or restoring deleted content.
Invalid requested lots remain explicitly unvalued. Do not use --lots on check.

All commands and actual results are also recorded in project_commands.md and
p2_handoff.md. View the generated report rather than repeating a costly build
merely to open it. An ordinary build without --lots replaces it with the earlier
chronology-only form. Explicit lot/risk choices must be supplied for a new money run.

Next: prospective paired shadow money reporting and portfolio exposure/margin
reserve/risk-policy integration. No execution before those gates and explicit
approval. P1 remains LOCK_DECISION_EPISODE_DEVELOPMENT_BUILD_PROTOCOL; no P1 rerun,
sealed outcome access, Telegram-derived training or P1/P2 model join.
