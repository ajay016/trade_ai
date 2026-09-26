# Additional market data and P1 indicator findings — 27 September 2026

## Exness year-span M1 acquisition succeeded — 27 September 2026

After owner restored MT5, actually ran the read-only market-bar collector with
--retry-failed. Saved353,448 M1 bars /6,921,694bytes. API epoch timestamps interpreted
as UTC span2025-09-26 00:00 to2026-09-25 20:57; broker clock alignment remains
unverified.312 distinct source dates, not certified market sessions. Reopened
bars.npz, verified SHA256 and reproduced manifest quality:0 invalid OHLC rows,
0 duplicate/regressing timestamps,0 outside request,274 gaps over1minute.
Gaps may include closures; no completeness claim. Inspection saved beside manifest.

Files: `data/p2/market/exness_m1_extension_v1/{bars.npz,manifest.json,inspection.json}`.
No new tests/code this turn; prior7 collector tests passed. No orders/models,
controller start/stop, .env or P1 changes. Data stays ignored, not pushed.
Do not rerun collection: existing successful archive is protected. Command actually
run: `python -m trading_app.services.p2_market_bar_extension --retry-failed --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"`.

This extends independent market-feature history; it does not supply old VIP
signals or tick-level exit ordering. Earlier CLOSED_NOT_READY referred to older
known sources under the frozen experiment, not impossibility of more history.
Next Phase3: verify broker timestamp/session alignment and usable coverage, then
bind an explicitly revised exploratory feature protocol; do not relabel old
inspected periods untouched test or merge P1 sealed outcomes. Phase2 Monday demo
continues separately; no new training readiness/profitability conclusion.

## P1 question answered from code and recorded work

| Concept | What exists | What has not been established |
|---|---|---|
| EMA / SMA | Causal EMA20/60, SMA20/60 distances/slopes in `decision_episodes/chart_features.py`; EMA geometry also used in setup states | No evidence inspected here of a completed ML ablation proving their incremental predictive/trading benefit |
| RSI | RSI14, slope and confirmed-pivot divergence implemented and unit-tested | Feature construction is not predictive validation |
| MACD | Broad blueprint candidate; explicitly deferred by the refined graph-first plan | No MACD runtime implementation/evaluation found in the search |
| Options, gamma/GEX, options chains | No implementation or recorded evaluation found in searched P1 code/tests/plan/handoff | Not evaluated; cannot infer exposure from spot-price indicators |

The recorded 22 September P1 build processed 999,527 M1 bars into 199,353 chart
checkpoints; it explicitly states no training or profit evidence in that component.
References: `docs/p1_chart_component.md`, `docs/p1_delivery_roadmap.md`,
`src/trading_app/decision_episodes/specification.py`, `chart_features.py`,
`setup_states.py`, `tests/test_decision_episode_chart.py`. P1 has other historical
ML work; this is not a claim that P1 never trained anything. No P1 dataset, sealed
outcome or training job was opened/run here. P1's next step is preserved.

## Collection action taken

Owner authorized additional data acquisition for eventual ML. The old frozen
runner-exit/hold-replace experiments are unchanged; their old NOT_READY conclusions
are not erased. New data still needs a suitable independently versioned exploratory
protocol, chronology/cost checks and untouched prospective evaluation before use.

1. Checked Dukascopy's public historical-data sources and attempted one small
   hourly XAUUSD request. The endpoint returned HTTP429. No aggressive retries or
   paid requester-pays access were used; no file was saved from that probe.
2. Implemented a bounded independent Exness M1 calendar collector and attempted
   it through the existing MT5 connection, then once outside the sandbox.
   Both attempts ended `P2_MT5_CONNECTION_FAILED`; no bars were downloaded.
   The owner has been asked to open/connect MT5. No credentials requested.

Sources checked:
- https://www.dukascopy.com/swiss/english/marketwatch/historical/
- https://www.dukascopy.com/wiki/en/development/data-export/

## Collector behavior

`src/trading_app/p2/market_bar_extension.py`:
- `collect()` freezes a 365-day request ending at the most recent UTC midnight,
  makes one history query, stores separate receipt times and compressed raw bars,
  records quality metadata and a file hash in ignored runtime storage.
- `summarize()` checks schema/row bound, OHLC validity, timestamps and range.
  Gaps are counts, not assumed missing trading minutes; market closures exist.
- At most527,040 returned rows; this service does not fit models, download Telegram
  messages, modify accounts or send orders. Historical clock alignment is marked
  unverified and retrieval time never impersonates original arrival.
- Existing saved datasets cannot be overwritten. `--retry-failed` explicitly
  retries a failure using the original dates and retains the previous failure.
- Errors use content-free diagnostics; outputs exclude account identifiers.

`src/trading_app/services/p2_market_bar_extension.py` adapts the existing guarded
Exness demo identity checks to `copy_rates_range(TIMEFRAME_M1)`. M1 data can support
market features, but cannot resolve intrabar SL-before-TP ordering and is not a
replacement for executable bid/ask tick replay. No claim of complete year coverage,
training eligibility, model readiness or a profitable strategy.

Saved manifest: `data/p2/market/exness_m1_extension_v1/manifest.json`.
Requested interval actually recorded: **2025-09-26 00:00 UTC to 2026-09-26 00:00 UTC
exclusive** (the machine was on September26 UTC / September27 Bangladesh).
Current state FAILED, original error preserved, zero new bars/fits/orders.

## Commands and tests

Open this repository in VS Code; select the existing `venv\Scripts\python.exe`.
No `.env`, broker-block, dependency or demo-setting changes required.

Already run: initial acquisition and one `--retry-failed` attempt, both failed
connection. Do not run a second demo controller for this task. After MT5 is
connected, retry the read-only acquisition with:

```powershell
.\venv\Scripts\Activate.ps1
python -m trading_app.services.p2_market_bar_extension --retry-failed --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"
```

Expected acquisition success: `SAVED_UNVALIDATED`, positive `quality.rows`, saved
`bars.npz` and `manifest.json`. This means data saved, not ML-ready. `NO_ROWS_RETURNED`
means unavailable history, not a complete dataset. `ALREADY_ATTEMPTED` protects
existing saved output; do not delete it to rerun. Connection/account mismatch
errors require the expected Exness demo connection; never bypass identity checks.

Tests actually run:

```powershell
python -m unittest discover -s tests -p 'test_p2_market_bar_extension.py' -q
```

Seven tests passed: persistence/provenance, original-window retry, no overwrite,
empty-versus-failed response, schema/quality counters and secret-safe failure.
No new native data outcome; full P1/P2 suites were not rerun for this isolated tool.

## Next

Immediate dependency: restore the local MT5 connection and retry the saved
calendar request. Inspect actual coverage before deciding whether more acquisition
is useful. This is Phase3 source acquisition for exploratory research, not Phase4
training or a trading policy change. Monday's existing Phase2 demo remains separate.
No paid options dataset, options/GEX implementation, Telegram training join or
silent P1 reuse was introduced.
