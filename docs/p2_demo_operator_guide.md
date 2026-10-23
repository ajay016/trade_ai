# P2 demo — start, status, stop and restart

## Quick start/stop instructions

Use [p2_project_start_commands.md](p2_project_start_commands.md) for the concise
VS Code/PowerShell guide: setup, one continuous controller, status in a second
terminal, graceful stop, normal restart, saved-halt recovery and flat-account
shutdown. This is the primary daily command reference; longer historical notes
below remain implementation history. Commands were checked against the CLI;
no trading commands were executed and no runtime/settings changes were made.


## October 23: balance/history snapshot race repair (Phase 2.3 reliability)

The native adapter now retries an inconsistent full read-only account snapshot
up to three times and compares balance plus structural position/pending state
before returning. This covers TP/SL/break-even closures and pending fills between
reads; it never retries order submission. Persistent discrepancies, uncertain
execution and account identity faults remain blocked. Local numeric mismatch
records are saved in ignored native.snapshot-check.json; diagnostic write failure
does not halt a recovered read. Signed risk settings and broker presets are unchanged.

Implementation, tests, file responsibilities and exact owner-controlled recovery/
restart commands: [p2_balance_snapshot_recovery.md](p2_balance_snapshot_recovery.md).
No trading was started/stopped/restarted and no actual orders or ledger recovery
were performed. Existing saved halts are not automatically removed. A running
process needs an owner-controlled reload. Ten-day Phase 2.1-2.2 acceptance remains;
Phase 3.2 ML protocol work is still next, with MetaApi after the agreed observation
period and separate migration tests. This repair does not reset collected days.


Validation completed: 14/14 snapshot-race tests, 16/16 full controller-stream
checks, 104/104 related broker/accounting/pending/recovery/report-tooling checks,
and 202/202 fixed acceptance cases (workflow-acceptance-13). Final-source saved
week replay: 780 messages, 160/160 reviewed expectations passed, 620 unlabelled,
zero halts. The replay uses synthetic quotes/fills and is not profit evidence.
Startup acceptance/source-digest validation passed. All orders were simulated.
Operational acceptance and real runtime observation remain pending.


## October 22: loading the executable-price / ENTER AGAIN repair

The latest repair is documented in [p2_entry_refresh.md](p2_entry_refresh.md).
The 0.10 intermediate-price rejection is removed for new market requests;
original entry bounds, signed risk settings and broker execution tolerance remain.
A running Python controller does not reload this code automatically. Its owner
must stop it, wait for the prompt, inspect status, reconcile only if halted, and
start one controller. Exact commands and test results are in that document.
This implementation did not stop/restart trading or replay historical messages.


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


## October 21: approved conditional-close deadline implemented (Phase 2.3f)

Supersedes the earlier pending-decision notice below. The owner approved waiting
up to five minutes after publication for an accepted conditional close. Binding
now stores each operation's immutable deadline using the existing 300-second
signal window. Initial processing validation remains 10 seconds; immediate closes
and SL/TP amendments retain their short deadlines. Duplicates do not extend time,
old frozen plans are not revived, and restart/source-change cancellation remains.
No risk setting, .env broker preset, approval, actual position or halt was changed.
No trading was started or restarted.

141 distinct selected tests passed across the main run and focused reruns.
Final private full-day replay: 165 messages, 22 simulated allocations, 30 management
requests, zero halts andzero actual orders. The early entry-or-better close now
completed. The unchanged group cap still rejects entries; some later instructions
have no owned target. These are workflow tests, not a profit/readiness guarantee.
The earlier replay inherited a 10-second fixture window and is superseded by the
final replay using 300 seconds. See `docs/p2_management_precision_fix.md` for
scope, verification details, limitations, file roles and exact no-order commands.
Private artifacts stay local: `data/p2/reports/conditional_exit_day_final/`.
Next: owner-authorized reconciliation/restart, then operational evidence for
Phases 2.1-2.2. Phase 3 ML remains separate; this turn adds no predictive model.


