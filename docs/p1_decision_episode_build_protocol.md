# P1 decision-episode development-build protocol

Implemented and locked on 22 September 2026. This completes
`LOCK_DECISION_EPISODE_DEVELOPMENT_BUILD_PROTOCOL`.
Next: `BUILD_DECISION_EPISODE_DEVELOPMENT_DATASET`.

## What this accomplished

The last capacity audit established that enough ordered source data exists. This
step freezes how to turn it into graph observations and future-path answers.
It binds the exact source metadata, specifies causal features and setup states,
and records chronological development partitions before any new labels are read.
It is executable protocol construction/verification, not a dataset builder,
trained predictor or trading policy. No accuracy or profitability result exists
for this revised graph/setup experiment yet.

For example, a checkpoint may show two earlier resistance touches and a third
contact with an emerging rejection. The future builder records what was visible
then, including whether the setup was FORMING or TRIGGERED, and independent LONG
and SHORT context. Later prices are stored only in separate outcome tables.
It must not use later candles to call the third contact a confirmed turning point
at an earlier timestamp. These patterns are measurements to test, not automatic
SELL rules or proof that the market will reverse.

## Recorded artifact and input evidence

Protocol directory (ignored local data):

`data/research_protocols/xauusd/decision_episode_build/icmarkets-xauusd-decision-episode-build-v1-20260922-01`

Content SHA256:
`fd08cbd9ad53603fdbcf14869d65b864138a29131523be1aa779bb42d0c12489`.

Actual metadata inspected: the existing capacity audit's manifest, request and
report; its bound parent contract and manifest; the two dataset requests; 34 M1
and 64 tick chunk manifests. Their digests matched the audit. No bar/tick payloads,
labels, sealed outcomes, model artifacts, P2 runtime records or `.env` were opened.
Payload hashes were verified by the earlier audit, not reverified in this step;
the future builder must verify them again before decoding development prices.

The capacity report records 999,527 M1 timestamps, 197,006 M5 checkpoints,
15,946 hourly seeds and 16,959 tick-covered checkpoints over 33 complete months.
Tick coverage remains 8.608%; it does not magically cover the earlier history.

The protocol's parent is
`icmarkets-xauusd-decision-episode-contract-v1-20260810-01`; its evidence audit is
`icmarkets-xauusd-decision-episode-capacity-v1-20260810-02`.

## Frozen development behavior

- ICMarkets Standard XAUUSD saved research data only, independent of the currently
  logged-in Exness demo terminal. Zero separate Standard commission; recorded
  spread and declared slippage, with 1/1.5/2 cost comparisons later.
- One broad decision row at completed M5 checkpoints, independent LONG/SHORT
  views, hourly counterfactual position seeds and M1 supervision until stop or
  censoring. No mandatory H1/H4/D1 alignment or named-setup filter.
- Raw path/candle features; causal k=2/5 pivots and developing-turn measurements;
  repeated-level zones and separated touches; structural sequence; channels;
  ranges/breakout/retest; compact ATR/EMA/SMA/RSI/Bollinger/Donchian transforms;
  execution, session and missing-context information. Feature definitions live
  in `specification.py`, not hidden in this prose.
- Six setup families and explicit ABSENT/FORMING/TRIGGERED/FAILED/INVALIDATED/
  EXPIRED states with declared trigger, invalidation, expiry and causal timing.
  They describe candidates, not trade authorization or calibrated probabilities.
- Entry path horizons 2/5/10/15/30/60/240 minutes; supervision horizons through60m.
  Continuous1440m targets are excluded on the existing closure evidence. D1
  past context remains allowed; overnight targets need a future carry/swap design.
- Separate M1_PROXY and TICK_VERIFIED tables. Next eligible M1 open is explicitly
  a proxy, not a tick fill. Tick entry uses250ms declared latency and5s freshness/
  internal-gap rule. Missing paths and unresolved same-bar barrier ordering are
  censored. A provider/body/candle claim cannot replace quote evidence.
- Structure and volatility stop probes, diagnostic target zones and waited-entry
  probes; no hindsight-best action, compulsory small TP exit or post-stop recovery.
- Event checkpoints/context are deferred because no event source was bound in
  this capacity audit. Telegram-derived observations are excluded from P1 inputs.

The output contract defines separate monthly feature, setup, path, geometry,
wait and supervision tables plus folds, quality report and manifest. It requires
explicit identity, feature availability, source/fidelity, label_end and censor
fields. The builder still needs implementation and synthetic hand-calculation
tests before writing any actual development rows.

## Chronology

All source information must be before 3 July2026 UTC. Complete fold months are
October2023 through June2026. September2023 is potential warmup, not a complete
fit month; partial July is not a validation month. These are previously inspected
development periods, not a newly untouched TEST set.

There are20 expanding folds: initially12 FIT months, then1 CALIBRATION month,
then1 VALIDATION month; move forward one month. Preserve the parent's conservative
1440-minute purge/embargo despite reducing the longest target to240m, because
waited entries and supervision extend dependencies.

