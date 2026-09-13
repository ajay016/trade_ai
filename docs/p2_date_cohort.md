# P2 date-selected signal evidence — 13 September 2026

## Result and conclusion

All five September 10 signals completed both TP1 and TP2 under the same
touch-market assumptions used for the September 11 cohort. There were no stop
exits or later uncredited target touches. This adds another trading date and a
BUY example to the evidence, rather than repeating the previous five signals.
The strict-zone comparison rejected all five slipped entry candidates; those
are policy rejections, not losses. Both comparisons are saved.

Elapsed times below are seconds after source publication, not after actual local
receipt. Dhaka time is UTC+6. The HTML overview also shows elapsed minutes.

| Case | Publication UTC, 10 Sep | Side | Entry | TP1 | SL to entry | TP2 |
| --- | --- | --- | ---: | ---: | ---: | ---: |
| 5 | 07:27:30 | BUY | 47.257 | 1422.029 | 1423.087 | 1426.161 |
| 4 | 09:35:10 | SELL | 2.343 | 3424.609 | 3425.617 | 3494.424 |
| 3 | 12:35:52 | SELL | 7.165 | 54.390 | — | 54.418 |
| 2 | 15:19:54 | SELL | 19.875 | 3001.207 | 3002.451 | 3010.144 |
| 1 | 17:45:03 | SELL | 8.705 | 719.764 | — | 720.768 |

Cases 1 and 3 closed TP2 before a stop amendment was applied. Case 3's targets
are 28 milliseconds apart. In case 1, TP2 closes on the next eligible quote,
before pending amendments are processed; there is no remaining allocation to
modify. Neither dash means an unknown stop loss or a fabricated successful move.

At 0.01 lot EACH allocation (0.02 total per signal), read-only broker calculations
give $3.80 TP1 + $4.80 TP2 = $8.60 gross per signal; **$43 gross for these five**.
The frozen published Raw commission-only scenario is **$42.30**, Standard $43.
Actual account net is unknown, with account tariff, actual fills/acceptance,
other charges and portfolio risk unverified. These are illustrative dollars,
not an approved lot/risk plan. Tariff provenance/limits remain in p2_replay_money.md.

All five message snapshots were received as HISTORICAL_BACKFILL at
2026-09-12T03:59:58.622626+00:00. Each snapshot carries an edit timestamp at or
one second after publication; unavailable earlier text cannot be reconstructed.
The replay is conditional on the retained instructions, not proof of the exact
message contents or execution available to us live at publication. Later price
movement after both allocations close is shown but cannot change their exits.

P2 has not failed this cohort: it found five successful conditional paths.
This small retained sample does not establish future success or actual account
profitability. No orders, ML, P1 run, Telegram connection, new messages or account
deal search occurred. MT5 was used only for historical ticks and profit calculation.

**354 P2 software tests passed in 22.285 seconds**, including eight new date tests.
The real download, two-policy replay, chart/money build and independent offline
check were run. The agent reopened actual JSON and HTML, verified all five PNGs
(1560x624), and visually inspected BUY case 5 and SELL case 3. Software tests
verify behavior; they are separate from the real historical findings above.

## What was implemented and why

Historical collection accepts `--publication-date-utc YYYY-MM-DD`. It filters
recognized initial signals by their source publication day in UTC, before the
existing skip/count selection. This makes comparisons across dates explicit;
incoming messages cannot silently turn a requested day into the latest day.
It does not use TP claims or outcomes to select signals. A maximum of five signals
per batch remains; dates with more signals require explicit bounded batches.

The date is saved in the hashed manifest before downloading prices and inherited
by resume, inspection, extension, replay and charts. Conflicting date overrides
are rejected. An empty date cannot fall back to other signals or replace the
latest valid run pointer. Old manifests without a date keep their old behavior.
The existing whole-source fingerprint still applies: new messages, edits,
retention or deletions can invalidate a run. This is not a way around source binding.

Important changed functions/files:

- `services/p2_history.py`: `validate_publication_date`, `choose`, `run` and CLI
  implement canonical date validation, source-time filtering and persistence.
- `services/p2_historical_replay.py`: `calculate` and sensitivity selection use
  the manifest date so evaluation cannot accidentally switch to newer signals.
- `services/p2_signal_report.py`: chart selection uses the same date and stores
  it in report JSON.
- `tests/test_p2_date_cohort.py`: eight offline tests cover date-before-offset,
  invalid dates, UTC/offset boundaries, resume without refetch, override rejection,
  propagation through replay/report/check, extension inheritance and empty dates.

## Real commands already run

The agent used the existing venv executable. Open the existing folder in VS Code
and select `venv\Scripts\python.exe`; after activation these are equivalent.
No .env, .env.example, dependency or account configuration edits are needed.
Both the ICMarkets and commented Exness example blocks remain unchanged.

