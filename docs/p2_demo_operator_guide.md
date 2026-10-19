# P2 demo — start, status, stop and restart

## October 19: owner clarified sizing — approved request, not yet applied

The owner explicitly selected **0.02 lot per allocation: 0.02 TP1 + 0.02 TP2 =
0.04 lot per signal**. This supersedes the earlier proposed 0.01-per-allocation
size. No additional sizing approval is needed. This clarification did not explicitly
approve the proposed two simultaneous groups. Existing USD50 aggregate risk remains.

Runtime settings/approvals/ledgers have NOT been changed; no trading was started.
The previous activation digest/command below was prepared for 0.01 per allocation
and must not be used to activate the newly requested sizing. Next: preserve historical
ledger bindings while migrating the approved sizing and regenerate the workflow
proposal, then adopt only the approved concurrency limit. Do not simply overwrite
settings.proposed.json: existing signed policies bind to the old settings digest.
This turn inspected configuration code/docs only; no tests or broker actions ran.

Updated 19 October 2026. This is the operating guide; older implementation history
is in `docs/p2_handoff.md`, not a second set of start instructions.

**Code and offline acceptance through 2.3f are complete for the supported workflow.
The two-group policy is NOT yet adopted. Trading is NOT running from this work.
The original saved halt remains.**

The owner must approve/save the concrete policy below before calling the intended
concurrent workflow ready. The implementation did not start trading, send orders,
clear the halt or change risk/size settings. See
[p2_workflow_completion_20261019.md](p2_workflow_completion_20261019.md) for results,
limits and the complete phase table.

## 1. Open the project and MT5

Open this folder in VS Code:
`E:\Work and Projects\NSU\freelancing_projects\trading_app\trade_ai`.
Use **Python: Select Interpreter** → `venv\Scripts\python.exe`.
Open MT5 on the approved Exness USD demo, with gold visible and Algo Trading on.
Credentials belong in MT5/.env, never chat. No .env edits or reinstall are needed.

In each new VS Code PowerShell terminal:

```powershell
.\venv\Scripts\Activate.ps1
```

Keep the PC awake, internet connected and MT5 running while collecting/trading.
An inactive chat does not monitor the account.

## 2. One-time concurrent-workflow adoption — only if you approve these settings

The proposed policy permits **two simultaneous signal groups**, each with
**0.01 lot for TP1 + 0.01 lot for TP2**. At most four allocations can be open.
The existing **USD50 total gross-risk cap across all groups** is unchanged.
Explicit hedge/add-on entries require a complete fresh contract and one uniquely
owned original parent, with at most one child per original; they do not close the
parent automatically. Independent signals may also use free capacity.

The read-only preparation already passed. Do NOT repeat it unless you need a new
snapshot. Optional read-only command:

```powershell
python -m trading_app.services.p2_demo_workflow prepare --max-groups 2 --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"
python -m trading_app.services.p2_demo_workflow status
```

Expected: `P2_WORKFLOW_PROPOSAL_READY`. Preparing does not adopt or start anything.

**NOT RUN by the implementation. Running the following command is your explicit
approval of the exact two-group policy described above.** Stop any controller first.
It checks current flat-account evidence, preserves old journals and the saved halt,
and saves the policy for the next start. It sends no orders:

```powershell
python -m trading_app.services.p2_demo_workflow adopt --max-groups 2 --proposal-digest 0ecd375fea2a3c472e9f5d4949286a888e3f5d05e6eedf00691bb097ffad448d --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"
```

Expected: **`P2_WORKFLOW_ADOPTED`** (or `P2_WORKFLOW_ALREADY_ADOPTED`). Do not
hand-edit signed policy files, raise the risk cap or delete ledgers. The old
reservation file is preserved; a new generation holds verified settled history.
If the proposal changes, obtain the new exact proposal rather than copying an old
digest. Existing different policies require a separately reviewed migration.

## 3. Clear a saved fault by reconciliation — not by deleting files

The October19 inspection found a saved halt; therefore this is required before the
first start after adoption. This command was NOT run on the original account state
by the implementation. It sends no orders, but **can clear the saved halt**:

```powershell
python -m trading_app.services.p2_demo_run resume --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"
```

Continue only after **`P2_DEMO_RESTART_CHECK_PASSED`**. Recovery currently requires
zero open positions and zero pending orders, verified history and matching account
identity. If it reports open/unknown exposure, inspect MT5; do not blindly close
trades or erase files to force a pass. `resume` does not start trading.

For a diagnostic that preserves the original halt and journals:

```powershell
python -m trading_app.services.p2_demo_account recovery-check --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"
python -m trading_app.services.p2_demo_account recovery-status
```

## 4. START — Terminal A, ONE controller only

After adoption and successful recovery, when you want automated DEMO orders:

```powershell
python -m trading_app.services.p2_demo_run run --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"
```

**Run this once. Do not start another controller in a second terminal.** The saved
pending policy is already enabled; no separate SELL LIMIT command or second run
is needed. Omit `--seconds` for continuous operation: it runs until you stop it,
the PC/process stops, or a fault requires a halt. It is not a one-hour session.

