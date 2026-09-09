# P2 offline bid/ask replay

10 September: [p2_historical_replay.md](p2_historical_replay.md) adds a separate
conditional historical two-allocation replay with retained source-time updates,
explicit spread/latency/slippage/optional per-unit fees and timestamp alternatives.
233 tests pass. History inspect preserves it only when its base review is identical.
No historical receipts are relabelled live; no account P&L/execution is approved.
Stop other P2 writers before running it. Exact latest results are in p2_handoff.md.

10 September update: [p2_history.md](p2_history.md) now provides bounded broker
history collection/resume and offline context/initial-level review. Three real
historical signal windows were inspected; 210 P2 tests pass. Historical and live
spread differ in an exact-time reference comparison, so no executable profitability
is inferred. History remains distinct from live-capture quotes; same batch receipt
times are real, not modified for the live replay schema. Stop other P2 writers
before running history commands; later projection rebuilds may replace its cache.

10 September: [p2_context.md](p2_context.md) adds an offline pre-signal descriptive
report using verified captures, with separate linked TP1/TP2 claims and explicit
unknown coverage. It holds both writer locks; stop recording/replay writers first.
Context preserves a matching existing shadow replay; running lifecycle/replay
later may replace context, which can be rebuilt. 190 P2 tests passed; no provider
P&L measured and no new live collection in that implementation turn.

Latest 9 September addition: [p2_quote_capture.md](p2_quote_capture.md) provides a
bounded paired Telegram/ICMarkets read-only capture command. Clean real quotes are
now saved, but cost/scenario settings and new-signal overlap remain pending; no
provider performance measured. 171 P2 tests passed. Stop paired collection before
running parser/lifecycle/replay writers; status is safe concurrently. The offline
replay itself remains offline. See the latest p2_handoff.md for exact evidence.

Implemented 9 September 2026: `p2-bid-ask-receipt-replay-1.0.0`.
This is the first working price-simulation slice of BUILD_P2_BID_ASK_SHADOW_REPLAY.
It is not a continuously running shadow service or a completed broker validation gate.

## Outcome and practical purpose

P2 can now take parsed signals, their receipt-linked updates, normalized bid/ask
quotes and explicit scenario assumptions, and produce explained simulated entries,
two allocation exits, costs, rejections and incomplete outcomes. It cannot connect
to MT5, place orders or measure the provider's performance without suitable inputs.
The command without price files audits the saved signals and identifies exclusions.

Agent ran the existing venv's full P2 suite: **151 tests passed** (41 new replay
tests). Agent ran the synthetic selftest, real saved-data audit and repeat audit,
and inspected their actual saved reports and journal projection. No P1 tests,
research prices or sealed outcomes were opened. No new Telegram/MT5 connection.

Synthetic result: one BUY, two equal 0.01-lot allocations, invented 100-unit
contract, entry ask 3001 plus 0.1 adverse slippage = 3001.1. TP1 market-on-touch
exit is capped at 3010 minus 0.1 = 3009.9; TP2 is 3019.9. Gross allocation results
are 8.80 and 18.80 USD. Invented commission is 3.5 USD/lot/side, so each allocation
pays 0.07 round trip. Net = **8.73 + 18.73 = 27.46 USD**. This is an accounting
fixture, not a broker quote, actual commission measurement or profitable strategy.
A separate test moves the surviving stop to 3001.1 and gets **-0.17 USD** on that
allocation after slippage/commission. Moving to entry is not cost-free breakeven.

Real saved-data result: **200 retained historical revisions, 12 parsed signals,
12 EXCLUDED / HISTORICAL_BACKFILL_NOT_FRESH, zero supplied quotes, zero completed
simulations, P&L null**. Null means not measured, not zero profit. Existing 9 linked
updates remain in the lifecycle. First pass wrote a projection; identical repeat
did not. Source hashes, 200 event references and 12 signal links verified on disk;
the stored replay was also independently recomputed and compared. No conclusion
about provider accuracy, win rate or profitability is supported.

## Implemented behavior

