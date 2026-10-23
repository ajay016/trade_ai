# P2 delivery roadmap: finite phases and completion criteria

## October 23: Phase 4.2 collection/evaluation tooling implemented

Built and tested isolated read-only collection and single-use frozen-model
holdout evaluation. Registered the existing October 24 00:00 UTC to November 7
00:00 UTC interval (Dhaka 06:00 endpoints). Actual register passed; collect
returned before native connection because the window is future; early evaluate
correctly returned P2_EXIT_HOLDOUT_WINDOW_NOT_FINISHED without consuming a look.
Zero actual pages, new fits or orders. No controller stop/restart or risk changes.

Collection uses five-minute checkpointed pages, training broker/symbol identity,
4,032-page / 10-million-tick / 512-million-byte limits and a bounded read-only
worker. No scheduler installed: run collect periodically, preserve checkpoints,
then finish retrieval after the interval. This is not an always-running collector.
Evaluation is unavailable until the interval and acquisition finish, consumes
one look before labels, and reuses hashed results. Insufficient coverage yields
INCONCLUSIVE; failed criteria NO_PROMOTION; even gross success stays deployment
blocked by unverified net costs, broker/capital and live receipt parity.

153 research/collector tests passed (23 new); controller acceptance 202/202;
saved-week fake replay 160/160 reviewed expectations over 780 messages with zero
halts, 620 unlabelled. Source-matched validation passed. Read-only controller
status remained healthy; no universal recognition/uptime/profit claim is made.

3.1-3.2 and 4.1 remain complete for this bounded broker experiment. 4.2 tooling
is complete but actual collection and one-time result remain pending; next action
is that fixed acquisition/evaluation, not additional fits. 2.1-2.2 ten-day demo
acceptance continues independently; supported 2.3a-f is unchanged. 5-6 conditional,
7 MetaApi/Linux after the ten-day trial with migration tests, 8-9 pending.
See [p2_exit_holdout.md](p2_exit_holdout.md) for commands, limits and phase map.
.env.example and both broker presets are unchanged. Private artifacts stay local.

## October 23: Phase 4.1 bounded training completed

Actual new experiment run completed12/12 fixed fits and saved sealed validation
choices before development scoring: PRE_TP1 tree depth4/minleaf8; POST_TP1 Ridge
alpha10. Repeating run/status verifies cached artifacts; no extra fits. Earlier
four-fit exploratory run remains separate. Frozen Phase3.2 protocol unchanged.

Development combined mean gross ATR advantage: selected ML -0.161072, reference
HOLD0, first-close -0.028113, first-post-TP1 close +0.060880 on48shared resolved
setups. Post-TP1 alone: ML +0.067397 versus simple close +0.097408 on30setups.
These broker-only reconstructed setups are not VIP trades or dollar account P&L.
Conclusion DEVELOPMENT_ONLY_NO_PROMOTION; no evidence to enable these models.
No outcome-based retuning or new search. Future evaluation remains reserved,
not collected, October24 00:00 UTC through November7 00:00 UTC exclusive.

Implemented durable STARTED-before-fit accounting, consumed failed/interrupted
slots, cached JSON model state, train-only scaling, validation selection, sealed
choices, first-close replay, shared-cohort censor handling, cost stress and paired
date-cluster intervals.99research tests passed (18new); saved-week fake replay
160/160reviewed expectations passed over780messages,0halts,620unlabelled.
Controller acceptance202/202 and source-matched verification also passed.
No actual orders, risk/settings change or controller stop/start/restart. Read-only
status showed continued execution readiness; this is a snapshot, not a guarantee.

Phase4.1 complete; next4.2 bounded acquisition/evaluator for the reserved future
window, then one evaluation of sealed models with no refits. Missing net costs,
broker acceptance/capital and live receipt parity remain deployment blockers.
Phase2.1/2.2 operational ten-day evidence continues separately; supported2.3a-f
implementation stays unchanged.3.1/3.2 complete for this experiment;5/6conditional,
7MetaApi/Linux after ten-day trial with separate migration tests,8/9pending.
See [p2_exit_training.md](p2_exit_training.md) for results, commands and phase map.
Use exit_training status for current fits; exit_experiment remains the historical
zero-fit registration receipt. No .env changes; both broker presets preserved.

## October 23: Phase 3.2 exit experiment frozen; Phase 4.1 next

Implemented and actually ran the new offline exit-experiment registration and
verification. It preserves source hashes, chronological splits/purges, the twelve
fixed fit slots and a later untouched evaluation reservation. No model trained:
zero fits in this new experiment; earlier four-fit exploration was not promoted.
582 included rows:175 training,70 validation,337 previously inspected development
rows;544 resolved,38 censored,23 boundary-purged rows excluded. These are independent
broker setup decision histories, not VIP signals or actual account profits.

The reserved interval is October24 00:00 UTC through November7 00:00 UTC exclusive.
It is RESERVED_NOT_COLLECTED; no collection/scheduler started. Next is Phase4.1's
bounded Ridge/small-tree training (two families,12 fits maximum) and separate
holdout acquisition, then4.2 one-time evaluation. Do not call development data
untouched, and do not enable models on gross proxy results. Costs/fill/capital
validation, Phase5 shadow and later approval remain separate requirements.

81 research tests passed, controller acceptance202/202 passed, saved-week replay
160/160 reviewed expectations passed among780 messages with0halts (620unlabelled).
These are offline fake-execution checks, not profitability or universal recognition
claims. Source-matched acceptance validation passed. No controller stop/start,
orders, risk/settings or broker-presets change. Phase2.1/2.2 ten-day observation
continues; MetaApi follows it with separate migration validation. Phase2.3a-f
supported implementation is tested, not a claim of fault-free future operation.

See [p2_exit_experiment.md](p2_exit_experiment.md) for precise results, limitations,
all phase/subphase statuses and reproducible commands. Phases5-9 remain conditional
or pending; this closes the current Phase3.2 registration package.

## October 22: explicit entry-stop repair (Phase 2.3b/c/f)

An explicit move-SL-to-entry command following a TP1 claim now protects the linked
still-open allocations without inventing a TP1-closed prerequisite. An actual
close-TP1-then-protect command still requires confirmed closure first. Missing
reply references and rejected newer entries cannot retarget an older open trade;
frozen operations now retain the precise source_reason diagnostic.

See [p2_explicit_entry_stop.md](p2_explicit_entry_stop.md) for behavior, source/test
files, verification results, private replay command and owner-controlled reload
instructions. Risk policy, sizing, approvals and broker presets are unchanged.
No trading stop/start/restart or real orders were performed. The existing running
process is not claimed to have loaded this repair; a deliberate owner reload is
needed. No old instruction is replayed on open positions.

Phase 2.1-2.2 ten-day operational acceptance remains; next research is Phase 3.2's
frozen ML protocol, then bounded Phase 4 fits. MetaApi stays after the ten-day run
with separate migration validation. This repair is not an ML implementation.

Verification:225 distinct selected tests passed across the main run and focused
rerun. The 165-message saved-day fake replay had zero halts and five repaired
explicit entry-stop messages with confirmed amendments. Two source-reference
blocks were retained deliberately; see the focused document for their causes.

## October 22: approved equity90 / cap32 stop policy (Phase 2.3c/f)

The owner approved `EQUITY90_SL32_V1`: keep provider SL when projected loss
across the signal's two allocations is at most 90% of current equity; otherwise
cap loss-side distance to 32 price units. No skip at30. Existing equity lot tiers,
two-group limit, provisional SL20/TP1 5/TP2 10, and funding/ownership checks stay.
This explicitly supersedes older SL20/skip30 instructions for the migrated demo
configuration. It is not an ML policy or proof of profitability.

Numeric SL and later-details amendments use the same policy. Unchanged SL/TP
instructions complete without native sends. A rejected invalid-price signal now
blocks an unscoped close from falling back to an older trade. Exact behavior,
files, test commands, one-time configuration and daily start/status/stop/recovery:
[p2_equity_stop_policy.md](p2_equity_stop_policy.md).

The owner authorized stopping, applying settings without orders, and leaving
stopped. Do not restart trading on their behalf. Private deployment evidence and
channel text stay local. Phase2.1-2.2 ten-day acceptance remains; next ML work is
Phase3.2's frozen protocol, then bounded Phase4 fits. MetaApi follows the ten-day
acceptance with separate migration tests. No .env or broker presets changed.

Validation and activation completed:229 focused regression tests passed;
source-matched acceptance170/170 passed (overlaps with focused tests, not an
additional170 unique tests). Saved-week replay processed780 messages with0halts;
160/160 reviewed expectations passed,620 remain unlabelled. All test orders were
fake. Approved no-order migration returned P2_SETTINGS_APPLIED. Exactly one
Settings field changed:the stop-policy marker. Signed approval/concurrency
bindings match; sizing and maxgroups are unchanged. Controller left STOPPED,
orders disabled, no saved halt, and read-only broker inspection found no open
positions/pending orders at that check. No restart or actual orders performed.


## October 22: owner-approved order of work; documentation only

This notice supersedes earlier deployment sequencing. No runtime implementation,
repair, training, data collection, risk-setting change or trading start/restart is
authorized by this planning turn. The owner will explicitly say when to fix next.

1. Next authorized repair (Phase 2.3b/c/f): investigate unresolved trade references
   and TP1-confirmation-dependent entry-stop instructions against complete message
   sequences. Bind explicit replies/context to the correct owned allocation;
   distinguish an explicit move-SL-to-entry command from an instruction conditional
   on TP1 actually closing. Test overlap, wrong targets, duplicates and restart
   behavior. Preserve the owner's risk settings. Do not implement until requested.
2. Finish Phase 2.1-2.2: the agreed ten active trading days and broker/message
   reconciliation on the existing local MT5 route. Keep evidence of defects and
   corrections; do not label an unverified or failed session an acceptance pass.
3. Then Phase 7.1: integrate MetaApi as the Linux-hosted broker route. Preserve the
   existing interpreter, linking and risk semantics; verify the exact demo server,
   required broker operations and service costs before deployment. No purchase or
   credential transfer is authorized by this plan update.
4. Phase 7.2: test migration separately with automated adapter tests, controlled
   demo orders and disconnect/restart/duplicate/reconciliation drills, followed
   by an initial target of 2-3 active trading days covering required scenarios.
   This is coverage-based acceptance, not an automatic time-based pass. Retain
   the original ten-day evidence; do not automatically restart ten days. Material
   behavior changes or critical failures require extending affected checks.
5. Phase 8 multi-user/accounting and Phase 9 real-money release remain later gates.

ML is a parallel research track, not required to enable MetaApi hosting. Phase
3.1 causal-data tooling exists. Phase 3.2's bounded extension is complete and
READY_FOR_PROTOCOL (all six exploratory sample floors pass); its development
sample is not an untouched final test. Next ML implementation: freeze costs,
features, decisions, baselines, chronological splits, acceptance criteria and a
later untouched evaluation interval. Then Phase 4 performs a bounded comparison
(maximum two model families/12 fits). An earlier four-fit Ridge/tree exit cycle
already ran and closed without promotion; no ML model controls demo orders.
Phases 5 shadow and 6 ML-assisted demo remain conditional on evidence and approval.
Do not confuse predictive exit research with language interpretation of provider
instructions. Explicit applicable instructions do not wait for model agreement.

Commands and file/function inventory are unchanged. There is no implemented
MetaApi start command yet. Supporting ML evidence: `docs/p2_exit_extension.md`
and `docs/p2_exit_baselines.md`. Current workflow repair details remain in
`docs/p2_management_precision_fix.md`. No runtime tests were needed or run for
this documentation-only update; validate the scoped documentation diff.


## October 21: Phase 3.2 extension completed - READY_FOR_PROTOCOL

Built a separate, bounded broker-data extension for October 14 at 00:10 through
October 20 at 00:10 Dhaka (exclusive end). Its read-only worker, API allowlist,
checkpoints and passive demo-health guard do not modify trading behavior.
Actually queried all 1,728 intervals: 1,060,600 ticks, 5,691 distinct candles,
15,772,975 compressed bytes; 42 new broker-only setups, 293 decision rows,
284 resolved and nine censored gross proxy labels. These are not account profits.
All six exploratory sample floors pass. Training pre/post-TP1 counts remain
30/17 and validation 11/6. Development evaluation now has 41/30 resolved setups;
post-TP1 rose from five to 30. Original hashes, boundaries and exclusions were
preserved. This inspected extension is not an untouched model test.
82 distinct tests passed: 80-test regression plus final 18-test suite containing
two additional tests; overlap counted once. Initial sandbox fixture access failed;
actual offline test runs passed outside the sandbox. No model fits or research orders.
The demo remained healthy at 01:42 Dhaka, with one open position, enabled orders,
no last_error and unchanged settings digest. No demo start/stop/recovery, risk or
.env changes. Both broker alternatives and unrelated P1 work/next step preserved.
This completes the bounded Phase 3.2 extension. NEXT: finish Phase 3.2's fixed
model/cost/evaluation protocol and later untouched interval, then Phase 4 fitting
(maximum two families/12 fits). No automatic extra data extension. Operational
2.1-2.2 acceptance and conditional Phases 5-9 remain separate.
New functions: p2/exit_extension.py register, inspect, BudgetSource, collect,
build and merge_capacity; services/p2_exit_extension.py CLI, ReadOnlyMT5 and
passive demo_health. Protocol and 18 focused tests are new.
Full phase table, results and exact research/demo commands:
[p2_exit_extension.md](p2_exit_extension.md).
Report: data/p2/reports/exit_extension/index.html.
Saved-data commands: python -m trading_app.services.p2_exit_extension status
and python -m trading_app.services.p2_exit_extension build.
The bounded collection uses collect --batches 144 with the documented terminal
path. Existing demo commands are unchanged; do not start a second controller.


## October 20: EXTRA/latest-details linking repaired and verified

Implemented causal same-channel entry anchors (entry_context.latest), latest
owned-original selection for unscoped EXTRA, and latest-short-call detail binding
in provisional.parent/detail_target. Explicit replies/detail aliases win. A
rejected newer call never redirects details to an older trade; closed targets
never reopen. Existing two-group/lot/SL policy and settings stay unchanged.

491 distinct tests passed (489 broad,16 final focused; overlaps counted once).
Full35-message real-text/broker-tick replay:8 simulated allocations,0halts;17522
now resolves but reaches the existing group cap,17525 is CALL_NOT_EXECUTED.
Separate capacity-available9-message replay:4 allocations,2 EXTRA amendments,
0halts. No actual orders or controller start. Saved status remains historical
STOPPED/READY_TO_START. Phase2.3b/c/f linking repair;2.1-2.2 acceptance remains.
Next: owner-started operational observation; Phase3 research stays separate.
Unknown/conflicting/stale ambiguous references still cannot authorize guessing.
Functions, commands, exact limitations and results:
[p2_extra_detail_linking.md](p2_extra_detail_linking.md).
Report:data/p2/reports/entry_linking/index.html.


## October 20: supervised receive-loop verification and stale-close repair

474 distinct execution tests passed, including14 new scenarios through the
production supervisor, recorder receive loop, controller, workflow, engine and
native adapter, with simulated Telegram/MT5 APIs. Found/fixed a stale dependency:
an unsent pre-fill close no longer blocks new entry after a later full close of
the same allocations is verified in broker history. Partial/unrelated closes
still block. Ten-cycle/40-allocation lifecycle also passed. No actual orders,
controller start, risk/settings changes or additional recovery in this turn.
Read-only status retained the earlier STOPPED/READY_TO_START snapshot.

