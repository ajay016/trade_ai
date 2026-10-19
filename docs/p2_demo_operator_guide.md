# P2 demo trading — start, status, shutdown and restart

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


## October 19 plan correction: overlapping workflow comes before restart

**NOT READY FOR THE OWNER'S INTENDED DEMO WORKFLOW. Keep the controller stopped.**
Next is Phase2.3e concurrent trade groups/hedge-add-on support with2.3b–d targeted
management integration, followed by2.3f full overlapping-sequence acceptance.
The prior46-case checkpoint covered supported single-pair behavior only. It does
not justify moving directly to operational acceptance of the intended workflow.
Existing risk/size/approval settings remain unchanged; identify and explicitly
resolve any single-group configuration blocker before claiming concurrency ready.
After readiness and explicit start authorization: current broker reconciliation,
then Phase2.1–2.2 observed operation. Full ordered scope and completion criteria:
[p2_delivery_roadmap.md](p2_delivery_roadmap.md). Documentation-only correction;
no runtime changes, tests, orders, halt clearing or P1 work.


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

With MT5 on the approved demo and the controller stopped:
```powershell
python -m trading_app.services.p2_demo_account recovery-check --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"
python -m trading_app.services.p2_demo_account recovery-status
```
These commands do not clear a halt or start trading. PASSED is diagnostic only;
BLOCKED includes a safe error code. Original start/stop/resume commands below retain
their effects. Complete instructions and the already-run test commands are in the
implementation record above.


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


## October 19: explicit AT-entry closes — no restart performed

Grammar is now `channel-workflow-4`. Explicit CLOSE AT ENTRY uses each owned native
fill: BUY bid >= fill, SELL ask <= fill. Unsent triggers wait only until the existing
instruction deadline, then expire. AROUND ENTRY remains blocked without a defined
tolerance; it is not an immediate market close. No risk, size, approval or lifetime
setting was changed. Fills may slip under the existing broker deviation setting.

361 fake-broker tests passed. No broker connection, start/stop or recovery was run.
Saved partial-fill/missing-stop issue remains unreconciled; this code is not stop
repair. Existing start/status/shutdown/recovery instructions below retain effects.
Latest offline commands/results: [p2_entry_exits_20261019.md](p2_entry_exits_20261019.md).

## October 19 follow-up: corrected entries, no trading/recovery performed

Exact-reply SL fixes to rejected signals now use normal demo entry gates when BOTH
posts are fresh unedited NEW receipts in the same healthy execution session.
Original publication/receipt deadlines and signal identity are retained. The
previous notices' correction-review-only restriction applies to historical replay;
runtime entry integration is implemented and fake-tested. Duplicate corrections
do not reopen trades; subsequent management retains the original trade reference.
This does not enable arbitrary corrections, hedges or overlapping entries.

No controller start/stop, broker connection, risk/approval change or halt reset was
performed. The saved partial-fill/missing-stop discrepancy remains unreconciled;
follow recovery instructions before eventual restart. Commands below unchanged.
Details: [p2_corrected_entries_20261019.md](p2_corrected_entries_20261019.md).

## October 19 code update: grammar3, no restart performed

This notice supersedes the October18 range-exit limitation below. Explicit numeric
exit bands can now wait/poll in the active healthy controller, but ONLY within the
original instruction-validity deadline. Status grammar is `channel-workflow-3`.
Vague entry-relative conditions remain blocked; corrected initial SL contracts are
REVIEW-ONLY and do not open trades. No new hedge/concurrent-entry permission.

No controller start/stop, broker connection, risk/approval change or halt reset was
performed. The saved missing-stop/partial-fill discrepancy remains unreconciled;
this code update does not repair that position. Follow the recovery section before
any eventual restart; never delete a saved halt/ledger to bypass it. Existing
start/status/stop commands below retain their effects. An inactive chat does not
monitor. Full tested behavior: [p2_conditional_exits_20261019.md](p2_conditional_exits_20261019.md).

