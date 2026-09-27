# P1 Phase 1.3 — M1 future-outcome component

Continuation: the tick component has now also been implemented and built; see
[p1_tick_outcome_component.md](p1_tick_outcome_component.md). The next coding
delivery is Phase1.4 assembly. The M1 results and earlier execution record below
remain unchanged; references to the then-next tick delivery are historical.

## Meaning and scope

The chart/setup components describe information available at each decision.
This component builds the **answers that became known afterward**, in separate
label files. It does not train a model, select winning setups or place orders.
Both LONG and SHORT are evaluated at every eligible broad M5 checkpoint; no
mandatory trend, setup, or higher-timeframe agreement filter is applied.

This is the M1 portion of Phase1.3, not completion of the whole phase or Phase1.4.
The bound ICMarkets Standard development source and exclusive 2026-07-03 cutoff
are unchanged. No P2, Telegram, sealed TEST/holdout/prospective source is opened.
No MT5 import/connection is required. Source and historical arrival limitations
remain: these are reconstructed historical candle-close observations, not proof
of original live local arrival or historical executable broker rules.

## What the output contains

Each monthly table is gzip JSONL with checkpoint IDs compatible with the chart
component. Outputs live under `data/normalized/mt5/xauusd/decision_episode_outcomes`.

| Table | Contents |
| --- | --- |
| `price_paths` | BID-only endpoint change and maximum upward/downward movement over2/5/10/15/30/60/240minutes from decision. No spread, slippage or commission subtraction. |
| `paths` | Independent LONG/SHORT M1-proxy outcomes, all seven horizons, cost multipliers1/1.5/2, favorable/adverse excursions and event intervals. |
| `geometry` | Frozen structure/1V/1.5V/2V stops, deduplicated in declared order, 1/2/3R diagnostic zones, first stop/zone/ambiguous event within240minutes. Not submitted orders or forced live targets. |
| `wait` | Pullback/continuation probes at0.25V, expiry15minutes. Known eligible opening triggers get future proxy paths; uncertain intraminute triggers remain censored without an invented entry. |
| `supervision` | Two independent hourly seeds, canonical hard stop, each surviving completed-minute checkpoint, immediate close movement and incremental remaining movement for2/5/10/15/30/60minutes. |

Nested horizons/costs are not independent trades. Supervision rows are nested per
hourly seed. `STOP`, `ZONE`, and `AMBIGUOUS` are historical path events, not model
predictions or win/loss classification. A favorable maximum is not an attainable
profit selected with hindsight.

## Exact timing, costs and uncertainty

- Price-only reference is the BID close at the decision. Its horizons start at
  the decision, with no fictional fill. This additive target definition is
  versioned in this component's `rules`/hash; the parent protocol is not edited.
- The immediate execution proxy uses the next full M1 opening at least250ms
  after decision (normally one minute later). Its horizons start at that opening.
  Missing intervening minutes censor the path; no jumping across a gap to fill.
- LONG uses opening BID+recorded entry spread+one-point slip, and exits BID minus
  slip. SHORT uses opening BID minus slip and exits reconstructed ASK plus slip.
  In stressed movement labels, charge LONG's entry spread or SHORT's respective
  exit spread once, plus two slips, multiplied by1/1.5/2. IC Standard commission
  remains the frozen zero assumption; no monetary lot-size P&L is calculated.
- M1 ASK OHLC=BID OHLC+that minute's recorded spread. Variable intraminute spread
  is unknown. These outputs must never be renamed TICK_VERIFIED.
- Stops use the frozen decision reference, locked V and prior20 extrema excluding
  the latest decision candle. Tick-grid rounding is outward. Stops invalid at
  the actual proxy fill are marked invalid, not repaired using future prices.
- Geometry uses observed base proxy prices, not invented stressed-price paths.
  Its first-event interval can later support shorter horizons; a minute with
  both barriers touched is ambiguous unless an opening quote already establishes
  the first event. Future tick work may resolve ambiguity where coverage permits.
- Stop-bounded supervision has no snapshot during or after the stop candle.
  Later recovery is never treated as available to that stopped position.
  Remaining movement compares alternative exits of the SAME position; entry
  costs are not charged again. Horizons ending beyond a stop/gap/window are null
  with a reason; it does not pretend a stopped position remained open.
