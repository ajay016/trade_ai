# P1 repeated levels and two-sided setups — Phase 1.1–1.2

## Result and scope

This is the runtime continuation of `p1_chart_component.md`, using the same locked
protocol and saved ICMarkets Standard XAUUSD development candles. It does not
replace that immutable chart artifact, change the hypothesis, collect more market
data, access MT5, or modify P2. The existing finite phases remain in
`p1_delivery_roadmap.md`.

Implemented: repeated price zones, separated touch counts and third-touch flags,
channel-touch history, and six descriptive state machines evaluated independently
for LONG and SHORT, at both previously specified pivot scales k=2 and k=5.
This is still a component, not a completed model-ready decision-episode dataset.

## Your third-turn example in plain English

Imagine price reaches resistance at 3305 twice, moves away between the visits,
and then returns. On its third visit the candle closes below its open and below
the resistance, with a sufficiently long upper wick. The SHORT rejection rule
can record TRIGGERED at that completed candle's close. It does not need to know
what the next two candles do. The first two peaks must already be confirmed;
the third can still be a developing turn.

The automated test `test_real_pipeline_third_resistance_rejection_before_third_pivot_confirmation`
does exactly this with scaled synthetic prices. Only the first two highs exist
in the confirmed-pivot list when the third rejection triggers. This is a test of
correct recognition, not evidence that the short would make money.

Three candles sitting at one level are not three touches. A new touch requires
at least three bars since the previous counted touch AND an intervening close
at least 0.5V outside the zone's band. V is the existing volatility/spread/tick
scale; a zone's half-width is 0.25V. The departing candle must precede the new
touch, not be that touch's own closing price.

## The six families

| Family | What the LONG version describes (SHORT is mirrored) |
| --- | --- |
| TREND_PULLBACK | Higher highs/lows, then a return to confirmed swing support and bullish rejection. |
| ZONE_OR_CHANNEL_REJECTION | A fresh separated touch after at least two earlier zone touches, or contact with the lower channel, followed by bullish rejection. |
| BREAKOUT_RETEST | Close beyond the prior20 high; within the next five bars revisit the frozen boundary and close above it. |
| FAILED_BREAK_RECLAIM | Breach the prior20 low then close back above the frozen boundary within three bars. |
| RANGE_REVERSAL | Mixed structure and sufficiently close EMA20/EMA60; contact the prior range low then bullish rejection. |
| STRUCTURAL_TRANSITION | Previously downward structure, a break above a confirmed high, then a bullish retest within five bars. |

Each machine can be ABSENT, FORMING, TRIGGERED, FAILED, INVALIDATED or EXPIRED.
TRIGGERED means a defined chart condition occurred. FAILED/INVALIDATED describe
the setup's subsequent candle state, **not a losing trade**. Its invalidation
price is descriptive, not a submitted broker stop. This is setup lifecycle, not
yet the planned open-position HOLD/EXIT lifecycle.

At formation, level, V, origin and invalidation are frozen. Subsequent swings
cannot move an active setup's goalposts. Invalidation takes precedence; age ten
expires the setup; triggered crossing back through its level fails it. Retest
windows include bars1–5; reclaim can occur on the breach candle or through bar3.
Terminal states last one completed-frame observation, then reset. Unknown gaps
reset all frame state; missing formation inputs yield ABSENT plus a reason.

## Causal implementation choices (recorded before outcomes)

- Process each kind of last20 confirmed pivots oldest-first, nearest zone within
  0.25 times that pivot's **confirmation-time** V. Ties go to the oldest zone;
  centers are running means. A pivot confirmed before V was known is not later
  assigned a hindsight V. Such pivots are counted explicitly as unscaled.
- Descriptive historical touches are reconstructed against the geometry and V
  known at the **current** snapshot, starting at the earliest member pivot.
  Channel history uses current lines built from the then-confirmed last three
  highs/lows. Earlier feature rows are never rewritten. These counts do not
  claim that the currently fitted line was already known at every earlier visit.
- Zone rejection requires a **new separated** touch, not lingering after the
  second touch. If several candidates qualify, choose nearest close, zone before
  channel on equal distance, then oldest zone. Both pivot scales remain separate;
  no winner is selected using outcomes.
- Each complete M5/M15/M30/H1 frame emits one compact snapshot containing 24
  states:2 pivot scales x2 sides x6 families. This avoids storing the same slower-
  frame state repeatedly at every M5 checkpoint. Composite key is checkpoint ID
  plus timeframe; origin keys also include k, side and family. Later assembly must
  join only the latest **expected complete** frame, never carry across missing
  buckets. H4/D1 are explicitly unavailable in metadata until calendar support.
- The artifact stores these choices as `rules` and `rules_sha256`. They do not
  change the parent protocol or authorize model fitting, sealed data or execution.

## Files and important functions

- `src/trading_app/decision_episodes/setup_states.py`:
  `cluster_levels()` groups confirmed peaks/troughs;
  `separated_touches()` distinguishes new visits from lingering;
  `LevelEvidence.update()` builds causal zone/channel evidence;
  `SetupMachine.step()` advances one side/family;
  `SetupFrame.push()` evaluates both scales/sides and resets on gaps;
  `SetupStream.push()` accepts only complete frame aggregations.
- `src/trading_app/decision_episodes/setup_dataset.py`:
  `build_setup_dataset()` verifies the locked M1 source using the existing reader,
  streams monthly snapshots, records counts/examples and publishes atomically;
  `inspect_setup_dataset()` verifies saved evidence without reopening raw history.
- `src/trading_app/services/decision_episode_setup_dataset.py`:
  `main()` exposes build/inspect, side/family counts and optional first examples.