Remaining: ambiguous EXTRA-parent/details links; queued pre-fill closes are not
retroactive; uncertain sends and disk failures still stop execution. Existing
two-group cap unchanged. Phase2.3c/e/f maintenance;2.1-2.2 operational acceptance
and separate Phase3 research remain. Test functions, commands and evidence:
[p2_controller_stream_verification.md](p2_controller_stream_verification.md).
Report:data/p2/reports/controller_stream/index.html.


## October 20: real message bursts and actual DEMO broker test

Fixed bounded message variants and proven-before-send quote changes after a first
fill. Replayed 35 saved VIP messages against 17,664 broker ticks: eight simulated
allocations, no halt; capacity and ambiguous EXTRA/details skips remain explicit.
251 distinct automated tests passed. Actual separately tagged DEMO smoke test:
two 0.02-lot entries, two SL/TP amendments and two closes confirmed; balance
398.92 to398.20 USD (-0.72), no positions afterward. Read-only resume PASSED at
21:03Dhaka; continuous controller LEFT STOPPED. Settings unchanged; no migration
or repeat recovery needed. These are historical snapshots, not current status.

Phase2.3b/c/e/f maintenance;2.1-2.2 operational acceptance remains. Next execution
work: EXTRA/details association when several groups exist, with wrong-target
regressions. Phase3.2 bounded research extension stays separate. Exact commands,
changed functions, inspected artifacts, remaining skips and test limitations:
[p2_burst_sequence_verification.md](p2_burst_sequence_verification.md).


## October 20: second-allocation quote-refresh halt fixed

The 20:12 Dhaka OPEN GOLD SELLS filled allocation 1, then SL20 recalculation
changed allocation 2's reservation contract and raised P2_GROUP_REQUEST_CHANGED.
Fixed NativeGroups.refresh_unsent / NativeBroker.prepare_pair to rebind only a
verified never-attempted second leg under locks; sent requests and settings stay
unchanged. New moving-quote reproduction failed before the repair; 207 regression
tests passed afterward. Real read-only inspection and resume passed at20:42Dhaka:
21 historical attempts, zero open/pending, equity398.92, no orders sent. Latest
first allocation closed for-39.63; this is not today's total. Halt cleared;
controller LEFT STOPPED/READY_TO_START. Resume already run; owner can start ONE
controller with the standard run command. Do not repeat migrations.

Phase2.3e/f repair;2.1-2.2 operational acceptance and the separate3.2 bounded
research extension remain. Cause, exact commands, changed functions and test
coverage: [p2_group_quote_refresh_fix.md](p2_group_quote_refresh_fix.md).

## October 20: Phase 3.2 tied-quote invariance study completed

Implemented and ran `python -m trading_app.services.p2_exit_ties` on the same72
broker-only setups. New separate dataset:312 decisions,281 resolved/31 censored
labels versus124/56/68 previously. All56 original resolved labels and features
preserved exactly. No sorting or guessed sequence:3,292 of5,815 conflicting groups
certified order invariant;2,523 conservatively blocked (full-window counts, not
trade losses). Original datasets/reports and saved demo settings hashes unchanged.

63 distinct tests passed (14 new,49 adjacent); real saved-data report inspected.
No MT5, Telegram, controller, orders, settings changes, fitting or P1 work.
Capacity:train pre/post30/17, validation11/6, evaluation10/5. Five of six floors
pass; post-TP1 evaluation remains5 short of10. NOT_READY is not a trading result.
Report:data/p2/reports/exit_ties/index.html. Details/commands/full phase status:
[p2_exit_ties.md](p2_exit_ties.md).

Next finite3.2 implementation: freeze one additional separate development block,
October14 00:10 toOctober20 00:10Dhaka, exclusive end; max1,728 five-minute pages,
5million ticks,100MiB. Keep prior splits and thresholds; no claim of untouched
final test. Count capacity once, then protocol/fitting if ready or INCONCLUSIVE
without automatic extension.2.1-2.2 operational acceptance remains independent.

## October 20: Phase 2.3f full P2 reliability verification

Owner requested thorough crash/continuation tests before demo observation.
Added five mixed lifecycle/fault tests: ten cycles /40 fake allocations, short
OPEN/details/EXTRA, targeted SL changes, TP1/runner/TP2 closes, restart/dedup and
subsequent entry; transient post-fill history failure, ticket-history fallback,
monitor outage recovery, and uncertain-second-fill halt without resend.

ACTUALLY RUN:1,512 distinct P2 tests passed after bounded/resumed execution and
targeted reruns; discovery cross-check found zero missing/unresolved cases.
Fixed one stale test assertion (acceptance version5 ->10). A test-temp location
caused a diagnostic-path assertion failure; isolated rerun passed all51 recorder
tests. No production execution defect was demonstrated; no runtime behavior,
risk setting or controller state changed. Saved settings hash unchanged.

Details/limits/commands: [p2_reliability_verification.md](p2_reliability_verification.md).
Evidence: data/p2/reliability_verified_summary.json and its five test logs.
Initial test folders nested under data/p2 routed injected error diagnostics into
application logs; preserve them but do not mistake test-time faults for orders.
Use normal system temp or data/reliability_test_temp for future test isolation.

2.3f gained regression evidence;2.1-2.2 actual ten-day acceptance still remains.
Unknown fills still intentionally halt rather than resend. Zero-crash/all-wording
coverage is not promised. Next research implementation remains3.2 tied-quote
ordering/outcome ambiguity; no new strategy or ML activation in this task.

## October 20: Phase 3.2 activity split and path-censor diagnosis

Implemented and ran the separate saved-file audit `python -m
trading_app.services.p2_exit_activity`. Details, full phase status and commands:
[p2_exit_activity.md](p2_exit_activity.md). Report:
`data/p2/reports/exit_activity/index.html`.

Actual result: 72 broker-only setups / 124 decision rows, NOT_READY. Availability
split increases validation nonempty pages from 34 to 380. Resolved independent
pre/post-TP1 setups: train9/6, validation3/4, evaluation3/1; floors remain10/5/10
per stage. Among56 CENSORED_PREFIX episodes, first defects were53 differing quotes
at the same millisecond and3 gaps over5seconds. These are not losing-trade counts
and do not establish bad broker data. No labels were changed.

31 tests passed (8 new plus adjacent capacity/dataset suites). Original v1 report,
source dataset report and saved demo settings hashes unchanged. Zero fits/orders;
no controller command or MT5 call. This is previously inspected development data,
not an untouched test. Next finite Phase3.2 package: investigate tied-quote order
and outcome invariance, test ambiguous entry/exit sequences, then publish a
separate versioned label/capacity result. Do not relax criteria to obtain a pass.
Phase2 operational acceptance continues separately; this does not enable ML.

## October 20: SL20/skip30 policy and expired-limit source repair

Owner confirmed: keep SL distances up to20, cap greater-than20/below30 to20,
and skip30 or more. New signed policy SL20_SKIP30_V1 replaces the old USD50
cap through the existing stopped/flat migration; equity tiers remain unchanged.
Market plans use executable quotes, LIMIT plans their limit price, later details
actual fills. TP targets remain unchanged. Oversized later details preserve the
already-open trade's protection. No automatic replay of today's rejected signals.

Phase2.3b/c/e/f: repaired verified expired/cancelled LIMIT source binding and
implemented/tested the distance policy. Three historical expired allocations in
two groups had no retained source; they must not block unrelated new messages.
Unknown history still blocks. 2.1-2.2 operational acceptance remains, and Phase3
causal dataset/protocol work remains separate. P1 is unchanged.

See [p2_stop_distance_policy.md](p2_stop_distance_policy.md) for exact boundaries,
changed files, commands and the final executed verification/activation result.
No .env changes. Do not mistake compiled code for the policy loaded by a running
process. Owner explicitly authorized stopping, migrating, then leaving stopped.

ACTUALLY RUN:166 regression tests passed;161/161 acceptance cases;780-message
replay160/160 reviewed,620unlabelled,0halts. Counts overlap; no profitability proof.
Owner-authorized stop and no-order migration completed18:36Dhaka:SL20_SKIP30_V1
and EQUITY_TIERS_V1 are now SAVED/APPLIED. Broker checkedUSD438.55 equity,0open,
0pending.20 historical requests unchanged; signed bindings verified. No halt
present, no orders sent, controller LEFT STOPPED. Account report refreshed.
Owner can run p2_demo_run run with the documented terminal path; do not repeat
migration. Status fields from the last stopped run remain historical until start.

## October 20: explicit provisional hedges (Phase 2.3b/e/f)

The retained October12 sequence contained an explicit SELL hedge while keeping
BUY positions open. Two implementation gaps are repaired: the opposite HOLD no
longer conflicts with the new hedge direction, and a directional OPEN + HEDGE
message can enter using the approved provisional protection before details arrive.
It requires a unique owned opposite original group (or an exact applicable reply).
Later details/TP1/TP2 closes stay bound to the hedge; original exposure is retained.
HOLD cancels its older unsent conditional close, but not an uncertain/failed send.
No direction is inferred from a hedge announcement alone. Sizing, group capacity,
funding and risk policy are unchanged; no production migration/start/stop/orders.

Next remaining2.3 work: reviewed two-week sequence coverage and demonstrated gaps;
this fixes a specific native execution case, not universal language coverage.
2.1-2.2 actual operational acceptance remains separate. Phase3 data/protocol work
can proceed alongside it;4 bounded ML,5shadow,6model demo,7hosting/API,8multi-user,
9real-money release remain as recorded. Phase1 implementation is complete.
See p2_provisional_entries.md for behavior, executed tests and limits, and
p2_demo_operator_guide.md for start/status/stop/recovery commands.

ACTUALLY RUN:122 affected regression tests passed; workflow-acceptance-9
153/153 passed; saved-week780messages,160/160 reviewed expectations,620unlabelled,
0halt rows. Source-bound acceptance gate and diff checks passed. Counts overlap;
no actual orders/profitability result. Fingerprint:
6cfda4aacbc79c73a62ba249299859e8ddda952ec33ac9317e796082b4a94f26.
Status inspected12:09:15UTC:CONNECTED_IDLE,heartbeat0.6s,no error,0positions/
0pending,legacy0.02/USD50,no hedge-policy field. Historical snapshot; owner restart
is needed to load this code, and equity migration remains separate. No production
start/stop/resume/configure command was run. Logs: data/p2/hedge_*.log (ignored).


## October 20: reviewed short-call wording repaired (Phase 2.3a/b/f)

Inspected the saved October12-16 source and surrounding messages for32 rejected
rows containing action terms. Four explicit opening instructions were missed:
NOW OPEN GOLD SELLS, Open again gold sells, and OPEN calls preceded by the exact
reviewed lead-ins Anyways / New scalp. Grammar channel-workflow-6 now supports
these variants (both directions). Unknown conditions/negations remain whole-message
rejections. AGAIN means a new independent idea, not an implicit close or hedge;
existing two-group and broker checks still apply. Nine malformed/invalid contracts
and19 commentary/retrospective/unsupported claims remain non-executable.

The latest private expectation manifest is
`data/p2/reports/week_workflow_expectations_short_calls_20261020.json`:160 reviewed
messages,620 unlabelled out of780. This targeted review is NOT complete two-week
coverage. No source message bodies were added to Git. Tests verify short call ->
same-position details -> TP1 close/runner protection -> TP2 close, duplicate
receipts, next opposite entry, AGAIN while a group remains open, and capacity.

No trading start/stop, orders, configuration migration, risk, .env or P1 changes.
Saved status inspected11:52:36UTC:CONNECTED_IDLE,heartbeat age0.2s,no error,
0positions/0pending,old grammar5 and legacy0.02/USD50 settings. This is a snapshot.
The running process must be restarted by the owner to load grammar6; the approved
equity policy separately requires the stopped/flat migration in p2_equity_sizing.md.
Do not run a second controller. Operational commands: p2_demo_operator_guide.md.

Implemented now:2.3a interpretation repair,2.3b existing detail/reply linkage used,
2.3f regression coverage. Existing2.3c/d/e protection/management/concurrency remain.
Remaining2.3:available two-week reviewed sequence coverage and demonstrated gaps;
no claim of universal comprehension or full Phase2 completion.2.1-2.2 actual
10-active-day acceptance remains separate. Phase3.1/3.2 causal-data capacity and
protocol work can continue alongside observation; Phase4 bounded experiments,
5model shadow,6model demo,7hosting/API,8multi-user,9real-money release remain.
Phase1 pending-entry implementation is complete. No new ML fits or profit result.

ACTUALLY RUN:87 affected regression tests passed; final workflow-acceptance-8
143/143 passed; saved-week replay780messages,160/160 reviewed expectations,
620unlabelled,0halt rows. Matching source digest
`d8800a0f9ee86459a18bb5f06520591401a19f441d440bb248f3bef05a9d59c4`.
Source-bound acceptance gate and git diff --check passed. Counts overlap.
Week fake execution sent6 entry calls/4 management calls; many rows were blocked
by fixture capacity/risk. This is not a simulation of every signal's P&L or proof
that all780 messages were understood. No actual orders were sent.


## October 20: owner equity-sizing revision and finite Phase 2 completion scope

Owner replaced fixed sizing and the fixed USD50 risk cap with equity tiers and
provider SL geometry. Per TP allocation: below100=0.01;100=0.02;600=0.03;
800=0.04;1000=0.05;1500=0.06;2000=0.08;3000=0.10;5000=0.12;
6000=0.15;8000=0.18;10000+=0.25 lots (USD thresholds inclusive).
Each signal has TWO allocations; total volume is twice the tier. Freeze equity
and volume per new signal; downgrade on a later signal if equity falls. Do not
resize existing positions or multiply the tier on DOUBLE LOTSIZE messages.
Actual provider SL is retained; a usual 20-price-unit distance is not a USD loss
limit and does not mandate a 20-unit stop on every signal. Native lot-step,
margin, account ownership, freshness and group-capacity checks remain.

Phase2.3a-f remaining work: reviewed full-sequence coverage and demonstrated
interpretation/linking repairs; provider-detail SL amendments; versioned sizing
and safe activation; integrated native/failure tests. No LLM installation is
required for the known workflow. An LLM is conditional on measured unresolved
language gaps, not a prerequisite and never an order sender. No market ML in
this execution work. Phase2.1-2.2 is the separate 10-active-day operational
review and can run alongside Phase3 data/protocol preparation. Do not mark
operational acceptance complete from offline tests or claim universal wording
coverage. Phases1 and3-9 retain the published roadmap scope.

Sizing/protection code and fake-broker tests are implemented. Production migration
is NOT applied. Owner selected temporary SL20 / TP1 5 / TP2 10 price units.
Current implementation/activation evidence is recorded in p2_equity_sizing.md.
This notice authorizes no controller start or broker order. Existing signed
runtime settings remain authoritative until a tested stopped-account migration;
do not hand-edit approvals or ledgers to enable the policy.


## October 20: Phase3.1–3.2 source catch-up and exit capacity

