# P2 chronological batches and execution sensitivity

Latest 10 September: longer bounded history and explicit entry-policy comparison
are implemented. See [p2_extended_history.md](p2_extended_history.md) for current
results, 251 tests and exact commands. `latest` now points to the five-hour child
20260910T103112Z-598a3155; prior shorter-window findings below are historical.

Implemented 10 September 2026. This extends the existing conditional historical
replay; it does not enable execution or train a model.

## What changed

- `services/p2_history.py`: `choose` accepts a bounded `skip_signals` offset.
  Selection still uses publication recency, before prices or outcomes. The hashed
  manifest saves the offset, and resume/inspect use that saved value. Old manifests
  default to zero. Each run remains bounded to five signals and 250,000 raw rows.
  Batches are disjoint only within the same unchanged retained source snapshot;
  after new messages/retention changes, inspect the selection again. Do not sum
  overlapping batches or scenario rows as independent signals.
- `services/p2_sensitivity.py`: `grid_choices` validates explicit comma-separated
  latency/slippage/cost inputs, removes numeric duplicates and limits the full
  comparison to 24 scenarios including spread variants. `unknown` keeps net
  results null; zero is a distinct declared assumption. `main` runs the offline
  comparison and suppresses private exception details.
- `services/p2_historical_replay.py`: `calculate` respects the saved batch offset
  and reuses verified quote reads across scenarios. `run` saves all scenarios,
  rereads source pages in a fresh verification pass and checks saved results.
  The replay engine also exposes entry-policy/candidate diagnostics (version
  1.0.1), without changing fills. It does not rank scenarios, choose the most profitable assumptions, or change
  the provider-only baseline. Existing single-scenario commands still work.
- `tests/test_p2_sensitivity.py`: eight tests cover numeric de-duplication, bounds,
  disjoint selection, resume, correct older-signal replay, hypothetical fee math,
  unknown fees, persistence/repeat/privacy, shared reads, private errors and
  exact-price slippage diagnostics.

Detailed results remain inside the source-invalidated private journal at
`lifecycle.historical_replay`. This is the latest replay projection, not an append-only
registry of experiments. A later replay can replace it. Aggregate report snapshots
are ignored local files, carry run/timestamp provenance, and are not automatically
current after source changes. Rerun to verify; source deletion invalidates the
private linked projection. No detached message-body or signal-identifier export.

## Actual execution and findings

Automated tests: 241 P2 tests passed in 7.687 seconds, including eight new tests.
The full suite was rerun after adding the entry-diagnostic regression test.

Actual runs and saved-file inspection:

- Existing three-signal run 20260909T184135Z-4853b8cf: 16 declared scenarios.
  At zero extra slippage, both 1/5-second delays and both spread variants retain
  two completed TP1/TP2 paths and one no-entry case. Gross sum 9.0 price units;
  hypothetical 0.10 fee gives 8.80 net price units across those two completed cases.
  Unknown fees keep net null. At 0.10 extra slippage there are no accepted entries.
- New run 20260910T090820Z-4beb0519: next five signals, skip=3, same retained
  30-signal universe. Download completed after the owner opened MT5: 175 pages,
  77,146 raw rows, 77,143 distinct per-window quotes; 459 differing same-timestamp
  transitions retained. All five have descriptive pre-signal context (UP).
- New batch: eight archive scenarios. Zero-slippage variants show four entries
  still open after 30 minutes and one no-entry case; no observed allocation exits.
  At 0.10 slippage, four candidate entries are rejected by the exact-price rule,
  and the fifth has no entry quote. All net totals remain null, including scenarios
  with hypothetical fees, because no full signal path completed.
- All eight selected signals have zero-width provider entry prices. The existing
  policy requires both the quote and slipped fill inside that provider price.
  Positive adverse slippage therefore cannot pass. New diagnostics expose candidate
  quote presence and slippage rejection; the policy was not silently loosened.
- Retained linked TP1/TP2 claims on four new signals were posted approximately
  155.10, 243.80, 38.12 and 42.83 minutes after publication. All are beyond the
  30-minute price window. Claims are not verified hit times or price evidence.
  The fifth has no linked claim. This motivates broader temporal coverage.
- Reopened the actual saved journal/aggregate: scenario summaries and current
  source fingerprint match, eight scenarios each contain the same five records,
  and batches are disjoint. The service independently reread/recomputed saved
  pages. Final capture status STOPPED; terminal client closed; no orders/ML.

Conclusion: software comparison and bounded selection work. Neither these
unresolved paths nor the slippage entry restriction establish provider failure.
The sample has eight distinct signals across both runs, not 88 independent trades.
Its coverage and entry assumptions are still inadequate for profitability claims.
The latest sensitivity report contains the new batch; the earlier comparison is
superseded as a latest projection, with its aggregate findings recorded here.

