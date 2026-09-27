# P1 Phase1.3 — tick-supported outcome component

## Purpose

M1 candles summarize each minute but do not show the ordering of movements within
it. This component reads the existing protocol-bound quote history and builds
separate LONG/SHORT paths, stop/zone events, waiting probes and position supervision.
No feature or M1 label artifact is overwritten. Matching checkpoint IDs support
the planned Phase1.4 join; different entry clocks must remain distinguishable.

TICK_VERIFIED means the calculation is supported by the stored quote sequence
under the declared continuity rules. It does **not** prove a broker would accept
the order or fill it at that price. Historical stop/freeze rules and account-dollar
P&L remain unverified. No MT5 connection, orders, model fitting or P2 runtime access.

## Rules and limitations

- Use only bound ICMarkets Standard XAUUSD M1/tick sources, before2026-07-03.
  The tick subset has64 daily chunks from April–July2026. Older M1 dates remain
  valid for candle-based research but are not assigned fabricated tick labels.
- Decision reference: last quote strictly before the decision, no older than5s.
  Future quotes are never used to choose the initial reference or stop distance.
- Entry: first quote at/after250ms latency, no later than5s after decision. An
  invalid first eligible quote is not skipped in favor of a later good one.
- LONG entry ASK+one-point slip, exit BID-slip; SHORT entry BID-slip, exit ASK+slip.
  Cost stress1/1.5/2 charges LONG entry spread or SHORT respective exit spread,
  plus the two slips, once. Observed price paths stay fixed. Commission remains
  the frozen IC Standard zero assumption, not a fact about other accounts.
- Horizon endpoint: last quote at/before fill+horizon, at most5s old. A gap>5s,
  nonpositive/crossed/nonfinite quote, conflicting same-millisecond quote group,
  or source boundary censors the affected path. Shorter valid horizons survive.
- Different quotes with identical timestamps do not have a proven internal order.
  They conservatively break continuity; identical repeated BID/ASK quotes do not.
- Stop alternatives use past M1 V/prior20 structure plus the tick decision reference.
  Geometry is frozen before outcomes, rounded outward and deduplicated in declared
  order.1/2/3R zones are diagnostic, not compulsory live take-profit exits.
- Quote ordering can establish which stop/zone was observed first. It cannot
  establish unrecorded prices between quotes. The5s rule is unchanged, not relaxed
  to improve counts. No wins or losses are assigned to uncertain labels.
- Waiting: predefined0.25V pullback/continuation thresholds, no pre-latency fill,
  expiry strictly before15minutes. First qualifying recorded quote supplies a
  hypothetical quote-price entry, not a guaranteed resting-limit fill. Its future
  paths use its own fill time. Gaps end the waiting episode, not restart it later.
- Hourly supervision uses the frozen canonical protective stop, then completed
  UTC minute checkpoints. No row at/after the observed hard stop or unsafe gap.
  Incremental remaining movement compares two exits of the same position, so
  entry costs are not charged twice. No post-stop recovery counts as opportunity.
- Sealed TEST/holdout/prospective outcomes and P2/Telegram sources remain excluded.
  Source dates are already-inspected development, not a fresh final test.

## Important files and functions

`src/trading_app/decision_episodes/tick_source.py`:

- `tick_chunks`: validate request/manifest identities, ranges, hashes and source allowlist.
- `read_tick_chunk`: stream/decompress quote rows, validate symbols/chronology/
  retrieval provenance, reconcile counts/bounds and recheck the compressed hash.
- `TickCache`: retain only previous/current/next chunks plus a rolling quote window;
  do not load the entire40million-quote archive into memory at once.

`src/trading_app/decision_episodes/tick_outcomes.py`:

- `QuoteWindow.reference/entry/prefix`: past-only reference, latency entry, trusted
  uninterrupted quote prefix. Same-timestamp conflicts are marked before labels.
- `path_labels`: both directions, seven horizons, side-correct cost stress and
  maximum favorable/adverse movement with earliest event times.
- `frozen_stops/geometry_labels/barrier`: frozen stops/zones and quote event ordering.
- `wait_labels`: predetermined waiting entries and their own future paths.
- `supervision_labels`: hourly seeds, protective-stop termination, remaining labels.
- `label_tick_checkpoint`: coordinate one broad checkpoint without setup selection.

`src/trading_app/decision_episodes/tick_outcome_dataset.py`:

- `build_tick_outcome_dataset`: source-bound streaming M1 checkpoints; tick subset;
  separate monthly paths/geometry/wait/supervision files; counts, rules/code/source
  hashes; atomic publication; no overwrite. Requires2GiB initially,512MiB floor.
- `inspect_tick_outcome_dataset`: verify saved manifests/reports/counts and optional
  shard hashes without reopening market sources.

`src/trading_app/services/decision_episode_tick_outcome_dataset.py`:
`main` exposes build/inspect and reports coverage, completed/censored horizons and
first chronological complete2m examples (chosen for coverage, not profitability).

`tests/test_decision_episode_tick_outcomes.py`: hand-calculated quotes, chronology,
gap/tie ambiguity, cost math, stop bounds, cross-chunk continuity, source isolation
and persistence. NumPy is used for array operations, not ML training; already an
existing project dependency. No new dependencies or settings.

## Commands — activated venv, repository root in VS Code

Select the existing venv interpreter in VS Code. No reinstall, PYTHONPATH, MT5
login, `.env` or `.env.example` edit is required for this offline component.

```powershell
python -m unittest discover -s tests -p "test_decision_episode_tick_outcomes.py" -v
python -m unittest discover -s tests -p "test_decision_episode*.py" -v
python -m pip check
```