## October 21: management precision repair (Phase 2.3f)

Native price representation is normalized to the broker tick grid only within
binary floating-point residue; genuine off-grid channel prices remain rejected.
TP1 runner protection, native confirmation and management binding now share that
representation. Typed preflight proof keeps an unsent validation rejection from
terminating later management; uncertain sends still halt without resubmission.
331 distinct tests pass across the main run and focused reruns, including9 new
precision regressions. Full saved-day replay:165 messages,
24 fake allocations,32 fake management requests,zero halts; no real orders.
Around-entry recognition works, but its current10-second conditional lifetime
expired before a later price return. Extension to the existing5-minute signal
window is awaiting the owner's answer; no settings changed. Runtime repair is
not a claim of completed ten-day operational acceptance or resolution of every
blocked message. No controller restart, recovery, trade or risk-setting change.
Private audit/account/message artifacts remain local and excluded from commits.
Details and commands: [p2_management_precision_fix.md](p2_management_precision_fix.md).
Read-only status: `python -m trading_app.services.p2_demo_run status`.
Focused tests: `python -m unittest discover -s tests -p test_p2_management_precision.py -v`.


## October21: pending-race and management fixes verified; no restart performed

252distinct regressions passed; full780-message replay completed with zero halts.
The pending limit rejection that previously blocked156later messages now skips
without halting. Latest-entry management, reply aliases and pending-fill ownership
were repaired. AROUND ENTRY uses the actual fill or better, as approved.
This does not make every ambiguous message executable or complete the ten-day
operational test. Risk settings and .env were preserved. Any running Python
controller must be reloaded to use these changes; owner approval is required
before we stop/restart it. No start, stop, resume or migration was run here.
Read-only check: `python -m trading_app.services.p2_demo_run status`.
[Exact results, unresolved cases and test commands](p2_remaining_workflow_fixes.md).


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

## October 20: explicit hedge repair

The supported OPEN + HEDGE + KEEP OPPOSITE OPEN sequence now uses protected
provisional entries, followed by details on the same hedge positions. No sizing
or risk change. After owner restart, status reports
`provisional_hedge_policy: EXPLICIT_HEDGE_V1` when linked management is enabled.
Use the start/status/stop/recovery steps immediately below; no extra process or
command flag. Equity migration remains a separate stopped/flat operation.
Tests and limits: [p2_provisional_entries.md](p2_provisional_entries.md).


## Latest October 20: load the short-call repair without duplicate controllers

**The NOW/AGAIN/lead-in repair is implemented; it is not loaded by an already-running process.**
This notice and p2_equity_sizing.md supersede older fixed-sizing/readiness statements
below. Full expanded two-week review remains pending; offline checks do not finish
2.1-2.2 operational acceptance. Do not assume every channel sentence can execute.

1. In a second terminal, run `python -m trading_app.services.p2_demo_run status`.
2. To load new code, press Ctrl+C in the trading terminal and wait for its prompt.
   Alternatively run `python -m trading_app.services.p2_demo_run stop` and wait for
   the trading terminal to exit. Neither action closes trades or cancels pending orders.
3. If adopting the approved equity tiers, run the configure-approved command below
   ONCE while stopped and flat. If it reports exposure, do not force the migration.
4. If status/run reports a saved halt, run resume below; continue only after
   P2_DEMO_RESTART_CHECK_PASSED. Never delete ledger/halt files.
5. Run ONE trading controller. Keep that terminal, MT5 and the PC running.

```powershell
.\venv\Scripts\Activate.ps1
# One-time equity-policy migration, only when stopped and flat:
python -m trading_app.services.p2_demo_workflow configure-approved --lots-per-allocation EQUITY_TIERS_V1 --max-groups 2 --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"
# Only if a saved halt requires reconciliation:
python -m trading_app.services.p2_demo_run resume --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"
# Start one continuous demo controller:
python -m trading_app.services.p2_demo_run run --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"
```