Fresh supported VIP signals can place demo orders after the existing rehearsal
and execution checks. Historical/backfilled signals are never replayed as orders.
The source-age limit is 300 seconds; the separate 10-second limit is the local
processing backlog after receipt. A message one minute old is not automatically
rejected for exceeding ten seconds.

## 5. STATUS — Terminal B

```powershell
python -m trading_app.services.p2_demo_run status
```

Check twice a few seconds apart. A fresh advancing heartbeat, no error and
`CONNECTED_IDLE`/`RECORDING` mean the process is listening. For the intended
workflow also verify `max_active_groups: 2`, `linked_entries_enabled: true`,
`management_policy: CHANNEL_MANAGEMENT_V1` and `pending_policy: PENDING_V1`.
`run_mode: CONTINUOUS`, `session_expires_at: null` mean no scheduled expiry.

`mode: DEMO_EXECUTION` plus `orders_enabled: true` means eligible new signals can
submit. `WAITING_FOR_FRESH_SHADOW` means listening/rehearsal, not yet submitting.
`FAILED`, `STALE_PROCESS`, `CLOCK_REGRESSION`, stale heartbeat or `last_error`
require investigation. MT5 being open or a report page being visible is not proof
that the controller is healthy. Each entry still passes account-wide risk,
margin, freshness, distance, protection, ownership and capacity checks.

## 6. STOP — Terminal B, or Ctrl+C in Terminal A

```powershell
python -m trading_app.services.p2_demo_run stop
python -m trading_app.services.p2_demo_run status
```

Alternatively press **Ctrl+C once** in Terminal A. Wait until Terminal A returns
to its PowerShell prompt; confirm `STOPPED`. A saved stop request alone does not
prove shutdown. Never launch a replacement alongside an old worker.

**Stopping does not close positions or cancel pending orders.** Accepted SL/TP
remain at the broker, pending orders may still fill, and channel-driven management
stops while the application is off. An in-flight request cannot be undone by stop.

## 7. SHUT DOWN COMPLETELY, with no remaining exposure

1. Stop the controller and verify its terminal has returned to the prompt.
2. In MT5 open Toolbox (Ctrl+T) → Trade, on the intended demo account.
3. Deliberately close any positions you want closed using **Close Position**.
   An opposite Buy/Sell can open a hedge instead; it is not a substitute.
4. Deliberately delete any pending orders you want cancelled.
5. Verify zero positions and zero pending orders. If rejected/market closed,
   exposure has not been cleared. Closing realizes the current profit/loss.
6. Stop separate collectors/report watchers in their own terminals if present.
7. Then close MT5/VS Code or shut down the PC.

There is no automatic close-all/cancel-all command in this guide. If you intend to
keep positions, stop only the controller and understand the difference.

## 8. RESTART after a normal stop or a problem

After a normal clean stop/reboot: open MT5, activate the interpreter, ensure the
old process is gone, and run the **same single start command in section4**.
You do not need to adopt again. Missed historical signals remain historical.

After a fault/saved halt: status → inspect MT5 exposure → `resume` from section3 →
only after `P2_DEMO_RESTART_CHECK_PASSED`, run section4. If recovery fails, leave the
controller stopped and inspect the reason/log. Do not delete halt/ledger files.

Common failures:

| Result | Meaning / next action |
|---|---|
| `P2_WORKFLOW_ACCEPTANCE_REQUIRED` | Code/evidence changed; rerun the two offline acceptance commands in the implementation record. |
| `P2_WORKFLOW_PROPOSAL_NOT_APPROVED` | Digest differs from the exact proposed policy; review the current proposal. |
| `P2_DEMO_RESUME_REQUIRES_FLAT_ACCOUNT` | Positions/pending orders remain; no automatic closure occurs. |
| `P2_MT5_CHECK_TIMEOUT` | Terminal connection did not finish; check correct demo/login/dialogs, not policy files. |
| `P2_GROUP_GROSS_RISK_LIMIT` / `P2_GROUP_COUNT_LIMIT` | This new signal exceeds total risk or simultaneous groups; existing management continues. |
| `P2_LINKED_ENTRY_PARENT_AMBIGUOUS_OR_MISSING` | No unique applicable parent; no hedge/add-on is guessed. |
| Lock already held | Another controller/collector owns the resource; inspect its terminal before starting another. |

Private diagnostic files are under `data/p2/logs/`; source-aware error locations
are stored there. Never paste session material, credentials or account identifiers.

## 9. Reports and later analysis

Saved engineering acceptance (already generated):

```powershell
Start-Process ".\data\p2\reports\workflow_acceptance\index.html"
Start-Process ".\data\p2\reports\workflow_week_acceptance\index.html"
```

Refresh trading reports from saved evidence (does not start trading):

```powershell
python -m trading_app.services.p2_management_audit
Start-Process ".\data\p2\reports\management_audit\index.html"
python -m trading_app.services.p2_account_report
Start-Process ".\data\p2\reports\account\index.html"
```

Check generation/heartbeat timestamps; saved reports are not live monitoring.
Ask: “Analyze P2 demo results for [dates], including received signals, skipped
reasons, fills, management actions and final outcomes.” That is phase2.1–2.2.
The optional research collector is separate and does not replace this controller.
No ML, multi-user or live-money activation is implied by these commands.