- Buy uses ask entry/bid exit; sell uses bid entry/ask exit. Both the quoted and
  slipped entry must be inside the explicit provider price/range. No chasing.
  A single entry price requires an exact qualifying fill; no tolerance is invented.
- Two equal, explicitly configured allocations use TP1 and TP2 and provider SL.
  After price-proven TP1, request the survivor's stop at its simulated fill entry.
  TP3+ are retained in parsing but not allocated in this reference policy.
- Stop gaps fill at the adverse executable quote, not the old stop. Target fills
  use a conservative market-on-touch model capped against favorable improvement,
  then adverse slippage. This does not simulate exchange/broker limit queue fills.
- Provider TP messages remain claims. Explicit linked CLOSE/SL/entry-stop requests
  are processed after declared latency at a subsequent qualifying quote. CANCEL
  cancels an unfilled candidate; it does not mean close an already filled trade.
- Quotes precede instructions at identical receipt times. Existing protective
  barriers run before changes on each quote. Stop amendments require a subsequent
  quote, valid stop/freeze distances and no injected rejection; the old stop stays
  active on rejection. Amendments never widen risk. No automatic retry is invented.
- Source terms come from each available revision, not the lifecycle's final state.
  Source/unsupported update revisions during a trade censor its outcome for review;
  they do not rewrite earlier fills. Future edits cannot change a completed result.
- Backfill and initial edited snapshots cannot become new candidates. Live capture
  is still timeliness-unverified: publication age, actual receipt and configured
  latency constrain a simulation, without declaring it execution-eligible.
- Initial volume min/max/step, stop/target distances, spread, explicit expiry,
  signal age, quote age and gaps, scenario validity and combined modeled risk are
  checked. Combined risk sums both allocations plus modeled costs and reserves
  conservative initial risk across overlapping/uncertain signals in this run.
  It is not a multi-provider/account portfolio or margin gate.
- Closed sessions, stale/backfilled quotes, gaps, exit rejection, unknown revisions,
  an open allocation at end of data, and UTC date crossing leave outcomes unknown.
  The first version censors overnight rather than assuming free financing.
- Every outcome has reasons. Completed-simulation net excludes incomplete trades;
  incomplete counts remain visible. It is not an account equity/profitability metric.

## Files and functions

| File | Purpose |
| --- | --- |
| `src/trading_app/p2/shadow/inputs.py` | `Assumptions` and `Quote` validate explicit scenario inputs; `load_inputs` bounds file size/rows; `timestamp` normalizes aware UTC; `validate_quotes` refuses crossed, duplicate or regressing timestamps; `fingerprint` identifies exact quote payloads. |
| `src/trading_app/p2/shadow/replay.py` | `replay` combines receipt events and quotes, simulates the two allocations, explains rejections/censoring and calculates Decimal costs; `summarize` emits content-free aggregate evidence. No client/API or execution functions. |
| `src/trading_app/p2/shadow/synthetic.py` | Invented messages, quote path and explicit non-production costs for repeatable tests. |
| `src/trading_app/services/p2_shadow_replay.py` | `run`/`main` acquire the existing writer lock, enforce retention, refresh parsing/lifecycle, replay, persist, reopen/recompute, and write an aggregate report. `market_path` restricts inputs to the local P2 market folder. |
| `src/trading_app/services/p2_shadow_selftest.py` | `run_selftest` reconciles the invented calculation, disk persistence, repeat behavior and purge invalidation; writes an inspectable invented report. |
| `tests/test_p2_shadow_replay.py` | 41 tests cover accounting, BUY/SELL sides, latency/ties/leakage, claims and updates, gaps/freshness, costs, rejects/freeze, risk, privacy, restart failures, input validation and CLI. |

Private per-signal results live in `lifecycle.shadow_replay` inside the existing
ignored `data/p2/raw/journal.jsonl`. The existing journal's whole-projection
invalidation/compaction removes these derived prices on source/parse change,
deletion, redaction, expiry or provider purge. No separate private trade export
was created. A normal p2_lifecycle rebuild replaces this cached replay; rerunning
p2_shadow_replay reconstructs it. Quote files are independent broker data.