First fold's half-open decision intervals:

| Role | Start UTC | End UTC (exclusive) |
| --- | --- | --- |
| FIT | 2023-10-01 00:00 | 2024-09-30 00:00 |
| CALIBRATION | 2024-10-02 00:00 | 2024-10-31 00:00 |
| VALIDATION | 2024-11-02 00:00 | 2024-12-01 00:00 |

The last validation ends1 July2026 UTC. The future builder also checks each
label's end and whole-episode membership, not only decision timestamps. Scalers
and future model selection use FIT only; calibration uses its later window.
No TEST, holdout or prospective outcome is authorized by this protocol.

## Files and functions

| File under `src/trading_app/` | Responsibility |
| --- | --- |
| `decision_episodes/__init__.py` | Isolated stdlib-only P1 namespace. Avoids importing P2, broker code or older uncommitted P1 modules. |
| `decision_episodes/specification.py` | `builder_specification()` returns independent copies of frozen algorithms, output columns, costs, setup rules and quality requirements. |
| `decision_episodes/protocol.py` | `development_folds()` creates time intervals; `build_protocol()` binds inputs and hashes the contract; `validate_protocol()` rejects changed definitions/flags/folds even after rehashing. |
| `decision_episodes/artifacts.py` | `bind_capacity_evidence()` verifies metadata bindings; `write_protocol()` publishes a new artifact atomically; `load_protocol()` verifies only its own two files. |
| `services/lock_decision_episode_build_protocol.py` | `lock_build_protocol()` orchestrates the offline lock; `main()` provides lock/inspect commands. |

`tests/test_decision_episode_build_protocol.py` supplies16 synthetic tests. Existing
capacity and parent-contract code was read for compatibility but not changed or
silently added to this task's commit. No dependency installation was needed.

## Commands for the owner

Open the existing repository root in VS Code. Select `venv\Scripts\python.exe`.
Use a separate terminal from any running P2 demo process. No activation, `.env`
change, MT5 switch or P2 restart is required for these commands.

Run NOW only if you want to inspect the result (this step already ran successfully):

```powershell
.\venv\Scripts\python.exe -m trading_app.services.lock_decision_episode_build_protocol inspect --protocol "data\research_protocols\xauusd\decision_episode_build\icmarkets-xauusd-decision-episode-build-v1-20260922-01"
.\venv\Scripts\python.exe -m unittest discover -s tests -p "test_decision_episode_build_protocol.py" -v
```

Expected inspection: DEVELOPMENT_BUILD_PROTOCOL_LOCKED; folds=20; both sides;
2-240-minute horizons; all price/target/training/sealed/MT5/P2/order flags false.
Expected tests: Ran16 tests, OK. This validates protocol integrity, not profits.

For audit/reproduction only, this is the command ALREADY RUN. Do not rerun it
with the same ID; that ID is the output directory name and cannot be overwritten:

```powershell
.\venv\Scripts\python.exe -m trading_app.services.lock_decision_episode_build_protocol lock --capacity-audit "data\research\xauusd\decision_episode_capacity\icmarkets-xauusd-decision-episode-capacity-v1-20260810-02" --protocol-id icmarkets-xauusd-decision-episode-build-v1-20260922-01
```

Existing-ID error means use inspect, not a new ID just to bypass refusal.
Hash/source-change errors mean the input no longer matches its audit; inspect
provenance rather than disabling verification. Permission denied means OS access
to the named local metadata file, not a failed model. Missing imports mean verify
the selected interpreter and existing editable install (`python -m pip install -e .`).

## Actual verification and conclusion

- 16 new tests passed; 27 related decision-episode tests passed together in 1.024s.
- Real lock command succeeded, then verified its stored artifact before reporting.
- `pip check`: No broken requirements found.
- Fresh-process import check: no MetaTrader5, P2 or configuration module loaded.
- Git whitespace check passed (pre-existing LF/CRLF warnings are advisory).
- No full-project/P2 suite or P2 operational report was run during this task.

The build contract is complete and source-bound. The graph hypothesis remains
untested; no new training, predictive scores, P&L or trading approval was produced.
The next task is implementation of the development dataset builder, not another
capacity audit. Begin with hand-calculated synthetic graph/path fixtures, implement
the frozen tables, then build only the bound development data and report quality.
Any necessary change to these algorithms must be an explicit versioned amendment.

## P2 resume note

The user granted this chat repository-edit ownership while P2 is idle. P2's
single-account approved Exness demo execution, pending policy and quote-refresh
code remain unchanged. We did not access its runtime, inspect/restart processes,
switch accounts or modify approved settings. A running process may still have
older code loaded. P2's next task remains Phase2 operational observation and
reconciliation, acceptance report, then findings handoff to P1. Its reported636
tests are the previous P2 result, not a test result from this task.