- `tests/test_decision_episode_setups.py`: synthetic third-touch, mirrored-family,
  causality, precedence, gap, frozen-scale, persistence and CLI checks.

No previous runtime implementation, P2 execution code, `.env`, `.env.example` or
dependencies were changed. Existing chart artifacts remain usable as partial
features; they are not silently upgraded to include these setups.

## Exact VS Code commands

Open the existing root; selected interpreter stays `venv\Scripts\python.exe`.
The owner's venv is already active, so use **python**. Use a separate PowerShell
terminal from any P2 process. No reactivation or MT5 account switching is needed.

Inspect the completed artifact (repeatable):

```powershell
python -m trading_app.services.decision_episode_setup_dataset inspect --dataset "data\features\xauusd\decision_episode_setups\icmarkets-xauusd-decision-setups-v1-20260922-01" --verify-shards
```

For first chronological examples, with no outcome-based cherry-picking:

```powershell
python -m trading_app.services.decision_episode_setup_dataset inspect --dataset "data\features\xauusd\decision_episode_setups\icmarkets-xauusd-decision-setups-v1-20260922-01" --examples
```

Tests and setup checks:

```powershell
python -m unittest discover -s tests -p "test_decision_episode_setups.py" -v
python -m unittest discover -s tests -p "test_decision_episode*.py" -v
python -m pip check
git status --short
```

Creation command for the build record, **not a request to rerun an existing ID**:

```powershell
python -m trading_app.services.decision_episode_setup_dataset build --protocol "data\research_protocols\xauusd\decision_episode_build\icmarkets-xauusd-decision-episode-build-v1-20260922-01" --dataset-id icmarkets-xauusd-decision-setups-v1-20260922-01
```

The literal dataset ID is its output folder name, not an account credential or
an ID you must find elsewhere. Existing ID means inspect it. Changed source hash,
bad count, insufficient disk or permissions produce a safe failure; never bypass
the checks. Incomplete temporary builds are not published. No P2/full-project
suite is required to inspect this standalone P1 result.

## Verification record and interpretation

34 new setup tests passed; all85 related decision-episode tests passed in3.348s.
`pip check` passed. A fresh import loaded no MetaTrader5, P2 or config module.
No full-project or P2 suite/runtime check was run. Synthetic tests cover this
implementation, not forecasting performance.

The build command above completed, then the saved manifest/report were inspected
and all shard hashes verified by the separate inspect command (with examples):

```text
status=SETUP_COMPONENT_COMPLETE_EPISODE_DATASET_INCOMPLETE
bars=999527 frame_snapshots=313826 setup_states=7531824
trigger_transitions=103346 (descriptive, not trades)
invariant_failures=0 shard_hashes_verified=True
targets=False model_ready=False training=False orders=False mt5=False p2=False
```

Artifact:`data/features/xauusd/decision_episode_setups/icmarkets-xauusd-decision-setups-v1-20260922-01`.
35 monthly shards plus report/manifest; approximately252MiB. Complete-frame rows:
M5=199,353, M15=65,953, M30=32,600, H1=15,920. These are separate completed-frame
snapshots, not all frames repeated at every M5 checkpoint. Original capacity
197,006 checkpoints/15,946 hourly seeds reconciled. The prior chart layer's15,960
hourly M5 checkpoints need only five prior minutes;15,920 complete H1 bars need
all60, explaining the difference without silently deleting broad checkpoints.

| Setup family | LONG trigger transitions | SHORT trigger transitions |
| --- | ---: | ---: |
| TREND_PULLBACK | 5,373 | 4,858 |
| ZONE_OR_CHANNEL_REJECTION | 18,169 | 17,755 |
| BREAKOUT_RETEST | 9,040 | 7,444 |
| FAILED_BREAK_RECLAIM | 16,826 | 17,908 |
| RANGE_REVERSAL | 1,876 | 1,874 |
| STRUCTURAL_TRANSITION | 1,085 | 1,138 |

First LONG breakout/retest example: M5/k2, formed2023-09-06 02:35UTC, triggered
02:45UTC, level1925.71, descriptive invalidation approximately1925.06. The level
stayed frozen between formation and retest. No subsequent profit was inspected.

Limitations remain material:1,430,904 state observations report volatility warmup;
309,688 report structure/EMA warmup. Other missing reasons cover insufficient
confirmed swings/zones. H4/D1 remain explicitly unavailable. These observations
are retained as missing, not zero-strength scores or losing trades. Unknown gaps
still reset histories; no calendar or execution quality improvement is claimed.

Conclusion: working chart/setup descriptions now exist on the real bound history,
including both sides. No model was trained; usefulness for forecasting or trading
has not yet been established. Phase1.3–1.4 and all later research phases remain.

Counts overlap across families, pivot scales and timeframes. Even a new trigger
transition is not an independent trade. Persistent TRIGGERED observations are
reported separately from first-entry transitions, so they are not counted as new
triggers every candle. Reconstructed third-touch snapshots are not a ledger of
unique real-time level visits.

## Next implementation and remaining phases

Continue Phase1.3 with separate LONG/SHORT path, geometry and waiting outcomes,
then stop-bounded position supervision. Do not use the descriptive setup flag as
an automatic entry rule or train only on selected winning setups. Phase1.4 still
must assemble chart/setup/outcome rows, apply whole-episode chronological admission,
finish calendar/reference/tick context handling and produce complete quality.

Then the same finite phases remain: understandable reference comparisons, bounded
model training/calibration, complete cost-aware simulation, research decision and
frozen shadow before any separately approved demo step. P2 remains independent
operational observation/reconciliation and acceptance. No Telegram training join.