`data/p2/reports/shadow_replay_summary.json` contains real aggregate counts only.
`data/p2/reports/shadow_selftest.json` includes full invented prices/states/audit.
Reports are historical, timestamped or explicitly synthetic evidence, not live
status. Privacy compaction does not erase backups or forensic filesystem remnants.

## Commands to run now

Open this same repository in VS Code. Use **Python: Select Interpreter** and select
`venv\Scripts\python.exe`. In its PowerShell terminal:

```powershell
.\venv\Scripts\Activate.ps1
```

No install, new environment or .env edit is needed. `.env.example` is unchanged;
active ICMarkets and commented Exness variables are preserved. Actual replay
assumptions use a separate explicit JSON input rather than undocumented env keys.

**Already run by the agent; you do not need to repeat these now:**

```powershell
python -m unittest discover -s tests -p "test_p2_*.py" -q
python -m trading_app.services.p2_shadow_selftest
python -m trading_app.services.p2_shadow_replay --provider fxtradingvision
```

The first checks all 151 P2 tests, using fakes/invented inputs. The second should
print P2_SHADOW_SYNTHETIC_OK and net 27.460 under invented assumptions. The third
should print P2_SHADOW_REPLAY_OK, saved_replay_verified=true and the real exclusions
above. It automatically refreshes parsing/lifecycle; no need to run those first.
Repeat writes zero until inputs change. Retention can change counts on later dates.

**Optional inspection; the agent has already read these saved files:**

```powershell
Get-Content .\data\p2\reports\shadow_replay_summary.json
Get-Content .\data\p2\reports\shadow_selftest.json
python -m trading_app.services.p2_recorder status
```

**Optional future Telegram collection; choose one command, then stop it before replay:**

```powershell
python -m trading_app.services.p2_recorder history --pages 1
python -m trading_app.services.p2_recorder record --history-pages 0 --seconds 60
python -m trading_app.services.p2_recorder record --history-pages 0
```

History retrieves another bounded older page and changes the history cursor; it
is not a status check. Record stays in the foreground until the duration ends or
Ctrl+C. Even history-pages 0 performs bounded recent-head recovery. None of these
collection commands was run in this implementation. No collector is left active.
After it stops, run the shadow replay command again to inspect the retained data.
Collecting Telegram alone does not create bid/ask evidence.

Authentication, recorder, parser, lifecycle, shadow replay and maintenance all
share `.secrets/p2/process.lock`. Overlapping writers fail with P2_ALREADY_RUNNING:
stop the earlier command with Ctrl+C, never delete its lock file. Status, tests
and report reads may run alongside recording. The test suites use temporary stores.
Setup/privacy commands remain documented in p2_recorder.md; do not purge providers
as a routine verification command. No login credentials should be pasted into chat.

## Normalized price input contract (implemented, future real input)

No matching real P2 price file or measured scenario was available in this task.
The following is a **future command**, not something needed or already run on the
owner's real data. The CLI file-loading path was exercised using temporary tests.
Do not fill the missing real evidence by relabeling synthetic quotes as broker data.

```powershell
python -m trading_app.services.p2_shadow_replay --provider fxtradingvision --quotes data/p2/market/quotes.jsonl --assumptions data/p2/market/replay_assumptions.json
```

Each quote is one JSON object per line, with exactly these required fields:
`event_at`, `received_at` (aware ISO timestamps), `bid`, `ask` (positive decimal
strings), `broker` = ICMarkets, `symbol` = XAUUSD, `provenance` = LIVE_CAPTURE or
HISTORICAL_BACKFILL, and boolean `tradable`, `reject_entry`, `reject_exit`,
`reject_modify`. Rejection fields are scenario fault inputs, not inferred actual
broker responses. The public CLI refuses SYNTHETIC inputs with real journal data.
Both event and receipt times must increase strictly. Tied timestamps need a future
sequence-aware importer; the current loader refuses to guess order. At most 100,000
quotes / 32 MB and a 16 KB scenario file are accepted. No OHLC-only substitution.