Completed the original Oct4–14 Dhaka registered window:2880pages,1601715ticks,
25007562bytes,WINDOW_QUERIED. Added805290ticks; no date extension or re-registration.
Sandbox MT5 connection failed; bounded host read-only catch-up succeeded. No
trading stop/start/order/risk/.env/P1 change; no background collector left running.
Actual assembly:72 broker-only setups,124decisions,56resolved/68censored labels.
Capacity NOT_READY:resolved pre/post setups train10/7,validation0/1,evaluation4/2.
Fixed calendar validation is mostly weekend (34/576 nonempty pages);56 paths have
CENSORED_PREFIX. These are not VIP trade counts or account profits. No new fits.
Frozen capacity checks count independent episodes,not repeated rows; hash/causality
checks,full-horizon splits/embargoes and unknown labels preserved.23/23 tests pass.

Next existing3.2:market-activity-aware chronological protocol from availability
metadata plus censored-path diagnosis,without rewriting this v1 conclusion or
claiming untouched evaluation.4 fitting stays bounded and conditional on data;
previous four-fit run remains closed/no deployable edge.2.3a–f implemented;
2.1–2.2 actual demo observation continues;5–6 conditional,7hosting/API,8multi-user,
9real-money pending. Full commands/results: [p2_exit_capacity.md](p2_exit_capacity.md).

Final source-bound evidence:119/119 fixed cases,128/128 reviewed week expectations
(780total,652unlabelled,0halts),fingerprints matched. Final15:20Dhaka demo status
fresh/CONNECTED_IDLE/noerror;0.02allocation,2groups,USD50 cap unchanged.

## October 20: current-release observation window registered (Phase 2.1–2.2)

Implemented a separate signed prospective window in acceptance_current. Actual
registration: 2026-10-20 08:57:33.187234 UTC /14:57:33 Dhaka. Repeating begin and
normal controller restarts preserve the start/samples; no backdating/reset option.
Settings/policy/account changes require review; old release statuses earn no
health credit. Earlier results stay in acceptance_dynamic. Legacy open exposure
and account-wide integrity faults still block acceptance; no old fault was cleared.

Actual refresh14:59Dhaka: controller healthy and waiting for inline validation,
one sampled date (not a full day),0 new attempts/closed pairs,$0 new-window net,
no detected integrity issues,INSUFFICIENT_OBSERVATIONS. Repeated begin verified
old report files and signed window byte-for-byte unchanged. No MT5 inquiry,
trading start/stop, orders, risk/settings/.env/P1 changes. Watcher not left running.

Next: owner runs acceptance reporter with --current --watch beside the existing
controller; observe/reconcile10 active trading days and review rather than assume
success. 2.3a–f supported implementation complete;2.1–2.2 acceptance remains.
3 dataset quality, bounded4 follow-up, conditional5–6,7hosting/API,8multi-user,
9real-money release remain. No new prerequisites to start supported demo trading.
Commands/results: [p2_current_observation_window.md](p2_current_observation_window.md).

ACTUALLY RUN:56/56 focused tests,119/119 fixed workflow checks,128/128 reviewed
week expectations (780total/652unlabelled,0halts). Fake execution only.

## October 20: Phase 2.1–2.2 observation readiness corrected

The owner-started signal-risk-5 controller has a fresh heartbeat, connected
Telegram, good quotes and no error in the inspected saved status. No agent start,
stop, resume, broker call, order or risk/settings change occurred. Acceptance
reporting now recognizes READY_FOR_SIGNAL_VALIDATION while preserving
orders_enabled=false: the next eligible receipt can validate and execute in one
cycle. Old controller versions and stale/mismatched settings cannot earn that credit.

Actual refreshed report: one sampled date (not a complete test day); overall FAIL
still reflects the September30 window's DECISION_SETTINGS_MISMATCH and other
missing/legacy evidence. Five old completed pairs are not new-release results.
Do not clear old evidence or infer acceptance from a current healthy heartbeat.
Next remains actual 2.1–2.2 observation/reconciliation over 10 active trading days,
with release/settings-window separation before certification. 2.3a–f supported
implementation complete; 3 data quality, bounded 4 follow-up, conditional 5–6,
7 hosting, 8 multi-user and 9 real-money gates remain as documented.

Details, commands and test results: [p2_observation_readiness_20261020.md](p2_observation_readiness_20261020.md).

ACTUALLY RUN: 41/41 focused tests;119/119 fixed workflow cases;128/128 reviewed
week expectations (780 total,652 unlabelled),0 halt rows. Fake execution only.
Saved acceptance page refreshed; no trading/runtime policy changed.

## October 19: first-signal correction — Phase 2.3f

**READY TO START DEMO TRADING for the supported signal workflow — Phase 2.3f is complete.**
Start only after saved-fault recovery returns P2_DEMO_RESTART_CHECK_PASSED.
The first eligible signal now validates and can execute in the same cycle.
Actual demo observation (2.1–2.2) remains; this is not a profitability claim.

ACTUALLY RUN: 463/463 affected regression tests passed (98.516s); fixed acceptance
119/119 passed; retained Oct12–16 replay processed780 messages,128/128 reviewed
expectations passed,652 unlabelled,0 halt rows. Counts overlap. Fake brokers and
invented quotes/receipts only; no actual orders or new trading-outcome conclusion.

The deliberate rehearsal-only first-signal return has been removed. The first
eligible fresh signal is validated and can execute in the same cycle, through
normal account, risk, quote, freshness and idempotency checks. Failed validation
sends nothing; later success does not replay an earlier rejected receipt.

Approved 0.02 per target, two-group capacity and USD50 aggregate gross-risk cap
are unchanged. No trading start, production resume, halt clearing, real orders,
MT5 connection, .env change or P1 work occurred in this correction.

Current commands and startup meaning: [p2_demo_operator_guide.md](p2_demo_operator_guide.md).
Implementation, final test evidence and phase table:
[p2_first_signal_completion_20261019.md](p2_first_signal_completion_20261019.md).
Earlier notices saying the first signal is deliberately sacrificed are superseded.

## October 19: approved workflow configured; owner start remains

**2.3e–2.3f supported-workflow implementation, offline checks and account
configuration are complete. No trading started or orders sent.** Owner approval
of overlap and 0.02 per target is already given; do not ask for it again.

Saved: 0.02 TP1 + 0.02 TP2 = 0.04 per signal; maximum 2 simultaneous groups; one
explicit linked child per original; unchanged USD50 account-wide gross-risk cap.
Close-before-entry verifies every required close target before the next complete
entry, including a recognized close prefix + full signal in one message. Failed
replacement does not poison later unrelated ideas. Unknown wording/references stay
blocked; no universal message-understanding or profitability claim.

ACTUALLY RUN: 432 affected regression tests passed (before the final dependency
scope refinement); final 110/110 fixed acceptance checks passed on current source,
including 16 dependency and 8 migration tests. Full retained Oct12–16 sequence:
780 messages, 128/128 reviewed expectations passed, 652 unlabelled, 0 halt rows.
Invented quotes/receipts, 4 fake entries and 2 fake management calls: plumbing evidence,
not historical profits, eligibility or complete comprehension. Counts overlap.

`configure-approved --lots-per-allocation 0.02 --max-groups 2` APPLIED at
22:35:34 Dhaka; post-migration read-only recovery PASSED 22:35:45 (16:35:45UTC).
Balance/equity 438.55, 0 positions / 0 pending. All 20 original order requests and account
anchors verified preserved. Signed local migration backup is ignored runtime data.
Original halt retained; no original resume/clear/start, broker order or .env edits.
The initial sandbox regression run hit an asyncio socketpair timeout; the bounded
outside-sandbox fake suite passed. P1 dirty work and recorded next step preserved.

NEXT 2.1–2.2: owner runs `resume`, waits for P2_DEMO_RESTART_CHECK_PASSED, then ONE
continuous `run`. The first qualifying fresh signal after sizing changes remains
no-order rehearsal; later eligible signals execute. Do not run the old 0.01-lot
adoption/digest or repeat completed configuration. Instructions and all commands:
[p2_demo_operator_guide.md](p2_demo_operator_guide.md). Details, files and tests:
[p2_workflow_completion_20261019.md](p2_workflow_completion_20261019.md).

Remaining roadmap: 3.1–3.2 causal exit data/experiment quality;4.1–4.2 prior bounded
ML run found no deployable edge;5–6 conditional recommendation/shadow/model-demo;
7 hosting;8 multi-user;9 separately approved real-money readiness. These are not
new prerequisites for beginning the supported signal-driven demo observation.
Older conflicting notices below are historical.

## October 19: concurrent workflow implemented through 2.3f; activation pending

**Code/offline acceptance for the supported concurrent workflow is complete.
NOT YET ACTIVATED on the owner's account: the proposed two-group policy awaits
approval. No trading started, orders sent, original halt cleared or risk/size changed.**

2.3e now links explicit hedge/add-on context to a uniquely owned original parent,
retains that parent and persists both allocations' lineage/reservations. A bounded
prepare/adopt command preserves old journals and publishes a signed policy last.
2.3f: 86/86 fixed acceptance checks passed; all780 saved October12–16 messages
received fake execution decisions without halt/duplicate side effects;128/128
reviewed expectations passed,652 unlabelled. This is engineering evidence, not
market replay/profitability or guaranteed channel comprehension. The weekly harness
used invented quotes/receipts; it opened two fake pairs, with54 risk-limit skips.
408 affected regression tests passed; final linked14 and activation9 tests passed
(overlapping counts). No ML/P1 changes or new strategy conclusion.

Read-only MT5 preparation passed12:55:29UTC (18:55:29Dhaka): equity/balance438.55,
0positions/0pending,20tracked attempts. Original journals/halt unchanged; four
partial historical pairs settled only in copies. Existing management/pending policies
present. Proposed activation: max2groups,0.01lot per allocation,existing USD50
aggregate risk unchanged,one explicit child per original. Owner approval pending.

NEXT: owner approves/adopts the concrete policy, then current resume reconciliation
and one continuous demo start by the owner. Phase2.1–2.2 actual observation follows;
no further abstract build phase is inserted. Full results, limits, phase table and
file/function explanations: [p2_workflow_completion_20261019.md](p2_workflow_completion_20261019.md).
Clear single operating guide: [p2_demo_operator_guide.md](p2_demo_operator_guide.md).
Earlier notices below are historical and superseded where inconsistent.


## October 19: independent concurrent groups implemented, NOT activated

**NOT READY FOR THE FULL INTENDED DEMO WORKFLOW. Keep the controller stopped.**
Phase2.3e now supports independent concurrent market and LIMIT groups through the
real engine/native adapter, with account-wide reservations and existing risk cap.
2.3b–d management is tested across groups: older/newer replies, SL/TP changes,
runner protection and explicit baskets. Unknown/foreign exposure blocks entry.
Capacity rejection does not halt existing management; duplicates/restart do not
resend. Default remains one group; no owner settings/approvals/journals changed.

ACTUALLY RUN:345 affected fake-broker tests passed; the final new concurrency suite
passed18 tests (overlapping, not additive). No real broker/Telegram access, orders,
resume/start/stop, halt clearing, .env changes, ML fits or P1 work this turn.
NEXT2.3e: explicit hedge/add-on parent linkage/execution and safe signed-policy
adoption/migration. Then2.3f full overlapping-week acceptance;2.1–2.2 actual
operation only after readiness and explicit start authorization. No generic report
or further ML experiment substitutes for those remaining execution requirements.
Files/functions, exact commands, evidence and full subphase status:
[p2_concurrent_groups_20261019.md](p2_concurrent_groups_20261019.md).


## October 19 correction: intended channel workflow is NOT complete

**NOT READY FOR THE OWNER'S INTENDED DEMO WORKFLOW. Keep the controller stopped.**
This supersedes the earlier next-step instruction to resume/start for operational
acceptance. The previous 46-case pass covers supported single-pair behavior only;
it does not complete the requested overlapping-signal workflow.

### Next implementation: Phase 2.3e, with 2.3b–d integration

1. Maintain independent durable trade groups for overlapping initial signals,
   with provider/source identity, original and correction references, allocation
   ownership, broker tickets, pending/fill/close state and lineage for add-ons/hedges.
2. Route close/hold/SL/TP instructions to the correct group and allocation. Prefer
   exact replies and explicit references; do not blindly target the newest trade.
   Ambiguous references must remain visible and blocked rather than guessing.
3. Support reviewed explicit hedge/add-on instructions through normal entry and
   reservation checks. An opposite hedge must not accidentally close/replace the
   original group. Do not infer an entry from commentary or incomplete instructions.
4. Enforce account-wide exposure, margin and reserved risk across all groups before
   each send. Identify every current single-pair blocker. Do not silently raise
   risk, lot or exposure settings, or credit a hedge as eliminating gross risk.
   If a saved one-group cap prevents concurrency, document the exact constraint
   and prepare a concrete reviewed policy change before requesting approval.
   Code support alone cannot be called ready while approved settings block it.

### Phase 2.3f: intended-workflow acceptance (still outstanding)

Test the full saved October12–16 message sequences, not just isolated phrases,
covering overlapping groups, hedge/add-on lineage, linked management, pending-fill
races, partial fills, duplicate/revised messages, disconnects and restart. Include
fake-broker execution assertions and per-message reasons for actions/rejections.
Report supported versus blocked messages separately; unlabelled messages are not
accuracy evidence. Passing old tests is regression evidence, not completion.

**Say READY FOR YOUR INTENDED DEMO WORKFLOW only after these behaviors pass and
approved settings permit the intended supported concurrency.** List remaining
language/policy limits clearly; this is not a promise to act on every message.
Then seek explicit restart instruction, reconcile against current MT5 state, and
start the Phase2.1–2.2 observed operational acceptance. Actual broker verification
remains separate from offline readiness. No trading starts from a plan update.

Phases3–6 (causal data, bounded ML, recommendation/shadow and ML demo),7 hosting,
8 multi-user and9 live release retain their gates. ML does not replace explicit
management routing or deterministic execution/risk controls. P1 is unchanged.

This update changes documentation only: no runtime implementation, tests, orders,
halt clearing, risk/approval changes or .env edits were performed for this correction.


## October 19, 17:55 Dhaka: actual recovery inspection PASSED

After the owner opened MT5, the bounded read-only check passed outside the sandbox
(the sandboxed attempt timed out). Broker snapshot: balance/equity USD438.55,
0 positions, 0 pending orders, 20 tracked attempts. Four historical partial pairs
were retired ONLY in temporary copies. Original journals unchanged, saved halt
still present, zero orders. `recovery-status` and the saved JSON were inspected;
no scratch directories remained. This is timestamped evidence, not live monitoring.

Phase 2.1–2.2 broker inspection is complete; production resume/start and observed
operational acceptance remain. Next, after explicit restart authorization: fresh
`p2_demo_run resume`, then a separate run only after recovery passes. No risk,
size, approval or .env changes. Earlier notes saying MT5 was unavailable describe
initial state, superseded by this check. Details/commands/phases:
[p2_recovery_inspection_20261019.md](p2_recovery_inspection_20261019.md).


## October 19: non-mutating recovery inspection implemented

Phase 2.1–2.2 now includes `p2_demo_account recovery-check` / `recovery-status`.
The existing recovery checks run on temporary ledger/approval copies; original
halts and journals remain unchanged. Native submission is forbidden. This is a
point-in-time diagnostic, not restart authorization. The existing `resume` can
still clear a halt after its own successful reconciliation.

