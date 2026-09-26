# Independent market features and relative timestamp alignment — 27 September 2026

## Outcome

Phase3.1/3.2 now has an actual causal market-feature archive built from the newly
collected year-span Exness M1 source, rather than another readiness-only report.
**353,448 rows, 15 features; 337,731 rows have all features available.**
There were274 history resets at source gaps; missing values stay NaN.
These are overlapping market snapshots, not353,448 independent trades or labels.

The fixed sample of8 tick pages (first/last eligible page per request month) yielded
**2,247 comparable minutes on8 dates across June–September2026. All four BID OHLC
values matched for every compared minute at zero-minute relative offset**, within
1.5 saved points. Other tested offsets did not match. This supports relative
bar/tick agreement on the sampled dates only. It does not certify absolute UTC,
the earlier nine months/DST, live receipt times or full session-calendar coverage.

No new historical trading outcome, model fit, orders, MT5/Telegram connection,
controller restart, P1 data use or settings change occurred. The previous closed
ML experiments remain unchanged; this is a new independent feature-preparation
protocol, not a reopened or automatically promoted runner-exit model.

## What was built and why

- `docs/p2_market_features_protocol.json`: fixed definitions and calendar-based
  alignment sampling, with no model training, provider join or orders enabled.
- `src/trading_app/p2/market_features.py`: `compute_features()` implements SMA/EMA20
  and60 distances/slopes, ATR14, Wilder RSI14/slope, one/five-minute returns and
  candle body/range scaled by ATR. EMA is SMA-seeded; histories reset at any gap.
  Values use completed bars only, without whole-dataset normalization.
- `tick_minutes()` reconstructs BID OHLC, excluding page edges, invalid/crossed
  ticks and ambiguous duplicate boundary prices. `alignment()` compares prescribed
  offsets from -180 through180minutes in30minute steps. Admission requires1000
  comparisons/3dates,95% match,20 percentage-point lead and95% per sampled month.
- `build()` verifies source hashes and source identity, freezes source/protocol
  binding, writes compressed features/JSON and a readable report. `render()`
  explains coverage, missingness and limits. Source files are not rewritten.
- `src/trading_app/services/p2_market_features.py`: one offline CLI using existing
  diagnostics. `tests/test_p2_market_features.py`:13 new tests.

Saved output, all ignored by Git:
`data/p2/reports/market_features/features.npz`, `binding.json`, `report.json`,
`index.html`. The feature archive is approximately40.95MB. It includes raw source
open epochs and reconstructed candle-close epochs (+60seconds), not invented
original local receipt times. Actual source retrieval time stays in report metadata.

## Verification actually performed

```powershell
python -m unittest discover -s tests -p 'test_p2_market*.py' -q
python -m trading_app.services.p2_market_features
```

**30 tests passed**:13 new feature/alignment tests plus existing market/collection
tests. Checks cover known indicator arithmetic, warm-up, gap resets, flat prices,
prefix invariance/future mutation, duplicate tick ambiguity, shifted clocks,
insufficient samples, archive hashes, wrong broker and report escaping.
Full trading suite was not rerun: no trading module was changed.

Actual build run and saved artifacts inspected: feature hash verified after
reopening; shape353448x15, no infinities, RSI within0–100, +60second reconstructed
availability verified. Independently recomputed the first300 rows and matched
the saved values exactly (including missingness). Build rerun after final guards
reproduced row counts and alignment. Browser tab opening requested; no visual
browser inspection claimed. Tests do not establish predictive or trading success.

## Commands for the owner

In VS Code select the repository's `venv\Scripts\python.exe`. No install, `.env`
edits or new dependencies; ICMarkets and commented Exness blocks unchanged.

```powershell
.\venv\Scripts\Activate.ps1
# Already run by Codex; optional deterministic offline rebuild.
python -m trading_app.services.p2_market_features
Start-Process '.\data\p2\reports\market_features\index.html'
```

Expected: `EXPLORATORY_FEATURES_BUILT_NOT_TRAINING_READY`,353448rows,337731complete
rows and `SAMPLED_RELATIVE_ALIGNMENT`. No MT5 connection is needed for this command.
Do not rerun the bar download. Binding/hash mismatch means the inputs changed;
do not delete the binding to evade it. Invalid bars/schema or broker mismatch
blocks this build. Insufficient alignment evidence is UNRESOLVED; it does not
authorize a clock conversion. Failures retain content-free diagnostics.

Normal demo start (not run this task; one instance only, MT5 connected):

```powershell
python -m trading_app.services.p2_demo_run run --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"
```

In a second activated terminal, inspect status and optionally refresh/open reports:

```powershell
python -m trading_app.services.p2_demo_run status
python -m trading_app.services.p2_exit_comparison
Start-Process '.\data\p2\reports\exit_comparison\index.html'
python -m trading_app.services.p2_account_report
Start-Process '.\data\p2\reports\account\index.html'
```

The controller refreshes reports automatically. To stop when intended, Ctrl+C in
its terminal or `python -m trading_app.services.p2_demo_run stop` in the second.
This does not close positions/cancel pending orders. Existing recovery instructions:
[p2_demo_operator_guide.md](p2_demo_operator_guide.md).

## Plan status and next implementation

| Phase/subphase | Done and remaining |
|---|---|
| 1.1 pending replay /1.2 native lifecycle | Implemented |
| 2.1 monitoring /2.2 reports/acceptance | Implemented; actual Monday observations and existing10 market-date/10 complete-pair review remain, no PASS |
| 3.1 source/chronology | New year-span bars saved; integrity and sampled relative alignment measured; full-year clock/session coverage, costs and source eligibility remain unverified |
| 3.2 causal dataset preparation | This turn builds market inputs. Actual independent setup/decision episodes, labels, chronology splits and dataset audit remain |
| 4.1 candidates /4.2 evaluation | Not started; zero fits; bounded two-family budget remains |
| 5.1 recommendations /5.2 ML shadow | Not started; conditional10 market days |
| 6.1 approved ML policy /6.2 demo validation | Not started; conditional approved10-day exercise |
| 7.1 Linux/MT5 feasibility /7.2 hosting/recovery | Not started; independent of ML success after operational acceptance |
| 8.1 isolation /8.2 accounting /8.3 isolation tests | Not started |
| 9.1 live release /9.2 bounded deployment | Not approved/started |

**Next research implementation is Phase3.2 independent setup-and-outcome dataset**
under an explicitly versioned exploratory protocol: bind a broker-only setup,
generate candidate episodes, and label paths only where required tick chronology
exists. Earlier M1-only periods can describe inputs, not settle intrabar SL/TP
ordering. Do not invent exit labels, automatically join VIP/P1, or claim the old
inspected sample is untouched. Feature construction alone is not READY to train.
Monday's Phase2 TP1/TP2 demo and TP1-only observer proceed independently. P1 and
its recorded next step remain unchanged.