The grid uses 1 and 5 seconds of delay, 0 and 0.10 additional adverse price units
per fill, unknown and hypothetical 0.10 round-trip fee per unit exposure, and both
archive and reference-spread scenarios. These are declared sensitivity probes,
not recommended or measured settings. The reference spread difference was measured
in one later minute; extrapolating it to earlier signals remains an assumption.

Price units are the units of the XAUUSD quote. Fee here is per unit exposure for
the entire round trip, not a per-lot USD commission. Each of the two allocations
has weight 0.5; the weighted fee for one completed signal is therefore one such
round-trip fee. No USD conversion, sizing, account return or verified commission
is inferred. Completed-case totals exclude unresolved cases and are not a full
portfolio result. Repeated scenarios do not expand the independent sample.

## Run locally

Open this repository in VS Code, select `venv\Scripts\python.exe`, and activate:

```powershell
.\venv\Scripts\Activate.ps1
```

No installation, dependency or `.env` changes are required. `.env.example` retains
both the ICMarkets and commented Exness blocks. No guessed fee or risk keys added.

**Agent already ran these tests and the offline comparison; no need to repeat:**

```powershell
python -m unittest discover -s tests -p "test_p2*.py"
python -m trading_app.services.p2_sensitivity --provider fxtradingvision --run-id 20260910T090820Z-4beb0519 --spread-scenario archive --latencies "1,5" --slippages "0,0.1" --costs "unknown,0.1"
```

Tests verify software behavior, not strategy profitability. Successful comparison
prints `P2_SENSITIVITY_OK` and `saved_replay_verified: true`. It needs no terminal
connection and uses the explicit completed five-signal run. The earlier three-signal
comparison was also run with its own explicit run ID and `--spread-scenario both`. To inspect its aggregate results:

```powershell
Get-Content .\data\p2\reports\sensitivity_summary.json
```

**Agent already completed this download after you opened MT5; no need to run it
again.** This was the successful resume command:

```powershell
python -m trading_app.services.p2_history collect --provider fxtradingvision --run-id 20260910T090820Z-4beb0519 --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe" --expected-server ICMarketsSC-Demo
```

The manifest already contains five signals, skip=3, 300 seconds before and 1800
seconds after publication, and the explicit ICMarkets source-clock convention.
Resume reuses any completed pages. Expected success: `P2_HISTORY_REVIEW_OK` with
`saved_review_verified: true`. The following comparison was also **already run** successfully:

```powershell
python -m trading_app.services.p2_sensitivity --provider fxtradingvision --run-id 20260910T090820Z-4beb0519 --spread-scenario archive --latencies "1,5" --slippages "0,0.1" --costs "unknown,0.1"
```

That new batch has no live-reference binding yet, so the command uses archive.
For future batches only, use `p2_history collect --signals 5 --skip-signals 8`
with the terminal/server/clock/window flags from `p2_history.md`; first confirm the
source snapshot is unchanged. Collection without `--run-id` creates a new run.

Run one P2 writer at a time: recording, parsing, lifecycle, history, context and
replay can conflict on locks. Status/report reads and fake tests are safe beside
a writer. Do not delete an active lock. All collection is foreground only.
Existing Telegram/live-quote commands: [p2_recorder.md](p2_recorder.md),
[p2_quote_capture.md](p2_quote_capture.md). Single managed replay:
[p2_historical_replay.md](p2_historical_replay.md).

## Failures, limits and next step

- `P2_SENSITIVITY_GRID_LIMIT`: reduce the full combination count to at most 24.
- `P2_HISTORY_OFFSET_INVALID`: use an integer from 0 through 10000.
- `P2_HISTORY_NO_PARSED_SIGNALS`: the selected offset has no recognized signals.
- `P2_MT5_CONNECTION_FAILED`: Python could not initialize the terminal; finish its
  startup/login locally, verify the terminal path, then resume the existing run.
- `P2_HISTORY_INCOMPLETE_RESUME_REQUIRED`: finish that history run before replay.
- `P2_HISTORY_SOURCE_CHANGED`: retained messages/revisions changed; the old source
  binding no longer applies. Do not bypass the check or restore deleted messages.
- `P2_ALREADY_RUNNING`: finish/stop the other writer first.
- Reference-required errors: bind valid reference evidence or explicitly run archive.

No entry, incomplete paths, quote ambiguity and actual simulated stop exits remain
separate outcomes. Missing data is neither a loss nor proof of success. The code
cannot establish original receipts or missing edits, measured latency/slippage/
commission, historical broker acceptance/stop/freeze/margin/lot constraints, full
portfolio risk or profitability. No new orders, ML, P1 joins or background service.

Next: extend historical coverage in bounded resumable chunks beyond these later
claim times (without selecting only claimed winners), and explicitly model the
meaning of a single-price entry before interpreting slippage sensitivity. Obtain
account-specific cost evidence, then add broker mechanics and combined-risk/lot
constraints before any approved demo execution. P1 next stays LOCK_DECISION_EPISODE_DEVELOPMENT_BUILD_PROTOCOL.