Already built and verified in this delivery. **Do not rerun this build.** The
command is retained for reproducibility only. Use inspect below, not a new ID
merely to repeat the same successful computation.

```powershell
python -m trading_app.services.decision_episode_tick_outcome_dataset build --protocol "data\research_protocols\xauusd\decision_episode_build\icmarkets-xauusd-decision-episode-build-v1-20260922-01" --dataset-id icmarkets-xauusd-tick-outcomes-v1-20260927-01
```

Repeatable inspection:

```powershell
python -m trading_app.services.decision_episode_tick_outcome_dataset inspect --dataset "data\normalized\mt5\xauusd\decision_episode_tick_outcomes\icmarkets-xauusd-tick-outcomes-v1-20260927-01" --verify-shards --examples
git status --short
```

The dataset ID is exactly the output folder name in these commands, not an account
or model identifier. Success reports FULL_BOUND_TICK_SUBSET, zero invariant
failures and verified hashes. `model_ready=False` is intentional until assembly.
NO_QUOTE_WITHIN_ENTRY_DEADLINE and STALE_* mean unavailable evidence, not a losing
prediction. Missing paths/access errors require fixing local file access; hash
errors require investigating changed files, never editing checksums to bypass them.

## Phase position

This is the previously promised remainder of Phase1.3, not another preliminary
audit or new strategy. Together with the M1 component it implements both outcome
tiers for available bound data. Final artifact execution is recorded below.
Phase1.4 next: assemble causal features/setup states and labels, finish context
handling, admit complete episodes to chronological roles and publish quality.
Do not make tick coverage a requirement for every older M1 training row.

Phase1.1 core and1.2 supported-frame setups exist; H4/D1/calendar context remains.
Phases2–6 remain: fixed references, bounded linear/boosted model comparison,
complete cost-aware policy simulation, finite decision, shadow then separately
approved demo. No graph-first model has been trained/approved for trading.
Broader MT5 source discovery stays a supporting workstream; no new broker data
was collected here and P2's terminal/account/settings stay untouched.

## Actual execution record

Actually completed on27 September2026:

- 29 focused new tests passed in2.784s; all152 related P1 tests passed in7.377s.
- `pip check` passed; a clean import loaded no MetaTrader5/P2/config. Full project
  and P2 test suites were not run.
- Full build completed, then a separate inspect invocation verified all16 monthly
  gzip shards and the report. Artifact files excluding manifest total21,546,431bytes
  (about20.55MiB). Old M1 labels/features/setups were not modified.
- Independently decoded the raw quotes for the two saved chronological complete2m
  examples.40 checks of latency entry, endpoint, favorable/adverse excursion and
  cost stress passed. This independently checks numbers, not forecasting skill.
- All our build processes ended. No MT5/P2 runtime, account/settings, .env,
  .env.example, sealed outcomes, model fitting or order calls were touched.

```text
status=TICK_OUTCOME_COMPONENT_COMPLETE_EPISODE_DATASET_INCOMPLETE
coverage=FULL_BOUND_TICK_SUBSET
m1_bars=999527 eligible_checkpoints=199353
tick_chunks=64 tick_records=40117559
labeled_checkpoints=17207 outside_bound_tick_chunk_ranges=182146
LONG:entry_available=17060 SHORT:entry_available=17060
rows:paths=34414 rows:geometry=34414 rows:wait=34414
rows:supervision=2776 supervision_snapshots=7081
invariant_failures=0 shard_hashes_verified=True
targets=True model_ready=False training=False orders=False mt5=False p2=False
```

Complete uninterrupted paths **per side**, out of17,207 checkpoints:

| Horizon | Complete |
| --- | ---: |
|2minutes|4,901|
|5minutes|2,625|
|10minutes|1,484|
|15minutes|1,079|
|30minutes|709|
|60minutes|435|
|240minutes|33|

Important conclusion: longer-horizon quote-path coverage is sparse under the
frozen5s/invalid-quote/conflicting-timestamp rules. These are NOT winning-trade
counts and do not establish a failed model. Both directions share source coverage.
The report combines unsafe gap/quote/order causes under one censor category; it
does not claim a separate full-archive breakdown. A bounded source check of the
first day2026-04-06 found206,126 quotes,287 gaps>5s,0 invalid/crossed price quotes,
and8 conflicting-timestamp quote rows. That day is an example, not a claim about
the whole archive or permission to loosen the frozen rule after seeing counts.

Waiting-trigger entries established from quotes (alternative overlapping probes,
not independent trades and not promises of profitable followup):

| Side | Pullback | Continuation |
| --- | ---: | ---: |
|LONG|9,177|9,259|
|SHORT|9,207|9,236|

Later paths for those entries can still be censored. These counts cannot be
directly subtracted from the earlier M1 counts: clocks, references and historical
coverage differ. Phase1.4 must join by checkpoint and keep fidelity explicit.

Example2026-04-06 00:05UTC: first eligible quote at00:05:00.342. At the two-minute
boundary, base-cost LONG movement=-161ticks; SHORT=+139ticks. Maximum favorable
SHORT movement was562ticks, adverse242ticks. Tick size0.01. These are assumed
quote-side price movements, not dollar account profits, predicted signals or a
reason to exit all trades after two minutes.

**Conclusion:** Phase1.3's M1 and tick outcome components are now implemented and
built on the bound development sources, with missing evidence explicit. This is
better path evidence and completed label machinery, not improved model accuracy.
Keep all199,353 M1 decision points; do not reduce the entire learning dataset to
the33 fully covered four-hour tick paths. Proceed to Phase1.4 assembly/context/
whole-episode admission. This does not approve an executable strategy.