ACTUALLY RUN: 79 affected fake-broker regression tests passed; new inspection
suite passed 12 tests including timeout cleanup (overlapping, not additive).
Saved controller status was inspected: October16 FAILED/HALTED, not current facts.
No MT5 process visible; real recovery-check awaits the owner's connected terminal.
No trading start, orders, halt clearing, risk/approval/.env change, ML fits or P1 work.
NEXT remains 2.1–2.2: actual read-only broker check, then observed operation after
explicit restart authorization. Full commands, failures, files and phase table:
[p2_recovery_inspection_20261019.md](p2_recovery_inspection_20261019.md).


## October 19: supported workflow acceptance checkpoint complete

Phase 2.3f now has a repeatable 46-case offline acceptance matrix: 46 passed.
Three new combined sequences expose 17 expected/actual steps across correction,
SL/TP amendment, early close, waiting, restart and duplicate handling. Three
unsupported-instruction guard cases are explicitly distinguished from implemented
features. The focused acceptance/report suite also passed 15 tests (four new);
these overlap the matrix and are not 61 distinct tests.

No trading behavior, risk, size, approval or .env changes; no MT5/Telegram access,
orders, start/stop, halt reset, ML fit or P1 changes. Saved broker discrepancy is
still unreconciled; current exposure unknown. Weekly replay was not rerun.
NEXT: read-only broker reconciliation, then observed 2.1–2.2 operational acceptance
following an explicit start instruction. Offline completion is not broker acceptance.
Commands, changed functions, limits and full phase/subphase status:
[p2_sequence_acceptance_20261019.md](p2_sequence_acceptance_20261019.md).


## October 19: actual-entry exit triggers implemented

Phase 2.3c-d (plus interpretation/testing): explicit CLOSE AT ENTRY now uses each
allocation's actual confirmed fill. BUY requires bid >= fill; SELL requires ask
<= fill. Check before/after preflight; poll only unsent triggers until the ORIGINAL
deadline. Duplicate/restart/revision/stop safeguards remain. AROUND ENTRY still has
no inferred tolerance; no longer lifetime, concurrent hedge or risk change.
Grammar channel-workflow-4. Native broker is still the only order sender.

ACTUALLY RUN: 361 affected fake-broker tests passed in 56.691s (18 new); all 780
saved posts replayed, 128 reviewed checks passed. Five inspected AT-entry labels
were versioned separately; old labels/source preserved. Conditions: 5 AT, 5 AROUND,
1 explicit band. These are messages, not filled trades or profits. No MT5/Telegram
connection, orders, start/stop/recovery, .env/approval/risk change, ML fits or P1 work.
Saved partial-fill/missing-stop discrepancy remains unreconciled; current exposure
not queried. Dynamic operational acceptance still pending.

NEXT Phase 2.3f: integrated supported-sequence execution acceptance with explicit
unsupported-instruction inventory. Vague tolerance/extended-lifetime choices stay
separate; actual broker reconciliation is required before operational restart.
Full functions, tests, commands and phase table:
[p2_entry_exits_20261019.md](p2_entry_exits_20261019.md).

## October 19 follow-up: corrected entry and ownership implemented

Phase2.3a-d: a uniquely replied SL correction to a rejected geometry signal can
now use the ordinary entry path, preserving original signal identity, publication
AND receipt deadlines. Both sources must be fresh unedited NEW receipts in the
same healthy session; rehearsal/outage/halt/backfill originals cannot be revived.
The engine persists both source revisions/contract digest before sending. Later
management links to the original/correction; duplicates never create another pair.
A newer skipped corrected idea cannot redirect its close onto an older owned trade.
The previous correction-review-only limitation now applies to OFFLINE historical
replay, not this guarded runtime path. No new timeout/tolerance/risk setting.

ACTUALLY RUN:343 affected fake-broker tests passed in53.508s, including26 new tests;
saved780-message week replay:128/128 reviewed checks,0 failures,1 historical
correction proposal,0 orders. No MT5/Telegram connection, controller start/stop,
halt clearing, risk/approval/.env changes, ML fits or P1 changes. Current account
exposure not queried; saved partial-fill/missing-stop discrepancy remains unreconciled.
No new trading outcome/profitability conclusion. Dynamic operational acceptance pending.

NEXT Phase2.3c-f: resolve conditional-exit lifetime/entry-relative tolerance semantics
and full-sequence execution acceptance; reconcile broker fault separately before
restart. All files/functions, tests, commands and full phase/subphase status:
[p2_corrected_entries_20261019.md](p2_corrected_entries_20261019.md).

## October 19 P2 update: exact-range exits and correction proposals

Phase 2.3a-d continues; this is not a new research phase. Explicit numeric close
ranges now wait for the executable bid/ask within the ORIGINAL instruction deadline,
recheck after native preflight and use frozen owned targets. Restart, expiry,
changed source or a superseding instruction cancels unsent waits. No new timeout,
price tolerance, risk limit or lot size was chosen. Vague entry-relative exits,
simultaneous hedges/add-ons and corrected initial-entry execution remain unfinished.
Exact-reply SL corrections now produce fully reparsed, provenance-preserving
REVIEW-ONLY contracts; they do not become fresh entries. Grammar: channel-workflow-3.

ACTUALLY RUN: 317 affected fake-broker tests passed (21 new), plus all 780 saved
Oct12-16 posts replayed with 128/128 reviewed checks passing. One correction proposal
(16993 replying to 16991, SL4163) was inspected; original source time preserved.
No MT5/Telegram connection, orders, controller start/stop, halt clearing, ML fits,
.env/approval/risk changes or P1 work. The saved partial-fill/missing-stop discrepancy
is still unreconciled; current broker exposure was not queried. This is no trading
or profitability result. Monitoring/reporting operational acceptance remains pending.

NEXT Phase2.3: integrate uniquely corrected entries through normal age/dedup/risk
and ownership checks, finish conditional-exit tolerance/lifetime semantics, then
sequence execution acceptance. Broker reconciliation is separate before restart.
Full files/functions, tests, commands, limitations and ALL phase/subphase statuses:
[p2_conditional_exits_20261019.md](p2_conditional_exits_20261019.md).

## Actual prospective broker data verified — 8 October 2026

Phase3.2 actual read-only acquisition/assembly now run successfully after owner
opened MT5. Saved1291 pages,796425ticks,4598 assembled M1bars,12230946bytes;
370empty pages include closures. Actual ticks Oct5 04:01:30.476–Oct8 11:44:58.904
Asia/Dhaka. Checkpoint Oct8 11:45; original Oct4–14 registration unchanged.
Relative alignment2756/2756 minutes matched atzero offset; absoluteUTC unverified.
35independent setups:20with decisions,14none,1pending;59decision points,
18resolved comparisons across8setups,41censored. PRE48rows/12resolved/6setups;
POST11rows/6resolved/5setups(overlap). Hindsight gross labels,not dollars/winrate.
No deployable ML conclusion,new fits,orders or demo policy changes.
CLI fixes: safe saved cause/checkpoint/recovery printed on failure;constructor
failure persisted;collect --batches supports bounded catch-up without watch sleeps.
19collector tests pass (6new). Sandbox temp-directory/MT5 access failed; fake tests
and actual read-only collection succeeded outside sandbox. Not a requirement for
owner administrator rights. All output hashes,59IDs and chronology inspected.
ALREADY RUN: collect --pages12 --batches120 --hours0.166667 (exact syntax in guide),
p2_prospective_dataset and p2_prospective_market status. State caught-up
WAITING_FOR_CLOSED_PAGE,error null. This task left no background collector running.
NEW owner ongoing action:existing watch --hours8 in separate terminal;registered
window ends Oct14 00:10 Dhaka. No re-registration/re-download of saved pages needed.
Full results,all commands,functions,failure meanings and phase/subphase table:
[p2_prospective_verification_20261008.md](p2_prospective_verification_20261008.md).
Changed:services/p2_prospective_market.py failure_code/failure_summary/worker/main;
tests/test_p2_prospective_market.py. Saved report:data/p2/reports/prospective_dataset/
index.html;inspection_20261008.json;source under data/p2/market/prospective_exit_v1/.
No .env/dependency/risk/sizing/approval/P1 changes. Both broker blocks preserved.
NEXT existing3.2:continue registered window,refresh/review resolved coverage at end,
not another prep module or model search on8setups. 2.1/2.2 operational demo evidence
continues independently;4.1/4.2 old bounded experiment done;5–9 conditional/pending.

## Prospective exit dataset assembler — 7 October 2026

Phase3.2 assembler implemented: committed page-prefix snapshots,earliest candle
versions without retroactive warmup gap repair,registered-window-only causal
setups,fixed120-minute reservations,relative alignment gate,full-horizon maturity,
existing pre/post-TP1 close/HOLD labels with cross-page censoring. Decisions and
outcomes separate; actual retrieval timestamps preserved; no live-receipt claim.
Immutable content-addressed snapshots append with source growth; old snapshots
preserved. No new splits/training/ML promotion or changes to frozen exit rules.
ACTUALLY RUN: python -m trading_app.services.p2_prospective_dataset
Real source status REGISTERED,zero pages/ticks; report WAITING_FOR_SOURCE_DATA,
zero decisions/labels/orders/fits. Report/cache/output hashes verified. This is
not a new financial result; previous four-fit conclusion unchanged.
56 tests passed:12 new assembler+18 dynamic exit+13 collector+13 market features.
Separate synthetic27 pages/8100ticks produced27 decisions (7pre,20post),27resolved;
alignment stubbed only in this synthetic integration fixture,not broker evidence.
No fake data joined real source. No MT5/Telegram calls,controller restart/orders,
.env/risk/sizing/approval changes. P1 work and recorded next step preserved.
Report:data/p2/reports/prospective_dataset/index.html; immutable snapshots beneath.
Functions/files: p2/prospective_dataset.py load_pages/select_registered/assemble/
build/render;services/p2_prospective_dataset.py;test_p2_prospective_dataset.py;
docs/p2_prospective_dataset_protocol.json. Exact commands,tests,failures and full
phase/subphase table: [p2_prospective_dataset.md](p2_prospective_dataset.md).
ALREADY RUN saved status: python -m trading_app.services.p2_prospective_market status
NEW owner action (not run here): existing read-only collector watch --hours8 with
MT5 connected; see guide for exact syntax. No re-registration required.
NEXT Phase3.2 actual-source verification: collect then assemble,inspect alignment/
coverage/resolved episode counts. No further generic prep module before real data.
2.1/2.2 operational acceptance remains;4.1/4.2 old bounded experiment complete;
5–9 conditional/pending. Collection/assembler code complete; real evidence pending.

## Prospective exit market collector — 4 October 2026

Phase3.2 prospective acquisition implemented: fixed future ten-calendar-day window,
closed5-minute tick+M1 pages,180-minute bar warmup,hash/checkpoint verification,
resume,retry,coverage flags,resource caps and bounded read-only watch process.
Reuses BrokerHistory/BarSource; no Telegram/P1 joins or trading functions.
Actual local registration: October4 00:10 to October14 00:10 Asia/Dhaka,
2026 (UTC Oct3 18:10 to Oct13 18:10,end exclusive). Real status REGISTERED,
zero pages/ticks: no MT5 connection or actual collection started this turn.
20 unique tests passed (13 new collector +7 bar source);13 rerun after worker
error handling change. Synthetic save/outage/resume verified3 pages/900 ticks
and archive hashes; synthetic evidence is separate, not broker/training data.
No new research fits or orders; prior four-fit result unchanged. No .env/risk/
sizing/approval changes, controller restart or current-health claim. P1 preserved.
ALREADY RUN: python -m trading_app.services.p2_prospective_market register
and python -m trading_app.services.p2_prospective_market status
NEW owner command, separate terminal, read-only NOT demo trading:
python -m trading_app.services.p2_prospective_market watch --hours 8 --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"
Ctrl+C stops only collector;restart same command resumes. One watch owner only.
Registration is idempotent,does not slide dates. Eight-hour default watch/24h max;
ends at fixed window/budget. PC/MT5/internet required;no auto-start/background task.
Source/receipt times separate;retrieval not invented live receipt;empty/gappy paths
are unknown. Complete page is not complete exit episode or training readiness.
Files: p2/prospective_market.py register/inspect/collect/compact;
services/p2_prospective_market.py bounded worker/watch;test_p2_prospective_market.py.
Runtime:data/p2/market/prospective_exit_v1/plan.json,manifest.json,pageNPZs.
Full explanation,commands,test results,failures and phase table:
[p2_prospective_market.md](p2_prospective_market.md).
NEXT development3.2: prospective exit assembler using registered archive and frozen
setup/feature/label rules,alignment and cross-page validation,causal decision/label
separation. Can build offline while data accumulates. Operational2.1/2.2 observed
demo acceptance remains;4.1/4.2 prior bounded run complete;5–9 conditional/pending.
No ML promotion or repeat tuning on the old12 evaluation setups.

## Bounded dynamic-exit ML experiment — 3 October 2026

Phase3.1/3.2 saved-data reconciliation and first Phase4.1/4.2 dynamic-exit
experiment completed: four actual fits, Ridge and depth-two tree per pre/post-TP1
stage. Independent broker-only 855 decisions/317 setups; no VIP or P1 joins.
Training uses known labels only, equal episode weights and train-only scaling;
validation selects Ridge beforeTP1/tree afterTP1. Sequential first-close replay
avoids repeated-row profit counting. All policies share resolved comparison sets.
Evaluation12/71 setups usable (59 unknown): selected mean gross advantage vs HOLD
+0.5536 ATR per original allocation; close-first baseline+0.5444. Selected better7,
worse2, tied3 versus HOLD; these are NOT profitable/losing trade counts. No dollars,
net account result or deployable ML edge established. Previously inspected history.
Fixed four-fit experiment closed without promotion or further parameter search.
31 tests passed (13 new +18 dataset). Build actually run;855 unique predictions,
1902 episode-policy records and hashes inspected; repeat cache verified, no new fits.
No MT5/Telegram calls, trading start/stop/orders, .env/risk/sizing/approval changes.
Both broker .env.example blocks and unrelated P1 changes/next step preserved.
ALREADY RUN: python -m trading_app.services.p2_exit_baselines
Report:data/p2/reports/exit_baselines/index.html. Repeats use verified cache.
Tests: python -m unittest discover -s tests -p test_p2_exit_baselines.py -q
and python -m unittest discover -s tests -p test_p2_dynamic_exit_dataset.py -q
Files/functions: p2/exit_baselines.py validate/weights/metrics/fit_candidates/replay/
build/render; services/p2_exit_baselines.py; test_p2_exit_baselines.py;
docs/p2_exit_baseline_protocol.json. Full explanation, limitations, commands,
failures and all phase/subphase statuses: [p2_exit_baselines.md](p2_exit_baselines.md).
NEXT operational2.1/2.2: observed provider-management demo reconciliation with
existing reports. Next development3.2 prospective component: bounded independent
broker-only exit-decision/quote coverage using existing collectors; no new tuning
on the same12 evaluation setups. 5.1/5.2 not activated;6–9 pending/conditional.
No need to restart a running controller for this isolated research implementation.

## Offline workflow acceptance matrix — 3 October 2026