## October 18 code update — not a trading restart instruction

Management grammar is now `channel-workflow-2`; status exposes
`management_grammar_version` after the operator eventually starts updated code.
This repair did not start/stop the controller, clear a halt or change risk settings.
The saved Friday partial fill/protection discrepancy is still unreconciled.
`P2_DEMO_POSITION_STOP_MISSING` or `P2_DEMO_POSITION_PROTECTION_MISMATCH` requires
broker reconciliation; do not delete ledgers or assume the stop was repaired.
A plain `Close here` now waits for an allocation clarification. Conditional
entry/range exits and concurrent/hedge entries are not enabled by this update.
Read `p2_weekly_sequence_repairs_20261018.md` before treating the replay as proof
of operational readiness. The commands below retain their stated effects.

Updated 15 October 2026. This is the current operating guide. Development history
and previous results are in `docs/p2_handoff.md`; they are not startup steps.

**Trading is Telegram-signal-based, not ML-based.** This controller can place
approved Exness DEMO orders and follow supported channel management instructions,
subject to the saved risk and execution checks. The research price collector is
separate and is not required to start trading.

## Load the October 15 cumulative-loss removal

The owner removed the lifetime cumulative-loss restriction. Past losses stay in
reports and ledgers but no longer reduce an entry allowance. The saved USD50
combined risk cap per signal, lot sizes, margin/exposure checks and broker/account
checks remain. No automatic daily loss rule was substituted. The old
`loss_limit_usd` configuration field is retained only for signed-file compatibility.

The already-running process still uses its loaded code. Press **Ctrl+C once** in
its trading terminal and wait for the prompt. This does not close positions or
cancel pending orders. Start exactly one controller using section 2 below.
Use `resume` from section 6 only if there is a saved halt; ordinary stopped runs
do not require it. Check status in a second terminal and confirm:

- `controller_version: signal-risk-4`
- `cumulative_loss_gate: REMOVED_BY_OWNER`
- `loss_accounting_purpose: REPORTING_ONLY_NOT_ENTRY_BUDGET`

A fresh heartbeat proves activity; `orders_enabled` and `mode` show entry readiness.
If `WAITING_FOR_FRESH_SHADOW` appears, the first qualifying fresh signal still
performs the existing no-order rehearsal. Later eligible fresh signals can trade.
Previously rejected/historical signals are never replayed as new orders.
See `docs/p2_loss_gate_removal_20261015.md` for changes, tests and limitations.

## 1. Prepare MT5 and VS Code

1. Open MetaTrader 5 and connect the approved Exness **demo** account. Confirm it
   is connected; finish any login/startup dialog. Enter credentials only in MT5.
2. Enable **Algo Trading**. Existing Python/API trading permissions must also
   allow trading. Do not change your saved account, risk settings or approvals.
3. Open this repository in VS Code. Use **Python: Select Interpreter** and choose
   `venv\Scripts\python.exe`.
4. Open a PowerShell terminal. Run this setup in **each new terminal** used below:

```powershell
cd "E:\Work and Projects\NSU\freelancing_projects\trading_app\trade_ai"
.\venv\Scripts\Activate.ps1
```

No new environment, installation or `.env` changes are required for normal use.

## 2. START trading — Terminal A

If a controller is already running in another terminal, use that one; do not
start another. If uncertain, check status using section 3 first.

```powershell
python -m trading_app.services.p2_demo_run run --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"
```

**Leave Terminal A open.** This is the one normal trading start command.
Do not run a second command with `--pending-policy` in another terminal. Already
saved policies and approvals are reused; policy adoption is not a daily start step.

- With no `--seconds` option, the controller runs continuously until you stop it
  or a fault halts it. It has no one-hour trading-session expiry.
- Keep the PC awake, internet connected and MT5 running. Closing this chat does
  not stop the application. Closing its terminal, sleeping or shutting down the
  PC interrupts operation. There is no automatic start after a reboot.