Second terminal:
```powershell
python -m trading_app.services.p2_demo_run status
python -m trading_app.services.p2_account_report
Start-Process ".\data\p2\reports\account\index.html"
# Stop entries/management processing when needed:
python -m trading_app.services.p2_demo_run stop
```

Status should have a fresh heartbeat, no last_error, and
`management_grammar_version: channel-workflow-6`. After successful equity migration,
settings show EQUITY_TIERS_V1 / PROVIDER_SL_V1; old0.02/50 means the old policy.
The first eligible signal may validate and execute inline; there is no sacrificed
first rehearsal trade. Freshness, group capacity, funding and broker checks remain.
No commands in this section were run to change production during this repair.
Only status and offline tests were run. Full evidence: p2_provisional_entries.md.


## Latest October 20: equity tiers and provider-stop revision

The owner has approved equity tiers and temporary SL20/TP1 5/TP2 10 price
distances. Implementation is separate from activation: the inspected running
controller still uses legacy0.02/USD50 settings. See [p2_equity_sizing.md](p2_equity_sizing.md)
for the exact table, stopped/flat migration, start/status/stop commands and limits.
Later details may widen provisional stops after account-wide risk/funding checks.
The older blanket prohibition and fixed-sizing descriptions below describe the
previous release. No agent start/stop/orders or migration occurred.


## October 20: provisional entry release — owner restart required

**The short-call → details → EXTRA sequence is implemented and offline-tested.**
An already-running controller does not load the new entry handler automatically.
The agent has NOT stopped/started trading or changed settings. Check status first;
stop your old instance with Ctrl+C, wait for its prompt, then use the usual run
command once. If halted, use the documented read-only resume and proceed only
on P2_DEMO_RESTART_CHECK_PASSED. Do not delete ledgers or run a second controller.

After restarting, status must show `provisional_entry_policy: PROVISIONAL_ENTRY_1`.
Sizing remains0.02 per target, two groups, USD50 aggregate risk. Provisional risk
is divided across the allowed groups; initial TP1/TP2 are1R/2R. Later details
update the same positions, subject to broker checks and no stop-risk widening.
Full behaviour, exact commands, failure meanings and tests:
[p2_provisional_entries.md](p2_provisional_entries.md).


## Current observation report — October 20 update

Current-release window is already registered from14:57:33Dhaka October20.
Keep the trading terminal running. In a SEPARATE terminal run:

```powershell
python -m trading_app.services.p2_demo_acceptance --current --watch
```

Open `data/p2/reports/acceptance_current/index.html`. If an older acceptance
watcher is running, Ctrl+C only that reporter first. The browser alone does not
collect observations. Ctrl+C here stops reporting only. Do not run another trading
controller or resume while it runs. [Details/tests](p2_current_observation_window.md).
The older acceptance_dynamic page remains historical; it is not this new trial.

## October 20: reporter status clarification

The controller was already running when checked. Do not start a second copy.
The operational report now distinguishes READY_FOR_SIGNAL_VALIDATION from enabled
orders: the first eligible signal may validate and execute in the same cycle.
Run `python -m trading_app.services.p2_demo_acceptance --watch` in a separate
terminal to collect observations; open `data/p2/reports/acceptance_dynamic/index.html`.
Ctrl+C there stops only reporting. A legacy acceptance FAIL is separate from
current controller health. [Details and tests](p2_observation_readiness_20261020.md).

**READY TO START DEMO TRADING for the supported signal workflow — Phase 2.3f is complete.**
Start only after saved-fault recovery returns P2_DEMO_RESTART_CHECK_PASSED.
The first eligible signal now validates and can execute in the same cycle.
Actual demo observation (2.1–2.2) remains; this is not a profitability claim.

ACTUALLY RUN: 463/463 affected regression tests passed (98.516s); fixed acceptance
119/119 passed; retained Oct12–16 replay processed780 messages,128/128 reviewed
expectations passed,652 unlabelled,0 halt rows. Counts overlap. Fake brokers and
invented quotes/receipts only; no actual orders or new trading-outcome conclusion.