Phase2.3f finite offline package implemented and run:33/33 fixed scenarios pass,
including3 new full message-entry-management-restart sequences;8/8 report tests
also pass (41 unique checks this turn). Two UNSUPPORTED cases verify rejection,
not implementation: explicit simultaneous hedge and future-price continuation.
One repeatable report command, isolated fake-broker worker, blocked native clients/
network, source fingerprint and failure/skip/stale-success protection. Saved JSON
inspected against current source. OFFLINE_ACCEPTANCE_PASSED; actual orders0;
operational_acceptance=PENDING. Existing513-signal financial results unchanged.
ALREADY RUN: python -m trading_app.services.p2_workflow_acceptance
Report:data/p2/reports/workflow_acceptance/index.html. Optional integrity tests:
python -m unittest discover -s tests -p test_p2_acceptance_matrix.py -q
Files/functions: p2/demo/acceptance_matrix.py (fixed cases/summary/render),
services/p2_workflow_acceptance.py (isolated runner/fingerprint/report),
tests/test_p2_acceptance_sequences.py and test_p2_acceptance_matrix.py.
Full results, commands, failure meanings and phase/subphase accounting:
[p2_workflow_acceptance.md](p2_workflow_acceptance.md).
No production execution changes, broker/Telegram connection, controller restart,
orders, .env, sizing/risk/approval changes or model training. P1 preserved.
NEXT operational2.1/2.2: observed dynamic-demo reconciliation with existing reports;
33 fake cases do not replace10 active-market-date/target10 completed-pair evidence.
Next development3.1/3.2: reconcile causal dynamic-exit dataset/readiness from eligible
saved data while observation accumulates. Phase4 remains bounded/conditional;
5–9 pending. Supported-policy offline package complete; no broad claim that all
channel workflows are supported. Current runtime health was not inspected.

## Native group admission connected — 3 October 2026

Phase2.3e: native_groups.py now joins verified native/engine ownership evidence,
calculates monetary risk/margin through broker APIs and reserves both allocations
before a native send intent. Single-pair limit and signed settings preserved.
Controller reconciliation/status exposes group_reservations. Accounting errors
block entry readiness without independently disabling valid close/SL management.
Price refresh between allocations preserved; protected contract fields stay bound.
Read-only resume can retire reservation-backed NOT_SENT allocations, never an
unknown persisted native attempt. It reconciles groups before clearing the halt.
Legacy exposure without a group store remains on existing ownership/management
checks; the next admitted new pair creates the store. No migration/start performed.
209 unique targeted tests passed (14 new adapter tests); relevant recovery suites
rerun after final changes. Includes pending/replacement/continuous/recovery cases,
pre-send disk failure, partial pairs, repricing and close/runner protection.
No actual MT5/Telegram connection, orders, downloads, controller restart, model fit,
.env or size/risk/approval edits. Historical results unchanged. P1 preserved.
ALREADY RUN: python -m unittest discover -s tests -p test_p2_native_groups.py -q
Full ten-module test command, functions/files, start/status/stop/report commands,
failures and phase accounting: [p2_native_group_admission.md](p2_native_group_admission.md).
Code: p2/demo/native_groups.py; hooks in native_broker.py/controller.py; reservation
state support in group_reservations.py; read-only recovery in engine.py/run_control.py.
NEXT existing2.3f: complete approved-policy sequence/fault acceptance matrix with
explicit unsupported hedge/conditional cases.2.1/2.2 observed dynamic acceptance
still pending;3.1/3.2 preserved;4 bounded ML and5–9 remain pending/conditional.
Simultaneous hedge/add-on execution remains disabled. Next operator controller
start loads this code; do not start a duplicate process. No current health claim.

## Durable group reservations — 3 October 2026

Phase2.3e: durable original/hedge/add-on reservation component implemented, with
account/settings/request binding, two-allocation atomic reservation, gross risk/
margin/equity gates, UNKNOWN retention and verified per-leg release. Single-group
default; explicit synthetic two-group experiment only. No controller wiring or
extra demo execution enabled. Stop tightening retains original risk until closure.
20 new tests +14 management regression tests passed. Native fake integration:
TP1 close + runner SL to entry, ledger reload, TP2 lost acknowledgement and verified
history recovery without resend. Selftest eight invented steps PASS, no orders.
ALREADY RUN: python -m trading_app.services.p2_group_reservations_selftest
Report:data/p2/reports/group_reservations/index.html (SYNTHETIC ONLY).
Tests: python -m unittest discover -s tests -p test_p2_group_reservations.py -q
and test_p2_workflow_execution.py via the same unittest command.
Functions/files: p2/demo/group_reservations.py (reserve/reconcile/exposure),
services/p2_group_reservations_selftest.py, tests/test_p2_group_reservations.py.
Full results, limitations, commands and phase accounting:
[p2_group_reservations.md](p2_group_reservations.md).
No MT5/Telegram connection, actual orders, controller start/stop, training, .env,
size/risk/approval changes. Historical study results unchanged. P1 work preserved.
NEXT existing2.3e: native evidence/admission adapter with broker-calculated risk/
margin, then2.3f full controller sequences. Production must validate normalized
proofs; this component is not a complete broker adapter or an order authorization.
2.1/2.2 observed dynamic acceptance remains;3.1/3.2 preserved;4 bounded ML pending;
5–9 pending/conditional. Extra exposure remains disabled.

## Controlled overlap scenario comparison — 3 October 2026

Phase2.3e research slice implemented: five rules at10/60/120s across all513 VIP
signals /4,008 messages /19,218,796 saved ticks, June26–September24 UTC (90days).
New service p2_controlled_scenarios, two controlled portfolio policies, shared gross
risk reservations and report. 26 tests passed (12 new,14 existing). All15 runs have
one decision per signal and peak reserve <=$50. No ML, downloads, broker connection,
orders, controller restart, .env, sizing, approvals or demo-policy changes.
Losing-only replacement net: $390.06/$365.62/$257.20; opposite replacement:
$375.84/$293.61/$291.89. Hedge/add-on gains are small/inconsistent; only1–3 extras
per run under shared cap. These are capital-unconstrained FIXED-exit comparisons,
not funded returns or tests of the new contextual close/SL workflow.28–35 accepted
paths/run retain coverage uncertainty; no conservative automatic-promotion candidate.
ALREADY RUN: python -m trading_app.services.p2_controlled_scenarios
Report:data/p2/reports/controlled_scenarios/index.html; no need to rerun unchanged.
Tests: python -m unittest discover -s tests -p test_p2_controlled_scenarios.py -q
Full changed functions, results, exact run/status/stop/report commands, failures and
phase/subphase accounting: [p2_controlled_scenarios.md](p2_controlled_scenarios.md).
Protocol: [p2_controlled_scenarios_protocol.md](p2_controlled_scenarios_protocol.md).
NEXT remains planned2.3e: durable original/hedge/add-on reservations and integrated
fake-broker replay of close/SL updates, partial failures and recovery; do not enable
extra execution from historical ranking.2.3f full sequence acceptance and2.1/2.2
observed dynamic acceptance remain.3.1/3.2 preserved;4 bounded ML still pending;
5–9 conditional/pending. P1 latest state and all unrelated edits preserved.

## Expanded direct management connected — 3 October 2026

Phase2.3c/d implementation: controller now routes supported expanded close/SL/TP
instructions through owned-allocation binding and frozen per-target actions.
Unambiguous numeric SL corrections use the new receipt; TP1 runner protection
requires actual verified TP/bot closure. Existing native approval, risk, quote,
geometry and no-widening checks remain. Explicit hedges are blocked pending2.3e;
conditional future-price continuations remain context-only, not enabled.
142 targeted tests passed, including14 new end-to-end fake-broker cases. Fault
checks cover partial close/crash, lost acknowledgement, no duplicate sends and
frozen ticket changes. Actual saved audit regenerated:122 interpreted receipts,
1 historical journal-confirmed action,0 corroborated by current saved evidence;
this is manual-review availability, NOT acceptance or a new trading outcome.
No MT5/Telegram connection, controller restart, actual orders, model fit, .env,
size/risk/approval changes. Both broker blocks and unrelated P1 work preserved.
Functions, files, exact commands and full phase accounting:
[p2_context_execution.md](p2_context_execution.md).
ALREADY RUN: `python -m trading_app.services.p2_management_audit`; report:
data/p2/reports/management_audit/index.html (now includes per-allocation outcomes).
Existing approved management policy uses new code on NEXT controller process;
no duplicate controller and no automatic restart by agent. Status exposes
management_workflow_version=CONTEXT_MANAGEMENT_1 when enabled. Existing halt
reconciliation instructions still apply. See p2_demo_operator_guide.md.
NEXT planned2.3e: hedge/add-on groups and aggregate risk policy before activation;
then2.3f full sequence acceptance and2.1/2.2 observed demo acceptance. Conditional
price triggers remain an explicit acceptance gap. Phase3 preserved; bounded
Phase4 ML follows operational repair; Phases5–9 pending/conditional. P1 unchanged.

## Owned-allocation binding implemented — 3 October 2026

Phase 2.3b: read-only ownership adapter, per-allocation selector and durable frozen
instruction targets implemented in p2/demo/workflow_binding.py. workflow.py now
retains edit time. New p2_workflow_binding_selftest command/report and 21 tests.
Full functions, commands, limitations and phase/subphase accounting:
[p2_workflow_binding.md](p2_workflow_binding.md).
Validation actually run: 72 targeted tests passed (21 new + 25 workflow + 26
management execution); six invented report examples passed; saved 227-message
replay still matches 227 reviewed expectations, including unresolved cases.
No real account inspection, MT5/Telegram connection, orders, ML or trading restart.
The adapter is NOT wired into the controller yet. Bound targets require fresh
execution preflight; no changed size/risk/approval/.env settings or broker blocks.
Command ALREADY RUN: `python -m trading_app.services.p2_workflow_binding_selftest`.
Report: data/p2/reports/workflow_binding/index.html (SYNTHETIC ONLY, not P/L).
NEXT within plan: 2.3c/d expanded controller close/amend integration, per-target
outcomes and restart reconciliation; then 2.3e hedge/add-on portfolio limits,
2.3f integrated sequence acceptance and 2.1/2.2 observed operational acceptance.
Phase3 preserved; bounded Phase4 ML deferred behind these repairs; Phases5–9
pending/conditional. P1 and unrelated changes preserved. Existing demo command
continues the narrower policy; no current running/account state was inspected.

## Contextual workflow replay implemented — 2 October 2026

Revised Phase 2.3a/b offline slice implemented: typed intent grammar, durable
channel-idea ledger, explicit replies/side baskets, hedge context, conditions and
later corrections. New files: p2/signals/workflow.py, services/p2_workflow_replay.py,
tests/test_p2_workflow.py. Full functions, commands and phase accounting:
[p2_context_workflow.md](p2_context_workflow.md).
Actual saved Oct1–2 replay: 227 messages / 32 complete ideas; 227 reviewed expected
checks pass, including unresolved cases. 28 operations need unambiguous trade
context; 10 side/basket operations need actual owned-position evidence. No broker
links, orders, new downloads or model fits. 99 targeted tests passed (25 new).
Known-case replay is not unseen-language accuracy, live acceptance or profit proof.
Source edit chronology is preserved; receipt times are not invented.
Command ALREADY RUN (no need to repeat):
`python -m trading_app.services.p2_workflow_replay --input data/p2/reports/message_review_20261002.json --expectations data/p2/reports/workflow_expected_20261002.json`
Report: data/p2/reports/workflow_replay/index.html. Private exports stay ignored.
No controller integration/restart, risk/size/approval/.env change; both broker
blocks preserved. Existing demo command still runs the narrower existing policy.
NEXT within plan: finish 2.3b actual owned-allocation binding/frozen baskets, then
2.3c/d guarded close/amend integration and reconciliation. 2.3e hedge/add-on risk,
2.3f execution sequence acceptance, 2.1/2.2 observed operation remain pending.
Phase3 preserved, Phase4 bounded ML deferred; Phases5–9 pending/conditional.
P1 and all unrelated dirty work preserved. See linked document for exact tests,
limitations, retention/deletion handling and start/status/stop instructions.

## VIP workflow review and revised next implementation - 2 October 2026

Reviewed all227 accessible text/caption posts for Oct1-2 through18:18:30 Dhaka
(retrieved18:20:43;3pages reached start boundary):160 yesterday,67 today. Three
non-text media bodies not inspected.32 complete signals,17 recognised management,
16 claims,162 other/unsupported; not an accuracy score or162 missed commands.
Actual sequences require side/basket management, reply-specific closes, conditional
multi-message instructions, later corrections and explicit simultaneous hedges.
Existing one-pair/opposite-replacement semantics cannot reproduce this workflow.
Owner approved stop; confirmedSTOPPED18:20:10, no positions/pending at that snapshot.
No trades/settings/runtime changes, ML or restart by agent. Remains stopped.
Full findings, finite deliverables and commands:
[p2_channel_workflow_review_20261002.md](p2_channel_workflow_review_20261002.md).
Private all-message report:data/p2/reports/channel_workflow_review/index.html.
NEXT:2.3a/b typed context/intent ledger and reviewed full-sequence replay;then2.3c/d
management execution, new2.3e hedge/basket risk and2.3f sequence acceptance before
2.1/2.2 operational completion. Existing Phase3 preserved;Phase4 research deferred
behind these operational gaps. Phases5-9 pending;P1 preserved. Constrained language
model interpretation is an evaluation candidate, not activated/trained/assumed
accurate; explicit commands never wait for predictive ML. Existing limits unchanged.

## Dynamic exit decision dataset — 30 September 2026 (latest)

Phase3.1/3.2 implemented and actually run: new frozen broker-only pre/post-TP1
close-versus-hold proxy dataset across all2708 prior independent setups.855 causal
rows from317 setups;258 resolved labels from71 setups,597 unknown. Whole-episode
60/20/20 partitions derive from nonempty tick-page availability June19–Sep23,2026;
old experiment/splits untouched. No Telegram/P1 join or original-receipt claim.
47 targeted tests passed(18 new);actual output IDs,hashes and feature chronology
verified. No training,orders,MT5 connection,activation/recovery or demo changes.

Full results,functions,commands and every phase/subphase:
[p2_dynamic_exit_dataset.md](p2_dynamic_exit_dataset.md).
Report:data/p2/reports/dynamic_exit_dataset/index.html. Command already run:
`python -m trading_app.services.p2_dynamic_exit_dataset`; no need to repeat.
Next plan step4.1/4.2: bounded always-close/always-hold versus simple ML candidates,
two families/max12 fits, episode grouping and chronological evaluation. Post-TP1
evaluation has only5 resolved setups; no deployment/profitability inference.
Dynamic operational2.1/2.2 remains pending;2.3a–d implemented;5–9 pending. Existing
demo can continue independently, no restart required by this dataset-only change.
No .env/risk/size/approval change; both broker blocks and unrelated P1 work preserved.

## Dynamic management audit — 29 September 2026 (latest)

Phase 2.1/2.2 reporting implementation: reusable p2_management_audit page/watcher
joins retained instructions, decisions, allocation actions and saved confirmations.
13 new audit tests; 88 targeted tests passed (12.088s). Actual one-shot report and
account report run; saved result inspected:119 supported management receipts,
Sep21 08:36:59–Sep28 15:08:35 UTC;11 NOT_NEW_SIGNAL_MESSAGE,
11 NOT_PARSED_INITIAL_SIGNAL,97 without saved decisions. Zero dynamic actions;
management approval/sidecar absent. Status OBSERVATIONS_INCOMPLETE, not acceptance
or profitability evidence. This journal window differs from the separate 222-message
history review. Saved controller still has an old halted Sep28 heartbeat.

