# P2 independent market outcomes — 27 September 2026

## What was built and why

Phase 3.2 now has a saved, explicitly versioned broker-only labeled dataset.
The preceding build supplied market inputs; this build supplies future movement
targets, chronological partitions and supported tick paths. This makes a bounded
ML experiment possible without confusing candle movements with executed trades.
No model was trained this turn. This is not a VIP signal performance report.

The fixed setup is a completed M1 close outside the preceding 20-bar high/low.
It uses the 15 previously saved causal market features and reserves 120 minutes
after each selected setup before selecting another, regardless of its outcome.
These are independently generated market setups, not statistically independent
samples: their feature histories may overlap. Research SL/TP geometry is 2 ATR
stop, 1 ATR TP1 and 2 ATR TP2; demo/provider settings were not changed.

All source bars were considered chronologically. Of 353,448 bars, 15,717 lacked
the required features/warmup, 299,434 had no setup, 35,589 were overlapping
triggers, and 2,708 were selected. No winning-outcome selection was performed.
The source request covers 26 September 2025 through 26 September 2026 exclusive;
the actual last M1 source epoch is 25 September 2026 20:57. Absolute broker clock
alignment and complete market-session coverage remain unverified.

## Actual result

| Partition | Selected setups | Valid 15-minute targets | Positive | Nonpositive | Both tick legs resolved |
|---|---:|---:|---:|---:|---:|
| Training | 1,605 | 1,577 | 763 | 814 | 0 |
| Validation | 544 | 532 | 250 | 282 | 11 |
| Historical evaluation | 549 | 545 | 252 | 293 | 55 |
| Boundary-purged | 10 | 0 | 0 | 0 | 0 |

There are **2,654 usable 15-minute price targets**, 44 censored by missing minutes
and 10 boundary-purged setups. Positive means price moved in the setup direction
after 15 minutes. It does not mean a profitable trade. No flat targets occurred
in this artifact. Labels at 5 and 60 minutes are also stored.

The calendar split is 60/20/20. Admission includes recursive feature warmup and
the full reserved outcome horizon; later partitions have a 60-minute embargo.
This is exploratory historical evaluation, not a newly untouched final holdout.

Tick coverage is much narrower than M1 coverage. Only **66 setups have both legs
resolved**, and **21 have a usable gross comparison of closing the runner after
TP1 versus holding it**. There are no resolved tick pairs in the training period.
Therefore this artifact cannot support the planned trained TP1/TP2 exit selector
yet. Unknown paths are not losses; neither hypothetical fills nor gross movement
are net account profit. Every runner net label remains null.

Tick reconstruction uses bid/ask, one-second entry/reactive latency and adverse
0.10 price-unit slippage. It preserves resolved legs before later gaps and gives
server exits priority over delayed reactive closes. Missing entry/horizon quotes,
gaps over five seconds, invalid prices and ambiguous ordering censor outcomes.
Only sampled relative M1/tick alignment is established. Broker acceptance,
commission, margin, volume constraints and actual fills are not certified here.

## Files and functions

- `docs/p2_market_outcomes_protocol.json`: fixed setup, labels, split, censoring
  and bounded next experiment definitions; separate from old closed protocols.
- `src/trading_app/p2/market_outcomes.py`: `select_setups` selects before outcomes;
  `partition` purges chronology crossings; `price_labels` checks every intervening
  minute; `tick_path` reconstructs leg and runner paths; `TickStore` hashes and
  loads bounded quote windows; `build` binds inputs and saves outputs; `render`
  displays results and limitations.
- `src/trading_app/services/p2_market_outcomes.py`: offline CLI and safe diagnostics.
- `tests/test_p2_market_outcomes.py`: 16 new chronology, selection and path tests.
- Ignored `data/p2/reports/market_outcomes/`: `episodes.jsonl`, `binding.json`,
  `report.json`, `index.html` and `inspection.json`. The 2,708-row JSONL is
  2,378,678 bytes. Runtime data is not committed.

## Verification actually completed

```powershell
.\venv\Scripts\python.exe -m unittest discover -s tests -p 'test_p2_market*.py' -q
.\venv\Scripts\python.exe -m trading_app.services.p2_market_outcomes
.\venv\Scripts\python.exe data\p2\inspect_market_outcomes.py
```

**46 tests passed** (16 new plus 30 existing market tests). Coverage includes
SL before either TP, TP1 followed by SL, missing quotes, gaps after TP1, delayed
close versus server exit, BUY/SELL executable sides, split boundaries and
future-mutation invariance of setup selection. The broader trading/P1 suites were
not rerun for this isolated research component.