- Startup text alone is not proof of readiness. Check section 3.
- Eligible fresh signals can place demo orders. Risk limits, unsupported or
  ambiguous instructions, stale data and broker failures can prevent actions.
- If the saved rehearsal is absent/invalid, the controller may first require a
  qualifying no-order rehearsal. `WAITING_FOR_FRESH_SHADOW` is not armed trading.
- If you immediately get `P2_DEMO_HALTED`, follow section 6; do not keep launching
  more controllers or delete files.

## 3. SHOW STATUS — Terminal B

Open a second terminal and run the setup from section 1, then:

```powershell
python -m trading_app.services.p2_demo_run status
```

Run it again a few seconds later to see whether the heartbeat advances.

| Output | Meaning / action |
|---|---|
| `CONNECTED_IDLE` or `RECORDING`, fresh advancing heartbeat | Controller is listening; separately check execution mode and errors |
| `run_mode: CONTINUOUS`, `session_expires_at: null` | No preset session expiry; not proof of health by itself |
| `mode: DEMO_EXECUTION`, `orders_enabled: true`, fresh heartbeat and no error | Eligible signals can place demo orders; each still passes its checks |
| `WAITING_FOR_FRESH_SHADOW` | Listening/rehearsing; not yet enabled for new orders |
| `orders_enabled: false` | New orders are not currently enabled; read `mode`, errors and reasons |
| `STALE_QUOTE` | Fresh broker prices are missing; new entries must wait |
| `stop_requested: true` / `P2_DEMO_STOP_REQUESTED` | Shutdown requested, not yet proof that the worker exited |
| `STOPPED` | Saved session is stopped; confirm Terminal A returned to the prompt |
| `STALE_PROCESS`, `CLOCK_REGRESSION`, `FAILED` or a halt error | Do not assume trading is healthy; inspect and use section 6 |

A saved report or an open MT5 window alone does not prove the bot is running.
No fresh signal/order is guaranteed merely because the process is connected.

## 4. STOP the controller safely

In Terminal B:

```powershell
python -m trading_app.services.p2_demo_run stop
python -m trading_app.services.p2_demo_run status
```

Alternatively, press **Ctrl+C once in Terminal A** for graceful shutdown.

1. Wait for Terminal A to return to its normal PowerShell prompt.
2. Repeat `status` and confirm `STOPPED`. A saved stop request alone is not enough.
3. If it fails/hangs instead, do not launch a replacement beside it; use section 6.

**This stops the application; it does not close positions, cancel pending orders,
undo a request already in flight or guarantee the account is flat.** A stop during
an order pair can leave only one allocation filled. Broker-accepted SL/TP remain
at the broker, but channel-message management stops when the bot stops.

## 5. SHUT DOWN COMPLETELY — bot off and no remaining trade exposure

If you want **no open trades and no pending orders**, use this sequence:

1. Stop the controller using section 4 and confirm Terminal A has exited. This
   prevents it opening another trade while you handle the account in MT5.
2. In MT5, open **Toolbox** (Ctrl+T), then the **Trade** tab. Verify you are viewing
   the intended Exness demo account.
3. For each position you deliberately want to close, right-click it and use
   **Close Position**, completing the confirmation. Closing realizes its current
   profit or loss. Do not use an opposite Buy/Sell order as a substitute: a hedging
   account can open another position instead.
4. For each pending order you deliberately want removed, use its **Modify or
   Delete Order / Delete** action. A pending order left at the broker can trigger
   after this application or the PC is shut down.
5. Verify the intended account has **zero open positions and zero pending orders**.
   If the market is closed or MT5 rejects an action, exposure is not cleared yet.
6. Stop any separate research collector or report watcher with Ctrl+C in its own
   terminal. Stopping the demo controller does not stop these other programs.
7. You may then close MT5, VS Code and shut down the PC.