Scenario JSON requires every field below, without defaults or unknown keys:

| Fields | Meaning |
| --- | --- |
| `broker`, `symbol` | ICMarkets and XAUUSD; account/session identity remains local and is not inferred from the label. |
| `evidence` | UNVERIFIED_SCENARIO or MEASURED_LOCAL. The latter is a provenance assertion requiring external evidence, not automatic validation by this engine. |
| `valid_from`, `valid_until` | Aware ISO interval covering the scenario's applicability. |
| `contract_size` | Positive XAUUSD USD P&L multiplier per lot per one price unit; linear USD model only. |
| `lots_per_allocation`, `volume_min`, `volume_max`, `volume_step` | Positive broker/scenario lot quantities. Reject invalid steps; never round up or invent sizing. |
| `commission_per_lot_per_side` | Nonnegative USD commission, charged for both entry and exit on each completed allocation. |
| `adverse_slippage`, `stops_distance`, `freeze_distance` | Nonnegative absolute XAUUSD price units, not pips or MT5 point counts. |
| `max_spread` | Positive absolute price-unit entry limit. |
| `max_combined_risk_usd` | Positive scenario risk cap across the two allocations and overlapping retained open/uncertain simulations. |
| `max_signal_age_seconds` | Positive permitted publication-to-entry age; not an approved default timeout. |
| `max_quote_age_seconds`, `max_quote_gap_seconds` | Positive data-quality limits; a small gap still does not prove complete ticks. |
| `latency_seconds` | Nonnegative instruction/automatic-stop-request delay. Existing simulated SL/TP barriers are quote-triggered; actual broker latency is not measured. |

All numeric fields may be decimal strings. Actual cost/spec evidence and chosen
experimental risk/freshness settings remain to be supplied during paired data
collection; no current value is presumed approved for demo/live use.

## Failures, limitations and next step

- P2_ALREADY_RUNNING: another writer is active; stop it before replay.
- P2_NO_RECORDED_DATA / P2_UNKNOWN_PROVIDER: no retained journal/binding exists.
- P2_REPLAY_QUOTES_AND_ASSUMPTIONS_TOGETHER: supply both files or neither.
- P2_REPLAY_INPUT_SCHEMA / NUMBER_INVALID / TIMESTAMP_INVALID: invalid fields;
  timestamps need timezone and numeric values must be finite and valid.
- P2_REPLAY_QUOTE_ORDER / CROSSED_QUOTE: fix the importer/source evidence; do not
  silently sort ambiguous ticks or replace bid/ask with a candle close.
- P2_REPLAY_SAVED_VERIFICATION_FAILED / P2_JOURNAL_CORRUPT: stop and investigate
  local storage. Do not delete the journal or claim a successful replay.
- EXCLUDED or NOT_EVALUATED in a successful report is an explained data/scope
  outcome. OUTCOME_UNCERTAIN is not a win, loss, or a forced closing fill.

Not implemented: real P2 quote acquisition, continuous price shadow monitoring,
LIMIT/STOP pending-order semantics, depth/partial/requote matching, tick-size
rounding, margin/account/netting/hedging checks, daily loss controls, financing,
measured fill/commission calibration, historical publication-time counterfactuals,
statistical strategy/provider evaluation, ML, deployment or orders. Full broker
simulation/promotion gates remain unmet. Only the per-replay combined scenario
risk check exists; it does not authorize account exposure.

Next: **BUILD_P2_PAIRED_READ_ONLY_QUOTE_CAPTURE** and bind measured ICMarkets
symbol/cost evidence to a declared experimental scenario. Collect new Telegram
observations alongside quotes with real local receipt times, then run and inspect
the replay. This builds on the working engine without inventing old receipt times
or opening P1's sealed artifacts. P1 next remains
LOCK_DECISION_EPISODE_DEVELOPMENT_BUILD_PROTOCOL; no model is approved for trading.