- Missing minutes cannot yet be classified as scheduled closures versus outages
  without a bound calendar. Both conservatively stop proxy paths. Shorter valid
  horizons survive even if longer ones are censored. Missing is never a loss.
- The seed's stop and 240-minute boundary constrain its continuation answers.
  There are no1440-minute or overnight-carry claims.

## Files and functions

`src/trading_app/decision_episodes/outcomes.py`:

- `label_checkpoint`: validates input chronology/units and coordinates both sides.
- `price_paths`: cost-independent future chart movement.
- `proxy_paths` / `_moves`: side-correct movement and non-duplicated cost stress.
- `context` / `stops` / `grid`: past-only scale, structure and rounded stop alternatives.
- `first_barrier` / `geometry_labels`: first-event comparisons with explicit ambiguity.
- `wait_labels`: predetermined waiting probes, latency/expiry and established-open paths.
- `supervision_labels`: hourly position episodes, hard-stop termination and remaining labels.

`src/trading_app/decision_episodes/outcome_dataset.py`:

- `iter_checkpoints`: bounded streaming lookahead (21past+255future bars), crossing
  physical chunk/month boundaries without truncating a valid path.
- `build_outcome_dataset`: verify protocol/source hashes, calculate separate
  monthly labels, reconcile source counts, store rules/code hashes, publish
  atomically and refuse overwrite. Requires2GiB free at start; checks512MiB floor
  at monthly publication. Optional first-N smoke builds still verify the entire
  source and explicitly say `LIMITED_SMOKE_NOT_FULL_DATASET`.
- `inspect_outcome_dataset`: validate artifact identity, rules, flags, report,
  row counts and optionally every file hash without reopening source data.

`src/trading_app/services/decision_episode_outcome_dataset.py`: `main` exposes
build/inspect and reports completion/censor counts and first chronological examples.

`tests/test_decision_episode_outcomes.py`: hand calculations, mirrored side
accounting, chronology, ambiguity, gap/stop censoring and immutable persistence.

## Run commands (activated venv, repository root in VS Code)

Choose the existing `venv/Scripts/python.exe` interpreter in VS Code. No editable
reinstall, PYTHONPATH, MT5 login or `.env` change is needed for these modules.

Tests and dependencies:

```powershell
python -m unittest discover -s tests -p "test_decision_episode_outcomes.py" -v
python -m unittest discover -s tests -p "test_decision_episode*.py" -v
python -m pip check
```

Already built and verified in this delivery. **Do not run this build again.**
Recorded here for reproducibility only (the exact output ID already exists):

```powershell
python -m trading_app.services.decision_episode_outcome_dataset build --protocol "data\research_protocols\xauusd\decision_episode_build\icmarkets-xauusd-decision-episode-build-v1-20260922-01" --dataset-id icmarkets-xauusd-m1-outcomes-v1-20260927-01
```

Inspect the saved output; safe to repeat:

```powershell
python -m trading_app.services.decision_episode_outcome_dataset inspect --dataset "data\normalized\mt5\xauusd\decision_episode_outcomes\icmarkets-xauusd-m1-outcomes-v1-20260927-01" --verify-shards
python -m trading_app.services.decision_episode_outcome_dataset inspect --dataset "data\normalized\mt5\xauusd\decision_episode_outcomes\icmarkets-xauusd-m1-outcomes-v1-20260927-01" --examples
git status --short
```

The dataset ID is the literal name of the new output folder, not an account/model
ID and not a value you must invent. The protocol path points to the already-locked
input contract. An existing ID means use `inspect`, not delete existing research.

Success: `M1_OUTCOME_COMPONENT_COMPLETE_EPISODE_DATASET_INCOMPLETE`, full bound
coverage, zero invariant failures, verified hashes. `model_ready=False` is expected.
Source-end/gap/ambiguity counts are limitations, not software crashes or trade losses.

Failures: missing path means the bound artifact is unavailable; permission denied
means local access blocked; hash mismatch means source/output changed; insufficient
disk stops publication; existing ID protects a previously published artifact.
Do not bypass these errors by editing hashes or substituting unrelated data.