```powershell
.\venv\Scripts\Activate.ps1
# ALREADY RUN: new dated cohort; paused normally after 360 pages. Do not repeat.
python -m trading_app.services.p2_history collect --provider fxtradingvision --publication-date-utc 2026-09-10 --signals 5 --before-seconds 300 --after-seconds 6900 --max-new-pages 360 --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe" --expected-server ICMarketsSC-Demo --source-clock icmarkets-server
# ALREADY RUN: same run completed with 240 new and 360 reused pages.
python -m trading_app.services.p2_history collect --provider fxtradingvision --run-id 20260913T135915Z-df01da8f --max-new-pages 360 --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe" --expected-server ICMarketsSC-Demo
# ALREADY RUN: offline comparison of both entry rules with identical assumptions.
python -m trading_app.services.p2_historical_replay --provider fxtradingvision --run-id 20260913T135915Z-df01da8f --spread-scenario archive --latency-seconds 1 --slippage-price-units 0.1 --entry-policy both
# ALREADY RUN: chart build; scenario 2 is touch-market, 0.01 lot EACH allocation.
python -m trading_app.services.p2_signal_report build --provider fxtradingvision --run-id 20260913T135915Z-df01da8f --scenario-index 2 --lots 0.01 --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe" --expected-server ICMarketsSC-Demo
python -m trading_app.services.p2_signal_report check --provider fxtradingvision --run-id 20260913T135915Z-df01da8f
python -m unittest discover -s tests -p "test_p2*.py" -q
```

## Viewing and verification

No download/replay/build is needed to view the finished report. Those are writer
operations and must not run alongside another P2 writer. Stop the active collector
before rebuilding. The managed `signal_paths` output holds the latest report and
replaces previous derived charts; historical raw pages remain. Source changes
invalidate derived reports under existing privacy/retention rules.

```powershell
.\venv\Scripts\Activate.ps1
Start-Process .\data\p2\reports\signal_paths\index.html
# Optional repeat of the offline verification already performed by the agent:
python -m trading_app.services.p2_signal_report check --provider fxtradingvision --run-id 20260913T135915Z-df01da8f
# Optional repeat of the software tests:
python -m unittest discover -s tests -p "test_p2*.py" -q
```

Expected verification: `P2_SIGNAL_REPORT_VALID`, `saved_report_verified: true`.
Build only needs MT5 when `--lots` requests broker-dollar calculations. A plain
build is offline. Check is offline and may take some time to reread raw inputs.
`PARTIAL`/`PAUSED_PAGE_BUDGET` means resume the printed run ID, not start again.
`PUBLICATION_DATE_INVALID` means use YYYY-MM-DD; `NO_PARSED_SIGNALS` means no
retained recognized signals match. `SELECTION_OVERRIDE_FORBIDDEN` means an existing
run must retain its saved date. `SOURCE_CHANGED` requires reassessing the changed
source, never bypassing the binding. `P2_ALREADY_RUNNING` means another writer
owns the lock. MT5 connection failure requires opening the configured terminal;
it is not a signal failure.

## Data coverage and limits

Run **20260913T135915Z-df01da8f** includes all FIVE recognized initial signals on
10 September in the retained journal: four SELL and one BUY. Five minutes before
and 115 minutes after publication were fixed before outcome evaluation, with
one-second instruction delay, 0.10 adverse price-unit slippage and archive bid/ask.
No outcome-driven horizon extension or new risk/timeout setting was introduced.

600 one-minute pages contain 488,981 raw rows; 488,974 distinct quotes summed by
the existing window loader, and 488,962 globally unique timestamp/bid/ask tuples.
The latter also removes nonconsecutive identical tuples retained by that loader.
Actual page receipts: **13 September 13:59:17.398614–14:01:08.924129 UTC**.
These are batch retrieval times, not original quote receipt times.

| Case | Requested window on 10 September, UTC |
| --- | --- |
| 5 | 07:22:30–09:22:30 |
| 4 | 09:30:10–11:30:10 |
| 3 | 12:30:52–14:30:52 |
| 2 | 15:14:54–17:14:54 |
| 1 | 17:40:03–19:40:03 |

These are ten hours in five separate windows, not continuous coverage from
07:22 to 19:40. No empty-page issue was reported; 2,949 conflicting same-timestamp
observations were retained and processed by the existing branching replay.
They produced no unresolved touch-market outcome in this cohort. Historical
message completeness, missing edits and tick completeness remain unproven.

## Next implementation

Continue with the next earlier retained UTC date, 9 September, using identical
assumptions and fixed windows. Inventory shows six recognized initial signals:
evaluate bounded five-plus-one batches and retain every selected outcome, rather
than omit the sixth. Then compare an explicitly chosen entry policy against
actual live receipts in shadow. Historical touch-market results do not silently
change the prospective strict-zone policy. No demo execution is approved.
P1 next remains LOCK_DECISION_EPISODE_DEVELOPMENT_BUILD_PROTOCOL.