Updated 19 October 2026: first-signal startup correction. This is the single operating guide.

**ALREADY DONE:** configuration applied 22:35:34 Dhaka; post-migration read-only
recovery passed 22:35:45. Zero orders sent, zero positions and pending orders at that check. You do not need
to repeat section2. **NOT RUN:** production resume, halt clearing or trading start.
**To start now: section1 → section3 → section4**, waiting for recovery success.
The saved halt remains intentionally, so do not skip section3 this first time.
The owner has approved concurrent trades and **0.02 lot per target**:
**0.02 TP1 + 0.02 TP2 = 0.04 total per signal**. Two simultaneous groups
permit at most four allocations (0.08 lot). The existing **USD50 aggregate
risk cap** is unchanged; capacity does not override risk, margin or broker rules.

Follow the channel: a supported applicable close precedes its replacement; an
independent new signal does not automatically close existing trades. Supported
SL/TP amendments, TP1/TP2 closes and explicit linked hedges/add-ons target their
own allocations. Unknown wording/references remain reported rejections.

## 1. Open the project

Open the repository in VS Code. Select `venv\Scripts\python.exe` with
**Python: Select Interpreter**. In each new PowerShell terminal:

```powershell
.\venv\Scripts\Activate.ps1
```

Open MT5 on the approved Exness demo with Algo Trading enabled. Keep the PC awake,
MT5 running and internet connected while trading. No `.env` edits or reinstall
are needed. An inactive chat does not monitor the account.

## 2. Configuration — not the daily start command

The explicit sizing/concurrency update uses this command. Run only while the
controller is stopped; it connects read-only, updates local settings and sends
no orders. Repetition after success is a no-op. An interrupted update is restored
from its signed backup before retrying; never delete ledgers/approvals to recover.

```powershell
python -m trading_app.services.p2_demo_workflow configure-approved --lots-per-allocation 0.02 --max-groups 2 --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"
python -m trading_app.services.p2_demo_workflow status
```

Expected: `P2_SETTINGS_APPLIED` or `P2_SETTINGS_ALREADY_APPLIED`.
The previous 0.01-lot proposal/digest and `adopt` command are superseded.
This command preserves a saved halt and does not start trading. Changing sizing
invalidates the old validation proof: **the first eligible fresh signal now validates
and can execute in the same cycle. No first signal is deliberately sacrificed.**
Validation remains read-only, followed by normal execution checks and fresh quotes.
A failed check, stale receipt or saved fault still prevents execution.

## 3. Saved fault / restart recovery — no orders

Only one controller may run. If stopped with a saved fault, run:

```powershell
python -m trading_app.services.p2_demo_run resume --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"
```

Continue only after **`P2_DEMO_RESTART_CHECK_PASSED`**. This verifies the account is
flat, reconciles history and clears the saved halt. It does not close positions,
cancel pending orders or start trading. Open/unknown exposure must be inspected;
do not delete files or repeat starts to bypass the result.

For read-only diagnosis that preserves the original halt and ledgers:

```powershell
python -m trading_app.services.p2_demo_account recovery-check --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"
python -m trading_app.services.p2_demo_account recovery-status
```

## 4. START — terminal A

After successful recovery, start **ONE** continuous controller:

```powershell
python -m trading_app.services.p2_demo_run run --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"
```

This may place automated DEMO orders. No separate SELL LIMIT run is needed;
pending and management policies are already saved. Do not run another controller
in a second terminal. Without `--seconds`, it runs until stopped, the PC/process
stops, or a fault requires a halt. It does not expire after an hour.

Only fresh eligible signals trade. The publication-age bound is 300 seconds;
the separate 10-second limit is local processing delay after receipt. Missed
historical signals do not become fresh orders on restart. A full-close dependency
applies to the next complete signal within the source-age bound; failed closure
blocks that replacement, not every unrelated entry for the rest of the day.

## 5. STATUS — terminal B

```powershell
python -m trading_app.services.p2_demo_run status
```