No trading start/stop, activation, recovery, MT5 inquiry, orders, ML, .env or P1
changes. Existing dirty work/ledgers/approvals/risk preserved. Complete commands,
functions, limits and every phase/subphase: [p2_management_audit.md](p2_management_audit.md).
New report: data/p2/reports/management_audit/index.html. One-shot already run;
optional --watch runs separately from trading and was not started.

Next implementation is in plan3.1/3.2: frozen causal pre/post-TP1 decision rows and
close/hold outcome windows, not another reporting prerequisite. Operational2.1/2.2
still needs actual dynamic lifecycle evidence after owner activation/reconciliation/
start;2.3a–d are implemented.4–9 remain pending/conditional. P1 Phase1.4 preserved.

## Dynamic management implementation — 29 September 2026 (latest)

Phase 2.3b live linkage, 2.3c guarded close/SL/TP operations and 2.3d confirmed
TP1-close → runner-entry-stop are implemented; 243 targeted fake/offline tests
passed (30.891s). No broker orders, controller start, policy activation or recovery
were run. Fresh accessible VIP history: 222 messages through September 29 23:20:13
Dhaka; 31 management, 2 claims, 189 other/unsupported. Historical links are not
broker execution evidence. No new profitability or ML finding.

Saved later halt: second SELL fill was 0.192 adverse versus approved 0.10; actual
fill occurred. Limit unchanged, no resubmission. Current exposure/recovery remains
unverified. Earlier pending-expiry recovery does not establish current health.

Full function map, limits, exact start/stop/test/report commands, results and ALL
phase/subphase states: [p2_management_execution.md](p2_management_execution.md).
One-time `p2_demo_run adopt-management` saves the additive signed policy for the
next run; it sends no orders. Existing halt requires read-only `resume` success
before owner starts ONE controller. These activation/recovery/start commands were
not run here. Dynamic acceptance uses `data/p2/reports/acceptance_dynamic/`,
separate from old fixed-exit observations; lifecycle review is still required.

Next operational step: 2.1/2.2 actual dynamic lifecycle observation/review after
current broker reconciliation. Next research implementation: 3.1/3.2 causal
pre/post-TP1 exit decisions and labels, followed by bounded 4.1/4.2 baseline/ML
comparison. Explicit channel instructions never await prediction. Phases 5–9
remain conditional/pending. Existing sizing, risk, .env broker blocks, P1 Phase1.4
and unrelated dirty work are preserved.

## Management interpretation/linking slice completed — 29 September 2026

Revised approved direction: first allocation closes at TP1 or applicable early
TP1-close instruction; after confirmed close move runner SL to actual entry.
Runner closes at TP2/stop/applicable close and follows validated amendments.
This supersedes keeping the original SL after TP1; 0.08 lot was an example,
not sizing approval. Costs deferred; no sizing/risk/.env/P1 change.

Implemented Phase2 management extension 2.3a (reviewed full-message grammar) and
2.3b linking core (exact reply or unique validated account/trade context).
These are newly named subdivisions, not previously completed unnamed packages.
`signals/management.py`: interpret, TradeContext, link. New offline service:
`services/p2_management_review.py`. Existing parser/controller behavior unchanged;
no broker execution integration, arbitrary language model or predictive ML.

Actually run: 17 new management tests +29 existing parser tests passed. Replayed
90 saved observations:12 management,10 initial signals,1 claim-only,67 other or
unsupported. All six previously identified management forms interpreted. Three
direct original-signal references; zero validated broker-position links because
historical messages do not supply active-position evidence. Saved JSON checked
for six scopes, compound close dependency, exact TP2 reply and no executable rows.
No new Telegram/MT5 connection, training, orders, controller start/stop/recovery.
Later execution halt remains to investigate; earlier recovery is not current health.

Already run: `python -m trading_app.services.p2_management_review`.
Report: data/p2/reports/management_review/index.html (JSON beside it).
Full function map, exact tests/start/status/report/stop commands, limits and all
phase/subphase states: [p2_management_interpretation.md](p2_management_interpretation.md).
No .env keys/dependencies added; ICMarkets and commented Exness blocks preserved.

Next: finish2.3b live context/audit integration,2.3c guarded persistent close/SL/TP
execution and2.3d confirmed TP1-to-runner transition. Historical/ambiguous/edited
instructions are not executable; uncertain broker actions must not be resent.
Then expanded Phase3 causal exit data and Phase4 bounded pre/post-TP1 baseline/ML
comparison. Explicit applicable provider closes never await predictive approval.
Old market-direction experiment deferred, not rewritten; phases5–9 conditional
and pending. P1 Phase1.4 assembly/context/whole-episode admission remains preserved.

## Independent market setup/outcome dataset built — 27 September 2026

Phase 3.2 component completed: 2,708 broker-only breakout setups from saved
353,448 Exness M1 bars; fixed 120-minute reservations, chronological 60/20/20
partitions, recursive-feature interval purging and embargo. These are independent
of Telegram signals, not statistically independent samples. 2,654 valid
15-minute price targets: train 1,577, validation 532, historical evaluation 545.
Ten setups boundary-purged and 44 missing-minute targets censored. Price movement
is not net trading profit; inspected history is not an untouched final holdout.

Tick reconstruction has 66 fully resolved pairs and only 21 usable gross TP1
runner comparisons; no resolved tick pairs in the training partition. Net runner
labels remain null. Missing/ambiguous paths are unknown, not assumed losses.
This does not establish VIP profitability or train a TP1/TP2 exit selector.

Actually completed: 46 focused market tests passed (16 new); offline build;
saved artifact inspection reproducing 7,895 price labels, 40 tick-leg calculations,
all feature rows and reserved/split intervals. Zero fits/orders/live connections.
No controller start/stop, .env, demo policy or P1 changes. Runtime data stays local.

New protocol: `docs/p2_market_outcomes_protocol.json`. Implementation:
`src/trading_app/p2/market_outcomes.py` (`select_setups`, `partition`, `price_labels`,
`tick_path`, `TickStore`, `build`, `render`), service `p2_market_outcomes.py`, and
`tests/test_p2_market_outcomes.py`. Full results, function map, phase table,
failure meanings and commands: [p2_market_outcomes.md](p2_market_outcomes.md).

Already run (no need to repeat):
`python -m trading_app.services.p2_market_outcomes` and
`python -m unittest discover -s tests -p 'test_p2_market*.py' -q`.
Open `data/p2/reports/market_outcomes/index.html`; JSONL, binding, report and
inspection are beside it. Do not regenerate upstream sources or delete bindings
to evade a mismatch. ICMarkets and commented Exness example settings unchanged.

Next is Phase 4.1/4.2 bounded two-family exploratory 15-minute price-continuation
training/evaluation against baselines, not another generic readiness package.
Six candidate fits plus one selected refit, absolute cap 12; no automatic demo
promotion. TP1 runner learning still needs suitable tick/forward and cost labels.
Phase 2 prospective demo/acceptance proceeds independently; phases 5–9 remain
conditional/unstarted. Old closed protocols remain closed; no automatic P1 join.
P1's latest M1/tick outcome work and recorded Phase 1.4 assembly/context/whole-
episode chronological admission next step are preserved, not rerun.

## Independent market features built — 27 September 2026

Phase3.1/3.2 actual build:353,448 year-span Exness M1 rows,15 causal inputs,
337,731 complete rows,274 gap resets. Not independent trades or labeled examples.
Calendar-selected8 tick pages:2,247/2,247 comparable BID OHLC minutes matched
zero relative offset across8 dates in June–September. Earlier months/absolute UTC
and complete market sessions remain unverified; raw epochs are not shifted.

Actually run:30 focused market tests passed (13 new). Offline build and saved
feature/report files inspected; hash,353448x15 shape, RSI bounds, availability
+60s and independent first300-row reproduction passed. Full trading suite not
rerun. Zero models/orders, no MT5/Telegram calls, settings/.env or P1 changes.

New protocol `docs/p2_market_features_protocol.json`; implementation
`src/trading_app/p2/market_features.py`; CLI `services/p2_market_features.py`.
Already run: `python -m trading_app.services.p2_market_features`; optional rebuild.
Report: `data/p2/reports/market_features/index.html`; features/binding/JSON beside it.
Guide, commands, function map, results and phase table:
[p2_market_features.md](p2_market_features.md).

Next research implementation: Phase3.2 explicitly versioned independent setup/
outcome dataset, using tick-covered periods for intrabar labels. No guessed
SL/TP ordering from M1-only dates, VIP/P1 join or reused inspected final holdout.
Phase2 Monday demo unchanged;4–9 remain conditional/unstarted. No new profitability
or model-readiness claim; P1 next step preserved.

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

## Additional market-data request / P1 indicators — 27 September 2026

Owner authorized more data for eventual ML and asked what P1 already tested.
P1 EMA20/60, SMA20/60, RSI14 and causal divergence exist in the real historical
chart component; this does not establish ML benefit. MACD is explicitly deferred;
no options/gamma/GEX/chain implementation or evaluation found in searched code/docs.
No P1 training, dataset/sealed-outcome access or next-step change.

Added independent Exness M1 calendar collector with guarded demo identity,
receipt provenance, quality/hash output and original-window failed retry. Seven
tests passed. Actual initial and outside-sandbox retry both failed MT5 connection;
zero new bars/models/orders. Single Dukascopy probe returned HTTP429, not retried.
Owner asked to connect MT5. No paid API, Telegram training join or .env change.

Full evidence, file/function map and exact retry command:
[p2_additional_market_data.md](p2_additional_market_data.md). New service:
`python -m trading_app.services.p2_market_bar_extension --retry-failed --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"`.
Manifest: `data/p2/market/exness_m1_extension_v1/manifest.json`; window fixed
2025-09-26 to2026-09-26 UTC exclusive. Phase3 acquisition pending connection;
old frozen experiments remain unchanged. Phase2 demo collection remains next
operational work; no controller start/stop or settings change was made.

## Runner-exit source attempt closed NOT_READY — 26 September 2026

Phase3.1 saved-source audit implemented and run. All1,460 independent broker
archive hashes matched (189,915,953bytes;21,214,949 declared rows reconciled).
Returned June19–September22 envelope96days yields at most20 test calendar days;
VIP June26–September24 requested envelope91days yields at most19. Frozen requirement
is30 actual test market dates. No suitable known source; no outcome replay,
feature/label extraction, model fits, date changes, downloads or trading changes.

40 focused TP-exit tests passed, including11 new source-audit cases. Full P2 suite
not rerun. Hash integrity is not tick-value/cost validation. Saved audit/report JSON
inspected; protocol unchanged. P1 work, .env broker blocks and demo preserved.
Command already run: `python -m trading_app.services.p2_tp_exit_preparation --audit-data`.
Existing page: `data/p2/reports/tp_exit_preparation/index.html`; new evidence:
`source_audit.json` beside it. Functions/commands/results/full phases:
[p2_tp_exit_source_audit.md](p2_tp_exit_source_audit.md).

Phase3 current-source attempt is CLOSED_NOT_READY;3.2 dataset and4–6 ML remain
unstarted/conditional. Do not add more readiness packages or repeat this archive
without changed evidence. Next is Phase2.1/2.2 Monday demo collection/review under
existing settings and acceptance criteria. Phase7 hosting is independent of ML
success;8 multi-user and9 live release remain later. P1 next step unchanged.

## Runner-exit ML preparation registered — 26 September 2026

Phase 3.1/3.2 bounded preparation: one frozen TP1-runner CLOSE-versus-HOLD
experiment, seven causal inputs, chronological 60/20/20 splits with purge/embargo,
fixed baselines, sample/cost/promotion criteria and at most two families / 12 fits.
New protocol and chronology helpers implemented; audited features/labels and
independent dataset audit are NOT complete. Existing hold/replace v1/v2 unchanged.

Actually run: 26 preparation tests passed; offline readiness command and saved
JSON inspected. PROTOCOL_REGISTERED / NOT_READY: 18 metadata files, complete
bounded inventory, zero verified training datasets, no dataset binding or fits.
No trading changes, broker/Telegram connection, new outcome replay, controller
start/stop or .env changes. Full P2 suite not rerun for this isolated service.

Guide, commands, function map, full phase/subphase table and remaining work:
[p2_tp_exit_preparation.md](p2_tp_exit_preparation.md). New command:
`python -m trading_app.services.p2_tp_exit_preparation`; saved page:
`data/p2/reports/tp_exit_preparation/index.html`. Already run; optional to repeat.
Protocol: `docs/p2_tp_exit_ml_protocol.json`; helpers: `p2/tp_exit_preparation.py`;
CLI: `services/p2_tp_exit_preparation.py` under `src/trading_app/`.

Monday demo remains TP1/TP2 with the TP1-only observer. Immediate next Phase2.1/2.2
collection/review needs no new feature or ML readiness. Phase3 research next needs
eligible source + untouched window binding, then audited causal episodes; stop
this attempt if unavailable. Phase4-9 unstarted/conditional; Phase7 can follow
Phase2 independently of ML. P1 and its recorded next step remain unchanged.

## Automatic daily exit review completed - 26 September 2026

Phase2.2 reporting now adds a daily review to the existing prospective exit page:
Bangladesh receipt-day totals; actual net wins/losses/flat; matched actual versus
TP1-only gross; better/worse/tied pairs; signal cohorts, saved decisions and unknown
reasons. Actual closed pairs missing shadow evidence remain visible in separate
actual totals, including losses. Missing results display Unavailable, not $0 or a
winning strategy. A stale/future/invalid heartbeat cannot verify current monitoring.
This is descriptive evidence, not a new acceptance gate or automatic policy change.

Actually run:35 focused exit/comparison/review tests passed; report and account
page rebuilt and inspected. Current artifact:SCHEDULED,0signals,0matches,
NO_MATCHED_RESULTS, saved controller STALE_STATUS. No native connection, trading
start/stop/order, policy/.env changes, model fit or new trading outcome. Full P2
suite was not rerun for this reporting-only change (prior turn880 passed).

Files: `p2/demo/exit_review.py` groups days/cohorts and renders review; existing
`services/p2_exit_comparison.py` includes it and rejects future receipts; paths
under `src/trading_app/`. New `tests/test_p2_exit_review.py` plus the comparison
regression cover totals, missing data, date boundaries, stale status and escaping.

Instructions and phases: [p2_live_exit_comparison.md](p2_live_exit_comparison.md).
Same demo start command, same automatic report refresh; no second process or .env
edits. Next remains Phase2.1/2.2 actual Monday collection/review. No additional
feature prerequisite before that session. Existing10market-date/10complete-pair
acceptance remains; phases1implemented,2ongoing,3NOT_READY,4-9unstarted. P1 preserved.

## Monday prospective exit comparison - 26 September 2026

Actual VIP demo remains TP1/TP2 (0.01 + 0.01 lots), with existing signed risk,
pending, cap and losing-opposite replacement policies. Normal demo start now
attaches a read-only TP1-only observer for Monday28 September, 00:00 Bangladesh
(27 September18:00UTC) onward. No extra trades: compare the same two confirmed
native fills, all volume at TP1 in simulation. It does not independently admit
extra signals after an earlier hypothetical exit. Actual profit/charges/net are
separate from shadow gross; unknown shadow charges never become zero net costs.