There is **no documented automatic close-all/cancel-all command** in this guide.
The `stop` command is not one. If you prefer to retain positions, stop only the
controller using section 4 and understand that this is not a flat-account shutdown.
Manual MT5 closures must be reconciled before treating the next run as ready.

## 6. RESTART — after a normal stop, reboot or problem

### After a normal clean stop or reboot

Open/connect MT5, enable Algo Trading, open VS Code and run section 1's setup.
Confirm no old controller is running, then use the same start command:

```powershell
python -m trading_app.services.p2_demo_run run --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"
```

Check status in Terminal B. Missed historical signals do not become fresh orders.
If startup reports a saved halt, follow the recovery procedure below.

### After a saved halt, crash, interrupted order or uncertain shutdown

1. Read the error/status and confirm the old controller has ended. If its terminal
   is still active, request stop and wait; do not run recovery concurrently.
2. Check MT5's Trade tab for open positions and pending orders. Do not assume a
   failed command means no fill occurred.
3. With the configured demo connected, run **read-only reconciliation**:

```powershell
python -m trading_app.services.p2_demo_run resume --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"
```

4. Only if the result is **`P2_DEMO_RESTART_CHECK_PASSED`**, start separately:

```powershell
python -m trading_app.services.p2_demo_run run --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"
```

5. Check status again. `resume` itself does not start trading, close positions,
   cancel orders or reset losses. `READY_TO_START` still requires the `run` command.

Recovery is intentionally conditional: the current recovery path requires a flat
account and reconciled order records, plus matching account/settings/approvals. Open exposure, unknown fills, missing evidence or changed
identity can block it. If you choose to flatten, use section 5's MT5 steps; do not
close a trade solely to hide a reconciliation problem.

If recovery does not pass, keep the controller stopped and save the command's
output for diagnosis. Ask: **"Inspect the latest P2 demo halt and reconcile its
orders; do not place or close orders."** Diagnostics are under `data/p2/logs/`.
Never delete halt, ledger, approval or reservation files to force a restart.

| Problem | What to do |
|---|---|
| Saved halt | Wait for old process to exit, then run `resume`; start only after PASSED |
| MT5 connection/account error | Open the configured terminal, finish dialogs and verify the approved demo; retry recovery/start as appropriate |
| Another instance / session lock | Find and stop the existing controller; do not delete lock/session files |
| Clock error | Synchronize Windows time; then retry the required checks. Service-configuration changes require administrator rights |
| Resume blocked by open/unknown orders | Inspect broker positions/history and preserved ledger; do not assume an order failed or resend it |
| Stale heartbeat or a hung terminal | Request stop; if it cannot exit cleanly, obtain diagnosis before starting a replacement |

## 7. OPEN REPORTS

In Terminal B (these commands do not start trading):

```powershell
python -m trading_app.services.p2_management_audit
Start-Process ".\data\p2\reports\management_audit\index.html"

python -m trading_app.services.p2_account_report
Start-Process ".\data\p2\reports\account\index.html"
```

Reports show saved evidence. Check their generation/heartbeat times and refresh
or regenerate them; a browser page is not a live process-health check.
For analysis, ask: **"Analyze P2 demo results for [dates], including received
signals, skipped reasons, fills, channel-management actions and final outcomes."**

## 8. Research collector is OPTIONAL and SEPARATE

`p2_prospective_market watch` only records prices for research. It neither starts
nor replaces demo trading. It is not required by the normal `p2_demo_run run`
command. Its eight-hour limit does not limit the demo trading session.
See [p2_prospective_verification_20261008.md](p2_prospective_verification_20261008.md)
for collection commands; do not confuse the two terminal processes.

## Verification of this guide

Command names/options and stop/recovery behavior were checked against
`services/p2_demo_run.py` and `p2/demo/run_control.py` on 8 October 2026.
This was a documentation-only update: no trading, status, recovery, close or
cancel commands were executed, and no settings were changed. No runtime tests
were rerun. Previous implementation/test history remains in `docs/p2_handoff.md`.