## Plan progress and next work

1.1 chart core and1.2 setup states implemented on current supported frames;
calendar/higher-frame context remains. **1.3 M1 outcome code is implemented**;
the execution record below distinguishes actual dataset build from code tests.
Next coding delivery is still within1.3: bound tick-verified outcomes, including
quote-gap/latency validation and waiting/barrier resolution. Then1.4 assembly,
remaining context and whole-episode chronological admission. Do not train on
these unassembled rows yet.

Phases2–6 remain: fixed references; bounded linear/boosted model comparison;
cost-aware policy/management simulation; finite research decision; shadow and
separately approved demo. No new preliminary capacity gate was introduced.

The owner also authorized investigating other accessible MT5 gold histories.
That is a supporting data-expansion workstream, not permission to change P2's
account or silently mix new brokers into this locked dataset. Price-only targets
do not require commission data. Trading claims still require execution evidence.

## Actual execution record

Actually run on27 September2026:

-38 new outcome tests passed in1.541s; all123 related P1 tests passed in4.805s.
-`pip check`: no broken requirements. Clean CLI import: MetaTrader5/P2/config all
  absent. Full project/P2 suites not run; P2 runtime untouched.
-Initial sandbox build failed to read the saved protocol. Approved scoped file
  access retry completed the full offline build, not a first-N smoke build.
-Reopened output using `inspect --verify-shards --examples`; all175 monthly gzip
  shards and the quality report verified. Approximately601MiB (630,261,138bytes
  excluding manifest). No source, feature or setup file overwritten.
-Independently recomputed first two chronological five-minute examples from the
  first120 bound source candles:14 endpoint/cost checks passed. This is separate
  from the label engine's own output, not a model evaluation.

Saved output ID: `icmarkets-xauusd-m1-outcomes-v1-20260927-01`.

```text
status=M1_OUTCOME_COMPONENT_COMPLETE_EPISODE_DATASET_INCOMPLETE
coverage=FULL_BOUND_M1_SOURCE
m1_bars=999527 eligible_checkpoints=199353 labeled_checkpoints=199353
rows:price_paths=199353
rows:paths=398706 rows:geometry=398706 rows:wait=398706
rows:supervision=31920 supervision_snapshots=1639924
invariant_failures=0 shard_hashes_verified=True
targets=True model_ready=False training=False orders=False mt5=False p2=False
```

| Horizon | Complete price-only checkpoints | Complete proxy checkpoints per side |
| --- | ---: | ---: |
|5minutes|198,577|198,544|
|60minutes|190,190|190,160|
|240minutes|163,172|163,144|

99.61% of five-minute and81.85% of four-hour price-only labels have uninterrupted
coverage. The remaining values are censored, not losses. The proxy has a different
fill clock (one minute later), explaining the slightly different counts.

Geometry includes26,235 LONG and25,868 SHORT ambiguous stop/zone comparisons.
These overlap across stop/zone alternatives and are not unique trades. Waiting
mostly encounters an intraminute trigger with unproven timing: LONG pullback
176,500 interval-censored versus439 established-open triggers; LONG continuation
177,031 versus567. SHORT pullback177,057 versus387; continuation176,637 versus342.
Do not turn these censor counts into evidence against the trading idea. They
explain the value of the planned tick tier; price-only labels remain usable.

First warm chronological example,2023-09-05 19:35UTC:

-Decision BID=1926.99. By19:40 it was0.46 lower; greatest rise0.02 and fall0.49.
-The separately timed trade proxy enters19:36 and evaluates19:41. Base-cost
  LONG movement=-64ticks; SHORT=+52ticks (source tick size0.01). This is price
  movement under assumptions, **not account-dollar profit or a prediction**.
-These are historical answers, not an assertion that the model knew to sell.

Conclusion: the full bound history now has actual M1 learning targets alongside
the already-built chart/setup inputs. This is dataset progress, not improved
accuracy or profitability. No model fit/selection, order, new broker acquisition
or sealed-outcome access occurred. All processes started for this build finished.