Persist native fill/close chronology; collect short recent broker tick windows
outside the incoming-order path. Missing/gapped/ambiguous chronology and open
simulations across restart become UNKNOWN, never retrospective wins. Derived
records stay attached to source for deletion/retention. Comparison read failures
are visible/logged without themselves halting demo orders; shared journal faults
remain recorder failures. Page refresh is automatic every~15s with the controller.

Actually run:24 new targeted tests passed;880 full P2 tests passed. Refreshed and
inspected comparison: SCHEDULED,0 observed signals,0 matched pairs,0 orders.
Read saved demo status: STALE_PROCESS. No fresh MT5 inquiry, native order,
Telegram connection, demo start/stop, ML fit, .env edit or P1 change this turn.

Guide, commands, function map, limits and all phase/subphase states:
[p2_live_exit_comparison.md](p2_live_exit_comparison.md). New page:
`data/p2/reports/exit_comparison/index.html` (linked from account report).
Current Phase2.1 monitoring /2.2 reporting slice implemented; native prospective
comparison and existing acceptance evidence remain. Next: Monday normal demo
session, inspect first matched comparisons/replacement; no forced trade or new
historical rerun. Phases1.1/1.2 implemented;2in progress;3preparation NOT_READY;
4-9 conditional/unstarted. P1's saved next step preserved.

## Guarded opposite-signal replacement implemented — 25 September 2026

Phase **2.1** now implements `LOSING_OPPOSITE_V1`: with one verified demo pair,
a fresh qualifying opposite MARKET signal can close its losing remaining
allocation(s), confirm all closures from broker history, then recheck and attempt
the normal TP1/TP2 pair. Same-direction, profitable/flat-floating and LIMIT
signals do not trigger reversal. Duplicate, partial, uncertain or interrupted
closes cannot blindly resend or open overlapping replacement exposure.

Signed `EXECUTE` policy was saved with `adopt-replacement` for the next normal
start; this command was actually run and need not be repeated. No MT5/Telegram
connection, controller start/stop, position closure or order was made this task.
Existing 0.01+0.01 lots, stop cap, risk/loss budget, price/age limits and pending
policy are preserved. No `.env`/`.env.example` or P1 changes, no ML fitting.

Tests actually run: **27 replacement tests passed; 856 full P2 tests passed**.
Cases include both sides, remaining TP2 only, risk rejection, lost/partial close,
account switch, stop, expiry, server exit race and restart/flat recovery. These
are fake-native software tests; an actual demo replacement remains unverified.
Refreshed saved acceptance: `INSUFFICIENT_OBSERVATIONS`, two observed dates,
zero complete closed pairs, no audit issues. Saved +$3.40 phase and -$20.47 legacy
realized amounts predate this change; they are not replacement results. Inspected
heartbeat was stale; its saved position count is not a fresh broker inquiry.

Full behavior, file/function map, commands, recovery and phase table:
[p2_replacement_demo.md](p2_replacement_demo.md).
**Next: Phase 2.1 actual eligible replacement verification / 2.2 acceptance**;
inspect closes, new fills or rejection, charges and chronology. Existing acceptance
sample remains 10 observed market dates / 10 complete closed pairs. No PASS yet.
Phases 1.1/1.2 implemented; 2.1/2.2 in progress; 3.1/3.2 preparation remains
NOT_READY for fitting; 4–9 conditional/unstarted. P1's saved next step is preserved.

## VIP joint chronology report completed — 25 September 2026

Reran all 513 recognized VIP snapshots / 4,008 messages / 19,218,796 ticks in
144 combinations of stops, linked management, exits, overlap and arrival delay.
At10s original-stop split HOLD: 269 pairs,227W/42L,+222.261; losing-only opposite
replacement:295 pairs,245W/50L,+444.296 (15 switches), drawdown195.478. Capped
losing-only +390.063 reproduces. TP1-only +333.796 and reactive1s +345.402 with
original-stop losing-only replacement. These exclude funding/lifetime-loss gates;
not actual account profit or a deposit recommendation. Best rule changes by delay.

18 independent TP2 winners finish after a later opposite signal;9 take >24hours.
154 explicitly linked update messages;242 missing reply,11 unparsed parent.
Supported management changes12 paths:283 bothTP,49 SLfirst,32 TP1thenSL,1unknown.
Eight10s linked split comparisons INCOMPLETE_DO_NOT_RANK because a missing
management quote cannot be cured by a later replacement. No guessed global updates.

Full report: `data/p2/reports/vip_timeline/index.html` (513 inspectable timelines,
48 detailed10s ledgers, UTC/local times, sampled quote and realized-P&L graphs).
Guide/actual results/commands/phase table: [p2_vip_timeline_analysis.md](p2_vip_timeline_analysis.md).
102 targeted tests passed;144 count/P&L/monthly identities inspected; report JS
syntax and DOM-stub interactions passed, rendered browser inspection unavailable.
No broker/session calls, orders, ML, controller stop/restart or .env changes.
Phase2.1/2.2 evidence/reporting complete for this slice, no acceptance PASS or new
phase. Next remains guarded losing-only replacement/prospective comparison in2.1;
Phase3 NOT_READY,4–9 conditional/unstarted. P1 and its saved next step preserved.

## Full-cohort TP1/TP2 decision study — 25 September 2026

Completed all 513 recognized VIP snapshots with NO cumulative account/funding/
overlap cutoff; original provider SL. At 10s, 365 filled: 295 both TP, 49 SL first,
21 TP1 then SL. Split net -30.523; both at TP1 -120.670; reactive close after 1s
-108.160. Fixed far-distance/momentum rules fail to improve. 74 TP2 winners revisit
entry after TP1; four original TP2 winners lose under capped-stop diagnostic.
No filled original SL distance >=50; supplied 113-distance case not represented.

30 comparisons across 10/60/120s entry and 1/5s reaction; 17 new +55 existing VIP
tests passed, saved report counts/P&L inspected. New exit-v1 causal preparation:
252 quality/feature-complete rows, only 11 close-better, 233 interval clusters;
NOT_READY for ML (eligibility, untouched evaluation and exit-specific criteria
missing), zero fits/orders. Running demo, approval, risk, .env and P1 unchanged.
Guide/results/commands/full phase table: [p2_tp_exit_analysis.md](p2_tp_exit_analysis.md).
Report `data/p2/reports/tp_exit/index.html`. This is 2.1/2.2 policy evidence plus
3.1/3.2 exit preparation, not Phase4 training or an operational acceptance PASS.
Next execution proposal remains guarded opposite replacement in2.1; selective TP1
exit stays inactive. ML next requires eligible unexamined data/frozen protocol,
not fitting an apparently untouched test from this already-inspected period.

### Current phase/subphase accounting

| Phase/subphase | Done | Left |
|---|---|---|
| 1.1 pending replay; 1.2 native pending lifecycle | Implementation complete | Actual lifecycle evidence feeds 2.1/2.2 |
| 2.1 observation/reconciliation | Tooling and this full-cohort exit comparison | Operational observations; guarded opposite replacement remains unimplemented |
| 2.2 acceptance/P1 findings | Report tooling and documented findings | 10 market-date / 10 completed-pair acceptance and final P1 handoff; no new PASS |
| 3.1 eligibility/readiness | Prior hold/replace v1/v2 closed NOT_READY; new exit-v1 readiness inspected | Eligible dataset and genuinely unexamined evaluation period |
| 3.2 frozen question/features/labels/splits/criteria | Exit-v1 question, causal features, paired outcomes and fixed baseline protocol implemented | Training/evaluation split, independent sample and cost criteria before any fit |
| 4.1 candidates; 4.2 untouched evaluation | Not started; zero fits | Conditional on Phase 3 READY; two families / at most 12 fits |
| 5.1 advice; 5.2 paired ML shadow decision | Not started | Conditional 10-market-day shadow |
| 6.1 ML demo policy; 6.2 evaluation | Not started, optional | Approval and bounded demo; no automatic promotion |
| 7.1 Linux/MT5 feasibility; 7.2 hosted demo | Not started | Can follow operational Phase 2 independently of ML |
| 8.1 two accounts; 8.2 private accounting; 8.3 isolation | Not started | Two-demo-account pilot, fee policy and isolation tests |
| 9.1 live release decision; 9.2 bounded deployment | Not started/approved | Reconciled evidence and explicit real-money approval |

## VIP account-funded comparison completed — 25 September 2026

Owner-requested Phase 2.1 policy/funding refinement; 2.2 evidence update, no new
numbered phase. Six rules x balances $100/$400/$500 x delays 10/60/120s plus cost/
margin stresses: 90 offline cases, all 513 VIP snapshots classified per case.
10s current hold and losing-opposite tie: $100/$400 eight pairs (5W/3L), -$57.474;
$500 three (1W/2L), -$82.178. No funded opposite replacements qualify. $100 lifetime
loss budget stays fixed; $100/$400 consume $95.995 gross allowance, leaving $4.005.
Original-SL TP1-only is worse; two $100/5x-margin stress cases breach equity and
are explicitly INVALID. No larger-deposit recommendation or strategy promotion.

Built offline runner/report and 20 new tests; 55 VIP tests passed. Real report run,
JSON counts/pair/balance reconciliation inspected. No MT5/Telegram calls, orders,
controller stop/restart, real ledger reset, .env/dependency/P1 changes. Supplied
4257/4370 signal not in frozen cohort; its market path was not evaluated.
Guide/results/commands and ALL phase statuses: [p2_vip_funded_analysis.md](p2_vip_funded_analysis.md).
Report `data/p2/reports/vip_funded/index.html`. Next proposed code: guarded demo
losing-only opposite replacement in 2.1 (still inactive), retaining approved limits;
no claim funded benefit was proven. 2.2 release remains incomplete, 3 readiness
attempts closed NOT_READY, 4–9 conditional/unstarted. P1 next remains preserved.

### Current full subphase status

| Phase / subphase | Current status | Remaining |
|---|---|---|
| 1.1 Pending replay/policy | DONE | No new pending-policy study required |
| 1.2 Native pending lifecycle/tests | Implementation DONE | Actual operational evidence belongs to 2.1/2.2 |
| 2.1 Demo observation/reconciliation | IN PROGRESS; tooling exists | Real VIP fills/reconciliation; proposed guarded opposite replacement is an owner-requested refinement here, not implemented by this comparison |
| 2.2 Acceptance/P1 findings | Report tooling DONE; release NOT complete | 10 active market dates / target 10 reconciled pairs; PASS/FAIL/INSUFFICIENT and P1 findings handoff |
| 3.1 Dataset/readiness | Bounded v1/v2 attempts CLOSED NOT_READY | No approved training-ready dataset; no automatic new acquisition cycle |
| 3.2 Frozen ML question/features/splits | Protocols and v2 causal input preparation DONE | Resolved training labels/readiness unavailable; no model fit |
| 4.1 Candidates; 4.2 later test/selection | NOT STARTED, conditional on Phase 3 READY | At most two families / 12 total fits; not part of this change |
| 5.1 ML recommendations; 5.2 paired decision | NOT STARTED, conditional | Fixed 10-market-day shadow trial only if a model qualifies |
| 6.1 Approved ML policy; 6.2 controlled evaluation | NOT STARTED, optional | Separate approval and 10-market-day evaluation |
| 7.1 Linux/MT5 feasibility; 7.2 hosted recovery | NOT STARTED | After Phase 2; independent of ML, no VPS purchase authorized here |
| 8.1 Two accounts; 8.2 private accounting; 8.3 isolation | NOT STARTED | Isolated two-demo-account pilot and fee policy |
| 9.1 Release decision; 9.2 bounded real deployment | NOT STARTED / not approved | Operational, strategy, cost/risk evidence and explicit live approval |

The four-week proposed deterministic strategy trial is separate from the existing
10-market-date operational acceptance, and has not started. No new subphase added.

## Corrected full-cohort VIP overlap analysis — 25 September 2026

The previous eight-pair funding replay did not establish overlap equivalence.
Completed all 513 recognized VIP snapshots, June 26–September 24, using 19,218,796
saved Exness ticks. At 10s: hold 231 winning/47 losing pairs, +$167.26; every qualified
signal 291/74, -$68.81; two shared-risk pairs +$244.16; three +$233.87; opposite
replacement +$375.84; opposite only while losing 244/52, +$390.06. Opportunity totals
remove funding depletion OFFLINE; minimum path -$199.22 prevents a $100-fundability
claim. No rule passes the full predeclared robustness criterion; no execution change.
12 losing-only switches cut nine eventual losers and three eventual winners.
Full independent capped SL is $38.29 worse than original SL; owner cap unchanged.

Details, limits, files and commands: [p2_vip_complete_analysis.md](p2_vip_complete_analysis.md).
Aggregate report `data/p2/reports/vip_complete/index.html`; private row publication
skipped while controller owns lock. Analysis actually run, JSON inspected; 17 targeted
tests passed (including 30 seeded reference price-path comparisons). No MT5/Telegram
connection, order, ML, .env edit or controller stop/restart. Existing nine phases and
P1 next step preserved. Next recommendation: one actual-account-constrained,
read-only HOLD/opposite-if-losing counterfactual within Phase 2; equity LOT tiers
remain pending. Old monetary wallet replay is separate, not a full-cohort ranking.

## VIP stop cap and 90-day comparison — 24 September 2026

Owner approved CAP_BELOW_500_V1 and authorized controller stop. Implemented and
saved the signed account-bound policy; next normal run loads it. Below $500 equity,
clip an over-$50 pair-risk SL toward entry, tick-safe, freeze for both legs; at
$500+ keep provider SL and existing caps. No lot-tier activation, risk-budget reset,
existing-position modification or live overlap change. Current lots 0.01 + 0.01.
Controller STOPPED at 14:22:51 UTC, flat then; owner restarts, not a second instance.

Completed requested 90-day VIP backfill (June 26–September 24): 4,008 observations,
513 parsed signal snapshots; reused broker archive plus recent quotes, 19,218,796
bid/ask ticks. Hypothetical $100 portfolio with persistent $100 loss budget:
original SL 3 pairs / -$82.178; capped SL 8 pairs / -$57.474 (5 profitable, 3 losing).
Two/three-pair and opposite-market alternatives all tie capped one-pair; no actual
overlap survives shared risk/funding checks. Capped gross losses $95.995 leave only
$4.005 budget, explaining many later rejections. Not profitable or an all-signals
execution claim. Quote gaps, edited snapshots, current specs and zero-cost scenario
limit evidence. No ML/order submissions. Retain one-pair execution.

Full P2 regression 758 passed; final targeted study/history/account report checks
7/2/6 passed. New guide docs/p2_vip_stop_overlap.md contains commands, code purpose,
results and limits. data/p2/reports/vip_study/index.html has all decisions/leg outcomes;
source mutation invalidates detailed reports. No .env changes; both broker blocks
preserved. Next: capped VIP demo observation, then requested equity LOT schedule;
nine phases unchanged, P1 next preserved. Do not repeat completed history download.

## Owner equity-sizing request — 24 September 2026

Nine phases/subphases below remain unchanged. Owner requested a deterministic
sizing-policy update within Phase 2; table and bounded implementation scope are in
p2_equity_sizing_plan.md. It is not active and does not add a research phase or
reset acceptance/account history. Current 0.01+0.01 remains. VIP USE DOUBLE LOTSIZE
is now recognized as metadata only. More VIP observations support comparisons;
ML readiness/eligible data/frozen protocol and fit limits remain prerequisites.

