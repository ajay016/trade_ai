# Exness history access: Stage 1 closeout — 16 September 2026

Stage 1 connection and history-access feasibility are complete. The prior live
paired capture passed; the count-limited MT5 API now returned saved bid/ask ticks
at all three sampled historical dates. This does not claim a complete three-month
dataset or establish any new signal outcome. Stage 2 collects the fixed cohort
and compares original SL against SL moved after TP1; Stage 3 remains demo execution.

## Implemented and measured

`p2/shadow/exness_history.py` adds `read_batch()` (1–20,000 requested ticks, Exness
USD demo source, UTC, actual post-call receipt), `summarize()` (returned dates,
requested-minute counts and quality/ordering issues), and `write_batch()` /
`load_batch()` (hash-verified durable raw storage). Raw contradictory ticks are
preserved; no original receipt time or within-millisecond order is invented.

`services/p2_exness_check.py` now defaults to count requests of 1,000 ticks, accepts
`--history-days` (one to three unique values, 0–90) and an optional diagnostic
`--history-method range`. The existing 60-second worker deadline and cleanup stay.
Each successful batch is saved before requesting the next date, so a later timeout
does not erase earlier evidence. Files live under ignored
`data/p2/market/exness_probes/<UTC-id>/dXX.json`; report paths are relative to data/p2.
Dates sample noon UTC with weekends moved back to Friday. Count queries have no
promised end time: returned first/last timestamps determine observed coverage.

Official API reference: [MT5 copy_ticks_from](https://www.mql5.com/en/docs/python_metatrader5/mt5copyticksfrom_py).
The count-based query worked after earlier range requests timed out; cache/history
synchronization may also have changed. We have not isolated the original cause.

| Saved batch | Actual UTC interval | Ticks | Conflicting adjacent ticks sharing a millisecond |
| --- | --- | ---: | ---: |
| `20260916T161436Z-4443c59a/d01.json` | Sep 15, 12:00:00.116–12:05:39.766 | 1,000 | 1 |
| `20260916T161436Z-4443c59a/d30.json` | Aug 17, 12:00:00.003–12:05:16.425 | 1,000 | 5 |
| `20260916T161826Z-8a85ea56/d89.json` | Jun 19, 12:00:00.341–12:05:15.963 | 1,000 | 8 |

All dates above are 2026. All 3,000 raw ticks were reloaded and hashes verified.
The reviewed aggregate was saved/reopened as
`data/p2/reports/exness_history_availability.json`. Actual receipt dates are
September 16; all batches are HISTORICAL_BACKFILL. They are not fresh orders.
The oldest date timed out on the initial grouped request, then succeeded on one
bounded retry. These three short windows do not prove coverage between dates.
Conflicting timestamps must remain visible in Stage 2 chronology/uncertainty.

Tests: **406 P2 tests passed in 19.018 seconds**, including seven new history tests
for receipt chronology, storage/hash verification, later-date gaps, request bounds,
failed/oversized returns, conflicting quotes, and selected probe persistence.
The initial targeted invocation also discovered an imported test class twice;
that duplicate discovery was removed before the final suite. No ML, orders or P1
research ran. No new TP/SL comparison or profitability claim was produced.

## Commands and expected results

Open the repository in VS Code and select `venv\Scripts\python.exe`; activate below.
The history check and tests were ALREADY RUN. No need to repeat them now.
These are the exact reusable commands (each probe creates a new bounded run):

```powershell
.\venv\Scripts\Activate.ps1
python -m trading_app.services.p2_exness_check --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe" --broker-symbol XAUUSDm --history-method count --history-days 1 30 89
# Retry only a date that timed out, after terminal synchronization:
python -m trading_app.services.p2_exness_check --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe" --broker-symbol XAUUSDm --history-days 89
python -m unittest discover -s tests -p "test_p2*.py" -q
```

The first one-date discovery (`--history-days 1`) also ran successfully before
durable batch storage was added; those 1,000 preliminary rows are not counted in
the 3,000 saved rows above. Current quote status OK is separate from each history
probe's returned dates, counts and quality flags. P2_MT5_CHECK_TIMEOUT leaves
completed batch files intact. A later returned date is not requested-day coverage;
empty data is not proof that a channel/signal failed. Do not run a probe alongside
a recorder holding the quote lock. All processes from this task have stopped.

For live capture/status/readiness and account setup commands, use
[p2_exness_setup.md](p2_exness_setup.md). No `.env` edits or install are needed;
both ICMarkets and commented Exness blocks in `.env.example` remain intact.

## What is next

Stage 2 is next: freeze exact historical dates/selection (up to three months and
500 chronological signals), retrieve the accessible Telegram cohort and bounded
Exness signal windows, then run the one matched original-SL/moved-SL comparison.
The older `p2_history` command remains ICMarkets-only; this count-batch primitive
must be integrated before using it for Exness signal-window evaluation. Do not
pass Exness settings to that old command or reuse ICMarkets prices as Exness.
Stage 3 implements/tests demo orders and enables them only after the agreed gates
and exact-settings approval. No added ML, dashboard or VPS stage. P1 next stays
LOCK_DECISION_EPISODE_DEVELOPMENT_BUILD_PROTOCOL.

Owner now authorizes pushing implementation commits. The existing main branch was
45 commits ahead of origin/main, including older committed P1 history. A normal
push includes those ancestors; unrelated dirty/untracked P1 work remains local.
Only this turn's P2 additions to shared docs are staged separately from older
uncommitted changes. Runtime data and secrets are not staged or pushed.