Check twice: heartbeat should advance, with no `last_error`. `CONNECTED_IDLE` or
`RECORDING` means listening. With this code, `controller_version` is `signal-risk-5`. Check `lots_per_allocation: "0.02"`,
`max_active_groups: 2`, `linked_entries_enabled: true`, management and pending
policies enabled. `run_mode: CONTINUOUS` and `session_expires_at: null` mean no
scheduled expiry. `WAITING_FOR_FRESH_SHADOW` means startup validation has not passed
yet; the next eligible signal can validate AND execute, without waiting for another signal;
`DEMO_EXECUTION` with `orders_enabled: true` allows eligible entries.
A stale saved report or MT5 being open is not proof the controller is running.

## 6. STOP / shut down completely

In terminal B:

```powershell
python -m trading_app.services.p2_demo_run stop
python -m trading_app.services.p2_demo_run status
```

Or press **Ctrl+C once** in terminal A. Wait for its PowerShell prompt and `STOPPED`.
**Stopping does not close positions or cancel pending orders.** Broker SL/TP remain;
pending orders can fill; channel management stops while the controller is off.

For no remaining exposure: stop first, then deliberately use MT5 Toolbox → Trade
→ **Close Position** for positions and **Delete** for pending orders; verify zero
of both. An opposite Buy/Sell can create a hedge and is not a close command.
Then shut down separate collectors/report watchers and the PC if wanted.

## 7. Restart

After a normal clean stop: open MT5, activate the interpreter, ensure the old
worker is gone, then run section 4. After a saved fault: section 3 must pass first.
No repeated configuration command is needed after it succeeded.

| Result | Action |
|---|---|
| `P2_SETTINGS_MIGRATION_INTERRUPTED` | Keep trading stopped; repeat section 2 to restore/retry. |
| `P2_SETTINGS_MIGRATION_EXTERNAL_CHANGE` | Stop and inspect; do not overwrite changed journals. |
| `P2_WORKFLOW_ACCEPTANCE_REQUIRED` | Rerun current offline acceptance checks in the implementation record. |
| `P2_DEMO_RESUME_REQUIRES_FLAT_ACCOUNT` | Positions/pending remain; recovery does not close them. |
| `P2_MT5_CHECK_TIMEOUT` | Check terminal/login/dialogs; retry the read-only check. |
| `P2_ENTRY_PRIOR_CLOSE_NOT_CONFIRMED` | Replacement rejected because required close targets are unconfirmed/ambiguous. |
| `P2_GROUP_GROSS_RISK_LIMIT` / `P2_GROUP_COUNT_LIMIT` | This entry exceeds risk/capacity; existing management continues. |
| Lock held | Inspect the existing worker; never start a second copy. |

## 8. Reports and tests

Saved engineering reports (not trading profit):

```powershell
Start-Process ".\data\p2\reports\workflow_acceptance\index.html"
Start-Process ".\data\p2\reports\workflow_week_acceptance\index.html"
```

Refresh reports from saved trading evidence:

```powershell
python -m trading_app.services.p2_management_audit
Start-Process ".\data\p2\reports\management_audit\index.html"
python -m trading_app.services.p2_account_report
Start-Process ".\data\p2\reports\account\index.html"
```

Optional offline test reruns, no real orders:

```powershell
python -m unittest discover -s tests -p "test_p2_first_signal.py"
python -m unittest discover -s tests -p "test_p2_entry_dependencies.py"
python -m unittest discover -s tests -p "test_p2_settings_migration.py"
python -m trading_app.services.p2_workflow_acceptance
```

Expected: startup regression tests OK, 16 dependency tests OK, 8 migration tests OK
and `OFFLINE_ACCEPTANCE_PASSED`. These commands use fake brokers and send no actual orders.
Ask this chat to analyze received messages, skips, fills, management and results
for specific dates. Phase 2.1–2.2 is observed demo operation; no ML, hosting,
multi-user or live-money deployment is enabled by these commands.