## Version 2 preparation ends NOT_READY — 24 September 2026

Owner requested the explicit next version using returned June–September history.
Separate protocol and causal-input build delivered: [p2_causal_inputs.md](p2_causal_inputs.md).
248 train / 91 validation candidate episodes cannot reach unchanged 300/100 resolved
minimums. Test candidates 267 do not certify resolved decisions. Close v2 preparation
without labels/fits, automatic extensions or threshold relaxation. V1 preserved.
Next remains operational Phase 2 observation/reconciliation and scheduled acceptance;
ML Phases 4–6 stay conditional/unstarted. No default new model or acquisition task.
A later ML attempt requires an explicitly agreed bounded change in data/hypothesis.
Hosting after Phase 2 remains independent; no change to live/multi-user approvals.

## Bounded acquisition completed — 23 September 2026

Phase 3's single calendar acquisition/quality job is complete; see
[p2_independent_history.md](p2_independent_history.md). 21,214,949 Exness ticks
returned for June–September, but zero in the frozen training split. ML v1 closes
NOT_READY; no training, automatic retry or date shift. Phase 2 and hosting route
remain independent. Any ML continuation needs a new explicit protocol version
using available coverage before causal labels/model outcomes, not more unplanned
phases or silently enlarged acquisition/fit budgets. No trading change occurred.

## Phase 3 preparation result — 23 September 2026

The single preparation package produced a frozen broker-only research protocol and
bounded metadata inventory: NOT_READY, no verified independent training dataset.
See [p2_ml_preparation.md](p2_ml_preparation.md) for the 17-file evidence, actual tests,
limits and missing prerequisites. Phase 2 observation continues; Phase 4 training
is blocked. A single bounded independent Exness acquisition/quality assessment is
the next research prerequisite if pursuing this experiment, followed by causal
features/labels only if adequate. These are not completed work or new phases.
No repeat/expanded acquisition, tuning, execution-policy change or automatic P1
join. Two model families, 12-fit ceiling and later fixed observation budgets stand.
This notice supersedes historical next-Phase-1 and old P1 protocol-lock text below.
P1's next is Phase 1.3 supervision, then 1.4 assembly/quality.

## Phase 2 tooling available — 23 September 2026

Phase 2.1 observation sampler and Phase 2.2 evidence-report generator are implemented;
see [p2_demo_acceptance.md](p2_demo_acceptance.md). Actual observation/acceptance is
NOT complete: 0 complete Phase 2 pairs at inspection. Fixed 10 observed market-date/
10 complete-pair targets remain; sampled dates are not full-day uptime evidence.
At target, review coverage, lifecycle, restart/stop and failures before final verdict.
No automatic PASS, deadline extension, trading approval or new unnamed subphase.
Current report can be watched alongside the already-running demo without restarting it.
Other phases and ML fit/time limits remain unchanged; no VIP channel change now.

## Explicit phases and subphases — 22 September 2026

This is the complete planned breakdown, including the previously omitted subphases.
A subphase is part of its phase, not permission to invent additional packages.

| Phase | Subphases | Exit |
|---|---|---|
| 1 Pending support | 1.1 Replay/policy DONE; 1.2 Native lifecycle/tests DONE, real read-only checks passed | Implementation complete; actual fills observed in Phase2 |
| 2 Operational release | 2.1 Demo observation/reconciliation; 2.2 Acceptance report/P1 findings | 10 active market days, target10 complete pairs; PASS/FAIL/INSUFFICIENT |
| 3 ML preparation | 3.1 Eligible dataset/readiness; 3.2 Frozen question/features/labels/splits/criteria | One bounded package; READY/NOT_READY |
| 4 ML evaluation | 4.1 Predeclared candidates; 4.2 Untouched later test/selection | Two families,12 TOTAL fits; candidate/reject/inconclusive |
| 5 ML shadow | 5.1 Recommendations only; 5.2 Paired evaluation/decision | 10 market days; adopt-for-demo/reject/inconclusive ends first experiment |
| 6 Optional ML demo | 6.1 Approved frozen policy/fallback; 6.2 Controlled evaluation | 10 market days; keep/rollback/inconclusive, no retraining |
| 7 Hosted single demo | 7.1 Linux/MT5 worker feasibility; 7.2 Supervision, secrets, backup/recovery drills | Can start after Phase2, independently of ML |
| 8 Multi-user demo | 8.1 Two isolated demo accounts; 8.2 Private broker/service accounting; 8.3 Access/execution/failure isolation | Two-account pilot; wider rollout/payments separate |
| 9 Real-money release | 9.1 Readiness decision; 9.2 Explicitly approved bounded deployment | Agreed accounts/exposure only; not authorized now |

No planned1.3. Unexpected execution defects require explicit scoped repairs, not
unnamed phases. See [p2_native_pending.md](p2_native_pending.md) for Phase1.2 evidence.
Phase2 operational acceptance does not require a successful ML model or P1 profit.

## Progress — 22 September 2026

Phase1/package1 (pending-entry replay and concrete policy proposal) is complete;
see [p2_pending_entry_plan.md](p2_pending_entry_plan.md). Evidence is three usable
LIMIT signals; no optimal-expiry claim. Next is package2 native pending execution
and reconciliation. Pending trading is not enabled. Other phase budgets unchanged.

Recorded 21 September 2026 at the owner's request. This is the current delivery
sequence; older dated next-step notices are historical. The blueprint remains
authoritative. This plan changes no running process, approval, risk setting or
training-data permission. It authorizes no real-money trading or VPS purchase.

## Goal and separate completion points

Deliver dependable, explainable gold-signal execution on the owner's Exness demo,
then a hosted service and eventually isolated user accounts. Investigate whether
market-data ML improves decisions, without making ML success a prerequisite for
the working P2 service. Profitability is an empirical question, not a required
answer that the tests must manufacture.

**P2 operational v1 is complete at Phase 2** if its acceptance checks pass. That
means the supported instruction types, execution/recovery and reporting work on
one demo account. It does not mean profitable, ready for live money or error-free.

**The first ML experiment ends at Phase 5**, with ADOPT_FOR_DEMO, REJECT or
INCONCLUSIVE. REJECT/INCONCLUSIVE closes the experiment and retains the baseline;
it does not trigger another model, more tuning or indefinite collection.

Operational work, automatic reporting and market research proceed in parallel.
The owner controls demo startup. Planned restarts should be short and announced;
uncertain fills/storage/account faults still require a halt and reconciliation.
Research never justifies leaving a known execution fault unattended.

## Phase 1 — Finish pending-entry behavior

Deliverable: support the channel's explicit SELL LIMIT instructions, with a
tested lifecycle, rather than silently treating them as immediate market orders.

- Replay the retained broader sample once, including original SL, TP1/TP2,
  entry-range endpoints, spread/costs, overlapping signals and unresolved cases.
- Freeze entry selection, expiry/cancellation and exposure accounting before
  implementation. Do not invent provider expiry or choose a range endpoint after
  seeing the result. Identify any actual owner policy choice explicitly.
- Implement pending placement, fill/reject/cancel/expiry reconciliation, restart
  recovery and partial-pair handling. Pending exposure counts against the approved
  account limits. No automatic reversal, stop widening or risk increase.
- Test ambiguous responses, one-leg-only fills, duplicate delivery and restart.

Work budget: **two implementation packages**: replay/policy specification, then
adapter/ledger/tests. Stop at a concrete review if unresolved requirements or
defects prevent completion; do not add ML or unrelated infrastructure here.
Pass: measured replay plus required execution/failure tests, with every supported
instruction classified and no silent conversion of pending to market execution.
If native feasibility fails, explicitly keep that instruction unsupported while
the already-supported demo continues; do not declare pending support complete.

## Phase 2 — Close the single-account operational release

Deliverable: reconciled demo evidence and an operational acceptance report.
Observe **10 active gold-market days** after Phase 1 release, using the automatic
reports. Review earlier on a material execution fault. Target at least **10 fully
reconciled two-allocation trades**; do not force trades to reach the target.

Pass requires: evidence of the supported market/pending lifecycle; every recorded
signal has a decision and reason; attempted/filled/closed orders and broker costs
reconcile; no unexplained missed eligible orders, duplicate fills or unresolved
submission state; restart/stop behavior passes. An explained risk rejection is
not a software miss. Report losses and drawdown, not only target counts.

At day 10, publish PASS, FAIL or INSUFFICIENT_OBSERVATIONS. Too few trades cannot
be called a pass. Fix demonstrated defects in a scoped repair and retest affected
behavior; any extra observation window is an explicit new decision, not an
automatic extension. These are operational checks, not statistical proof of edge.

On PASS, close P2 operational v1 and produce a P1 findings handoff: coverage,
costs, chronology, baseline results, uncertainties and candidate causal features.
P1 need not be profitable first. No automatic training-data join or P1 rerun.
Hosting preparation may begin here, without waiting for Phases 3–6.

## Phase 3 — Freeze one ML question and dataset

This may run alongside Phase 2. Deliverable: one versioned experiment protocol
and a data-readiness decision, in **one implementation package**.

Question: can information available at decision time improve the choice between
holding an existing position and replacing it when another eligible setup occurs?
No general-purpose prediction engine, news model, DL or RL in this experiment.

- Use training-eligible data with explicit provenance. Broker-only features and
  independently defined market labels remain separate from provider-derived
  selections/labels. Existing dataset eligibility boundaries in
  p1_p2_six_month_research_plan.md remain in force; this roadmap is not permission
  to train on every stored message. A broker-only market experiment is the fallback.
- Freeze decision times, available features, action/outcome labels, realistic costs,
  baseline, chronological splits, overlap exclusions and evaluation thresholds.
- Start with usable retained history. Inventory accessible history once; extend
  toward one year only through a bounded acquisition job with explicit coverage
  and size limits. One year of data is not a prerequisite for demo progress.
- Include losses, unresolved cases, no-action cases and missing-data flags.
  Recovered message timestamps cannot substitute for unknown original receipts.
- Pre-register the minimum independent sample requirement using the observed
  decision frequency and uncertainty target, before opening the final test set.

Exit: READY or NOT_READY. NOT_READY records the missing evidence and closes the
current attempt. It cannot consume unlimited time collecting/repairing history;
P2 proceeds using the deterministic baseline.

## Phase 4 — Train and test a small, fixed model set

Deliverable: a reproducible comparison and candidate-or-no-candidate decision,
in **one implementation package** after Phase 3 is READY.

Maximum **two model families**: a simple linear/logistic baseline and a small
gradient-boosted tree model. Maximum **12 training fits total**, including
validation fits and the final refit; predeclare their allocation. No architecture
search, automatic feature proliferation or extra tuning after inspecting outcomes.

Use chronological validation and open the final untouched test once. Compare net
results, drawdown, downside, decision coverage and uncertainty against the frozen
deterministic rule. Accuracy/TP frequency alone cannot pass. Candidate promotion
requires the pre-registered sample requirement, positive net improvement on the
untouched period and no greater maximum drawdown at the same risk budget, plus
the frozen uncertainty/stability criteria. The protocol must state those numeric
criteria before training; they cannot be relaxed to rescue a failing model.

Exit: one frozen shadow candidate, REJECT or INCONCLUSIVE. The latter two close
this model cycle. No third model or fresh holdout is added within this plan.

## Phase 5 — Shadow the frozen candidate and decide

Only if Phase 4 produced a candidate. Deliverable: live-time recommendations,
paired counterfactual outcomes and a written decision after **10 active market
days**. The existing deterministic demo continues placing its approved trades;
ML advice cannot send orders or alter positions in this phase.

Record features available then, recommendation, timing, both alternatives' outcomes
and costs. Use the same pre-registered evaluation/sample requirements. At the
deadline choose ADOPT_FOR_DEMO, REJECT or INCONCLUSIVE. Insufficient observations
mean inconclusive, not an automatic extension. No live retraining or tuning.

This ends the first ML research experiment. A later experiment requires a new,
specific hypothesis and work budget; it is not the default next task.

## Phase 6 — Optional controlled ML-assisted demo

Only for ADOPT_FOR_DEMO and explicit approval of the changed decision policy.
Keep account/lot/risk controls outside ML and retain a deterministic fallback.
Run **10 active market days**, then publish KEEP, ROLLBACK or INCONCLUSIVE using
the frozen cost/risk/performance checks and actual fills. Roll back on a safety
violation; do not train a replacement during the trial. No increase in stakes.
If skipped or unsuccessful, the deterministic P2 service remains the product.

## Phase 7 — Deploy one account for continuous demo operation

Can proceed after Phase 2, independently of ML. Deliverable: a supervised hosted
single-account demo with health alerts, protected secrets, restart recovery,
backups, an operator runbook and an explicit stop procedure.

Use the owner's Linux application-host preference. Validate the MT5 worker/bridge
arrangement separately; keep the existing Windows worker boundary available.
First assess deployment feasibility in one package; then deploy and run the
restart/disconnect/recovery acceptance checks in one package after hosting choice.
Do not purchase infrastructure or move credentials through chat automatically.
Failure closes a documented feasibility result rather than an indefinite port.
Pass means demo service survives the defined failure drills with reconciled orders,
not that its strategy is profitable or that hosting requires a new ML model.

## Phase 8 — Multi-user demo and private accounting

Deliverable: isolated execution on **two test demo accounts** first, with account
consent, separate credentials/limits/ledgers, duplicate protection, private reports
and failure isolation. Shared signal collection must not imply shared account state.
Reports separate gross P&L, broker commission/swap/fees and the service charge.
Choose the service-pricing policy before calculating fees; do not invent a rate.
Test access isolation, independent rejects/fills, idempotent costs and one-worker
failure without resending another account's trades. Release this finite two-account
pilot before expanding users. Billing/payment collection is separately scoped.

## Phase 9 — Explicit real-money release decision

Deliverable: GO, NO_GO or DEFER with the evidence and remaining limitations.
Require reconciled operational/demo evidence, actual costs, accepted risk limits,
account permissions, monitoring/recovery and explicit owner approval for real money.
Evaluate strategy evidence separately from software reliability. Successful demo
execution or the passage of a month is not automatic live approval.
Start only with the explicitly approved accounts and exposure; expansion is a later
decision. ML is optional. Do not re-open ML just to avoid issuing a release decision.

## Scope control and next action

The next implementation is Phase 1's pending-entry replay and policy specification.
After each phase, write: delivered artifacts, commands/tests actually run, measured
result, PASS/FAIL/INCONCLUSIVE, and the next phase. No phase is silently extended.
Implementation packages are scope budgets, not guaranteed wall-clock durations or
ChatGPT usage percentages. External broker access and signal frequency affect
calendar time; report them as dependencies rather than doing unrelated extra work.

Phase 2 has one 10-market-day review; optional ML shadow and demo add up to another
20 market days, with operational work continuing in parallel. A data/model failure
can close ML earlier. This is a finite evaluation schedule, not a promise of edge.

An independent combined P1/P2 model replacing Telegram is a **separate future
project**, not a hidden prerequisite for completing any P2 release above. Handoff
findings at Phase 2; preserve P1's causal graph/setup design and saved next step
LOCK_DECISION_EPISODE_DEVELOPMENT_BUILD_PROTOCOL. Do not open P1 sealed outcomes.

Documentation-only change: no code, environment variables, commands, processes,
models, orders or settings were changed or executed by adopting this roadmap.