The real offline build succeeded: `EXPLORATORY_LABELED_DATASET_BUILT`.
281 required tick pages were hash-verified. A separate saved-data inspection
checked all feature rows and reserved/split intervals, independently recomputed
7,895 price labels, and checked 40 tick-leg calculations from source quotes.
`inspection.json` says `SAVED_DATA_RECHECKED`. This verifies software arithmetic
and chronology checks, not profitability or predictive value. No training fits,
orders, live connections or controller start/stop occurred. The report was queued
for opening; no rendered browser inspection is claimed.

## Owner commands

Open this repository in VS Code and select `venv\Scripts\python.exe`.
No dependency installation or `.env` edit is needed. Both ICMarkets and commented
Exness example configuration remain unchanged. The build/tests above are already
run; you do not need to repeat them. To view the new report:

```powershell
Start-Process '.\data\p2\reports\market_outcomes\index.html'
```

An optional repeat uses `python -m trading_app.services.p2_market_outcomes` after
activation. Do not redownload bars or regenerate upstream feature artifacts just
to view this report. A binding/hash mismatch means a source/protocol changed;
do not delete the binding to bypass it. Missing inputs require the existing saved
source artifacts. Invalid schema/broker or timestamp mismatch blocks the build.
Those failures are not evidence against the strategy.

Normal demo operation is separate and unchanged. Start only one controller, with
MT5 connected, if it is not already running:

```powershell
.\venv\Scripts\Activate.ps1
python -m trading_app.services.p2_demo_run run --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"
```

Use a second activated terminal for status and optional report refresh:

```powershell
python -m trading_app.services.p2_demo_run status
python -m trading_app.services.p2_exit_comparison
Start-Process '.\data\p2\reports\exit_comparison\index.html'
python -m trading_app.services.p2_account_report
Start-Process '.\data\p2\reports\account\index.html'
```

Stop only when intended: Ctrl+C in the controller terminal, or
`python -m trading_app.services.p2_demo_run stop` in the second terminal.
Stopping does not close positions or cancel pending orders. See
[the operator guide](p2_demo_operator_guide.md) for existing recovery instructions.
No demo process state was checked or changed by this dataset build.

## Phases and next implementation

| Phase/subphase | Completed and remaining |
|---|---|
| 1.1 pending replay / 1.2 native pending lifecycle | Implemented |
| 2.1 monitoring / 2.2 reports and acceptance | Implemented; prospective demo evidence and existing 10-market-date/10-complete-pair review remain; no acceptance PASS claimed |
| 3.1 sources and chronology | Year-span bars and sampled relative alignment available; full clock/session coverage and executable-cost evidence remain limited |
| 3.2 causal dataset | This turn completes independent setup/price labels, chronological partitions and supported tick-path component; net runner training dataset remains unavailable |
| 4.1 candidates / 4.2 evaluation | Next: bounded exploratory 15-minute price-continuation experiment; no fits this turn |
| 5.1 recommendations / 5.2 ML shadow | Not started; conditional fixed 10-market-day observation |
| 6.1 approved model policy / 6.2 demo validation | Not started; conditional approved 10-day exercise |
| 7.1 Linux/MT5 feasibility / 7.2 hosting and recovery | Not started; independent of ML success after operational acceptance |
| 8.1 user isolation / 8.2 accounting / 8.3 isolation tests | Not started |
| 9.1 live release / 9.2 bounded deployment | Not approved or started |

**Next implementation is Phase 4.1/4.2:** train the protocol's bounded two-family
price-continuation candidates, choose using validation only and report historical
evaluation against simple baselines. The protocol budgets six candidate fits
across two families plus one selected refit, with an absolute cap of 12 fits. Do not
keep searching if this finite attempt fails. Audit actual labels/features before
fitting, and report whether predictive value exists; a price classifier alone
cannot authorize trading or claim net profitability.

The primary question is deliberately separate from deciding when to abandon TP2.
That latter question needs more suitable tick/forward evidence and cost labels;
it is not solved by the larger count of M1 targets. Monday's existing VIP TP1/TP2
demo and TP1-only observer continue independently. No Telegram-derived training
join or automatic P1 join was added. Old closed experiments remain closed.

P1's latest M1/tick outcome components and recorded **Phase 1.4 assembly/context/
whole-episode chronological admission** next step are preserved. No P1 source,
dataset, sealed outcomes or runtime settings were changed.
