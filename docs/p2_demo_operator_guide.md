# P2 demo trading: start, check, report and stop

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

## Dynamic management audit — 29 September 2026 (latest)

Phase2.1/2.2 saved instruction/action/lifecycle report and optional 60-second
watcher implemented;88 targeted tests passed. Actual report:119 supported receipts,
zero dynamic actions, policy not adopted; operational acceptance remains.
Commands/functions/results/full phase table: [p2_management_audit.md](p2_management_audit.md).
One-shot audit and account report were run; no trading/recovery/activation/ML/.env
change. Next implementation:3.1/3.2 causal exit decision/outcome dataset. P1 preserved.

## Dynamic channel management — 29 September 2026 (latest)

2.3b/c/d are implemented with 243 passing targeted tests; actual dynamic demo
acceptance remains. No orders/start/recovery or policy activation were run.
Use [p2_management_execution.md](p2_management_execution.md) for the exact current
commands, functions, fresh 222-message review, halt diagnosis and full phase table.
`adopt-management` is the one-time local policy save for the next run; `resume`
must pass for the existing halt before starting ONE trading controller.
Next: operational 2.1/2.2 lifecycle review and causal exit data under 3.1/3.2.
No .env/P1/sizing/risk changes. Historical instructions below remain historical.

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

## Account movement restart fix completed — 28 September 2026

Supersedes the earlier diagnosis-only notice. Added broker-evidenced, account-bound
cashflow/external-deal reconciliation in `p2/demo/account_movements.py`, used by
`NativeBroker.snapshot`; explicit read-only `recover_halt` admits new movements.
Sidecar `data/p2/demo/owner_demo/native.movements.json` preserves original ledger,
approvals and anchors. Deposits never reset gross losses; external negative deals
count. Unknown/controller-owned/changed/missing evidence still blocks. No automatic
recovery/order restart. Halt output now includes the saved cause and recovery step.

Actually run: 137 focused tests passed (12 new) across movements, native broker,
broker recovery, pending, controller, continuous and replacement tests. Real
read-only resume PASSED at 2026-09-28 04:25:32 UTC, with $390.46 balance/equity,
+$341.16 external cashflow, -$9.54 outside trading result, -$41.16 controller net,
$54.10 gross loss budget used, zero positions/pending/orders sent. Then status
returned READY_TO_START / STOPPED / last_error null. No controller started.

Owner can now run the original single start command; do NOT repeat recovery
unless a new fault requires it. VS Code existing venv, no .env changes:
`python -m trading_app.services.p2_demo_run run --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"`.
Check with `python -m trading_app.services.p2_demo_run status` in another terminal.
Detailed functions, tests, actual results, start/recovery/stop instructions:
[p2_account_movement_recovery.md](p2_account_movement_recovery.md).

Operational Phase 2 repair; research next remains Phase 4.1/4.2 bounded ML.
No P1, strategy, risk/lot, ICMarkets/Exness configuration or profitability change.

## Daily review added; start command unchanged - 26 September 2026

The exit-comparison page now automatically groups results by Bangladesh receipt
date and shows unscorable/partial/skipped signals plus saved monitor health.
It does not alter orders, promote an exit strategy or add an acceptance gate.
No further feature is required before Monday28 September's collection.
Use the single normal demo start in [p2_live_exit_comparison.md](p2_live_exit_comparison.md).
View `data/p2/reports/exit_comparison/index.html`; manual read-only refresh:
`python -m trading_app.services.p2_exit_comparison`. Current artifact:SCHEDULED,
NO_MATCHED_RESULTS and stale saved controller status; no new orders run by Codex.

## One demo start plus automatic TP1 comparison - 26 September 2026

See [p2_live_exit_comparison.md](p2_live_exit_comparison.md) for complete procedure,
limits, tests and phase status. No new .env keys, approval or second controller.
If old code is running, Ctrl+C and wait for its prompt before the next normal start.
Connect approved Exness demo/Algo Trading in MT5. VS Code interpreter: existing
`venv\Scripts\python.exe`.

```powershell
.\venv\Scripts\Activate.ps1
python -m trading_app.services.p2_demo_run run --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"
```

From Monday28 September new VIP confirmed pairs are tracked: actual split TP1/TP2
versus TP1-only simulation, no extra orders. Keep PC awake/MT5/internet available.
In a second activated terminal (read-only status/report):

```powershell
python -m trading_app.services.p2_demo_run status
Start-Process '.\data\p2\reports\exit_comparison\index.html'
# Optional manual refresh; normally auto-refreshed by the controller every~15s:
python -m trading_app.services.p2_exit_comparison
# Stop, or Ctrl+C in the trading terminal:
python -m trading_app.services.p2_demo_run stop
```

Check fresh advancing heartbeat and exit_comparison_state MONITORING (SCHEDULED
before Monday). The page alone does not collect. Stop leaves native orders and
server protection in place. Restarts mark unfinished simulations UNKNOWN rather
than invent downtime prices. Detailed existing account/acceptance/recovery commands
are in the guide. Codex has NOT started/stopped demo or placed an order this turn.
Already run: report refresh ->SCHEDULED/0signals;24 targeted comparison tests and
880 full P2 tests passed. No need to repeat those tests or any policy adoption.

## Current demo start and replacement policy — 25 September 2026

`LOSING_OPPOSITE_V1` EXECUTE was already saved for next run. Do not repeat adoption.
Full commands, optional modes, tests and failure meanings:
[p2_replacement_demo.md](p2_replacement_demo.md).

In VS Code select `venv\Scripts\python.exe`. If an old controller is running,
Ctrl+C and wait for its prompt before starting ONE controller:

```powershell
.\venv\Scripts\Activate.ps1
python -m trading_app.services.p2_demo_run run --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"
```

It runs continuously until stopped or a blocking fault; may send approved DEMO
close/open orders. No separate pending/replacement controller is needed.
In a second terminal after activation:

```powershell
python -m trading_app.services.p2_demo_run status
python -m trading_app.services.p2_account_report
Start-Process '.\data\p2\reports\account\index.html'
python -m trading_app.services.p2_demo_acceptance
Start-Process '.\data\p2\reports\acceptance\index.html'
# Optional report refresh loop; Ctrl+C stops the watcher only.
python -m trading_app.services.p2_demo_acceptance --watch
# Stop the trading controller, or Ctrl+C in its terminal:
python -m trading_app.services.p2_demo_run stop
```

Check an advancing fresh heartbeat and `replacement_mode: EXECUTE`; a stale saved
status is not proof it is running. Stopping leaves server SL/TP and pending orders.
Use `resume` only for a saved fault and verified flat read-only recovery, as the
guide explains. No `.env` edits. Existing native settings/caps remain.

Already run: adoption (no connection/order), report refresh, CLI help,
`python -m unittest discover -s tests -p 'test_p2_replacement.py' -q` (27 passed),
`python -m unittest discover -s tests -p 'test_p2*.py' -q` (856 passed).
No new native trade or historical profitability calculation was run.

## TP1 study is offline only — 25 September 2026

`python -m trading_app.services.p2_tp_exit` produces a saved-data comparison; it
does NOT start trading, close at TP1, change SL or activate ML/reversal. No demo
restart needed. Existing start/status/stop instructions remain. Results and exact
commands: [p2_tp_exit_analysis.md](p2_tp_exit_analysis.md).

## Offline funded comparison — 25 September 2026

The funded report update requires NO demo restart and changes no execution rules.
Losing-only opposite replacement and TP1-only exits remain research alternatives,
not active controller behavior. Existing owner start/status/stop commands remain.
Use `python -m trading_app.services.p2_vip_funded` only to regenerate the saved-data
analysis; it does not start trading. [Full commands/results](p2_vip_funded_analysis.md).
Older dated instructions to restart for earlier execution fixes are historical.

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

## Current recovery and restart instructions — 24 September 2026

Your resume output P2_DEMO_RESTART_CHECK_PASSED means recovery SUCCEEDED.
It cleared the old halt after checking that the old partial pair was closed;
it sent no orders and did not start trading. The79.53 balance and20.47 loss
refer to that earlier trade, not a new loss caused by resume.

At08:30:04 UTC (14:30:04 Dhaka), status showed your controller already running:
CONNECTED_IDLE, DEMO_EXECUTION, orders_enabled:true, no error, no open/pending
orders. This is a dated observation. It started while the repair was being
edited, so restart it ONCE now to load the completed version:

1. In the existing demo trading terminal, press Ctrl+C and wait for the normal
   PowerShell prompt. Do not launch a second controller while the first is active.
2. Keep MT5 connected to the approved Exness demo, with Algo Trading enabled.
3. In VS Code at the project root, select venv\Scripts\python.exe and run:

```powershell
.\venv\Scripts\Activate.ps1
python -m trading_app.services.p2_demo_run run --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"
```

In another activated terminal, check progress without starting another controller:

```powershell
python -m trading_app.services.p2_demo_run status
```

Fresh heartbeat + CONNECTED_IDLE/RECORDING + DEMO_EXECUTION + orders_enabled:true
means it is running and currently eligible to evaluate fresh signals for orders.
All approved entry/risk/exposure checks still apply. A missing account response
now gives WAITING_FOR_MT5 and orders_enabled:false. Collection continues and
monitoring retries every five seconds; successful complete reconciliation restores
readiness. Signals received during this pause are saved as skipped, never replayed.
The status includes broker_unavailable_since and broker_retry_in_seconds; account
balances/exposure during a pause are the last known snapshot (last_reconciled_at).

A wrong account/server, uncertain order, unreadable ledger or other hard failure
still HALTS. Inspect the error, then use the existing read-only resume procedure
only if a NEW durable halt needs recovery. Do not delete any state files. Startup
still needs MT5 available, and hung API calls retain the watchdog's fail-safe stop.
This fixes the missing-account-response case, not every possible MT5 failure.

To stop, press Ctrl+C in the trading terminal or use:

```powershell
python -m trading_app.services.p2_demo_run stop
```

Stopping does not close broker positions or remove their server-side protection.
No .env edits or new approval needed. PENDING_V1 remains saved; one normal run
command covers market and approved pending signals. Assistant ran status and
717 offline P2 tests, but did not run start/stop/resume or send orders. Older dated
notes below are historical; this section is the current restart instruction.

## Fill-confirmation repair commands — 21 September 2026

Assistant ALREADY ran read-only resume successfully and rebuilt the report.
Balance79.53, recorded loss20.47; controller STOPPED. No repeat resume needed for
this recovered halt. Owner controls startup; no .env or approval change.

```powershell
# VS Code, existing venv interpreter, project-root PowerShell:
.\venv\Scripts\Activate.ps1
# OWNER starts continuous demo execution; keep this terminal open.
python -m trading_app.services.p2_demo_run run --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"
# In another terminal: read status or request stop.
python -m trading_app.services.p2_demo_run status
python -m trading_app.services.p2_demo_run stop
# Open report already refreshed by recovery:
Start-Process ".\data\p2\reports\account\index.html"
# Optional verification, already run by assistant:
python -m unittest discover -s tests -p "test_p2_fill_confirmation.py" -q
python -m unittest discover -s tests -p "test_p2*.py" -q
```

Retained rehearsal is valid; no new rehearsal was imposed by this repair.
Fresh connected DEMO_EXECUTION/eligible quote enables qualifying signals.
If halted again, inspect the saved cause. Resume does not start collection or
send orders; open/uncertain exposures still block recovery. Never delete state.

## Owner controls startup — 21 September 2026

Owner clarified they will start P2 themselves from the VS Code terminal.
Do not start/restart a controller on their behalf without an explicit request.
Assistant stopped its background instance; verified STOPPED at21:05:28 UTC,
zero submission attempts/open positions, no error. Recovery already completed;
normal run is the next owner command. No need to repeat resume for this stop.

## If start prints P2_DEMO_HALTED

A previous fault left a durable halt. Repeating run cannot clear it. With MT5
connected to the approved Exness demo, and the previous controller stopped:

```powershell
# Read-only reconciliation; no orders placed or closed.
python -m trading_app.services.p2_demo_run resume --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"
# Only after P2_DEMO_RESTART_CHECK_PASSED, start continuous operation.
python -m trading_app.services.p2_demo_run run --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"
```

If resume refuses, inspect its reason; do not delete halt/ledger/approval files.
On21 September the assistant ALREADY recovered the previous identity-check halt
and started ONE background instance at03:03:52 Dhaka. Check status now; do not
repeat either command while it is running. This dated notice is not live status.

## Latest repair and error logs — 18 September 2026

One background continuous instance was restarted at17:06:31 UTC (23:06 Dhaka).
Do not launch another. Use status/stop below; Ctrl+C in another terminal has no
control over this background instance. No .env changes required.

Recoverable Telegram disconnects now retry continuously with backoff; status
shows reconnects/retry_in_seconds. Login/access faults and uncertain orders
still halt. Locked display-status snapshots may be skipped; persistent stale
status still triggers the watchdog. Financial ledger write failures always halt.

Errors are saved independently to `data/p2/logs/errors-<PID>.jsonl`, capped at
approximately2MB per file plus one rotated `.previous.jsonl`. They record UTC,
operation, affected runtime file, code location, exception/cause and OS codes,
without secrets or message bodies. If writing the error log fails, sanitized
records go to redirected stderr (`data/p2/logs/<launch>.err.log`). An error log
identifies the failed operation/file; it does not identify which external process
held a file lock. Do not assume persistent storage/network faults are fixed.

The recognized DOUBLE LOTSIZE provider note is recorded but cannot increase the
approved 0.01+0.01 lot pair. Recovered old signals remain historical and cannot
become live orders. Current session still requires its first fresh rehearsal.

Updated 18 September 2026. **Continuous operation is now implemented.** The
normal start command runs until you stop it or a fault requires attention.
It has no one-hour expiry. Your PC must stay awake with internet and MT5 running.
Closing this chat does not stop the application; shutting down the PC does.
There is no automatic Windows startup or VPS deployment.

## Start now or on Monday

Open the repository in VS Code, select `venv\Scripts\python.exe`, open a
PowerShell terminal at the repository root, and open MT5 connected to the
approved Exness demo account with Algo Trading enabled.

```powershell
.\venv\Scripts\Activate.ps1
python -m trading_app.services.p2_demo_run status

# Start continuously. Leave this terminal open. CAN place approved demo orders.
python -m trading_app.services.p2_demo_run run --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"
```

Do not add `--seconds 3600` for normal use: that explicitly requests a one-hour
session. `--seconds 60` remains available for an intentional short check.
Do not start a second controller if one is already running.

Your existing settings/approval persist. No .env edits or repeat approval needed.
Two positions per eligible signal: 0.01 lot to TP1 and 0.01 to TP2, original SL
on both. Entry distance $2 outside the entry range, publication allowance 300s,
processing allowance 10s after receipt; all approved risk/broker limits remain.
An entry-distance limit is not a stop-loss distance.

If no valid rehearsal exists, the first qualifying signal/batch checks the broker
requests without placing orders. Later eligible signals can execute. The rehearsal
signal is not recycled. No backfilled or pre-session signals become new orders.

## Check whether it is running

In a SECOND project terminal:

```powershell
.\venv\Scripts\Activate.ps1
python -m trading_app.services.p2_demo_run status
```

- `run_mode: CONTINUOUS`, `session_expires_at: null`: no scheduled expiry.
- `CONNECTED_IDLE` or `RECORDING`, recent heartbeat: connected/listening.
- `WAITING_FOR_FRESH_SHADOW`: qualifying no-order rehearsal still pending.
- `DEMO_EXECUTION`, fresh connected status, `orders_enabled: true`: eligible
  subsequent signals can place demo orders. This does not guarantee an order.
- `quote_quality: STALE_QUOTE`: monitoring continues, but entries require a fresh
  quote. An old weekend quote is not silently accepted for trading.
- `STOPPED`: this session is no longer collecting or trading.
- `STALE_PROCESS`, `FAILED`, `HALTED`: inspect; do not assume it is operating.
- `submission_attempts_total` counts attempted allocations; confirmed fills are
  separate. An open MT5 window or old report alone is not proof of operation.

Continuous Telegram recovery has no attempt-count expiry; bounded checks retain
retry limits. Disconnected MT5, unknown fills, identity changes and watchdog
faults can still stop the service. Continuous
means no preset expiry, not a promise that faults cannot happen.

## Normal stop

In the second terminal:

```powershell
python -m trading_app.services.p2_demo_run stop
python -m trading_app.services.p2_demo_run status
```

`STOP_REQUESTED` means the request was saved. Wait for `STOPPED` before shutting
down. The worker exits cooperatively, closes collection and reconciles broker
records. It normally takes seconds; a hung call has a watchdog deadline.
**Stop does not close positions or undo an order already in flight.** If a stop
arrives between the two allocations, a partial pair can require manual review.

Ctrl+C now requests the same graceful shutdown. A normal clean stop permits the
same start command later. If interruption/fault leaves an uncertain request,
the durable halt remains. Do not delete files to clear it.

## Checked recovery after a halt

If status reports `P2_DEMO_SHADOW_FAILED`, that is a redacted generic exception,
not proof that a provider signal or strategy failed. The controller now includes
`error_type` and repository-relative `code_locations` for diagnosis, without
printing exception text, credentials or local variables. Have the saved error and
order ledger checked before restarting. Do not clear a halt by deleting files.

18 September incident: a PermissionError at atomic status replacement stopped
collection. JSON replacement now retries transient Windows sharing denials up to
eight times (under one second total) without deleting/truncating the committed
file. Persistent access/disk errors still fail safely. Diagnostics include numeric
OS/Windows error codes. A real Windows locked-reader regression and full P2 tests
passed. The assistant restarted one background continuous instance after recovery;
use status before starting another. Missed messages remain historical, never orders.

Only after the old process has ended:

```powershell
# Read-only broker check; does NOT start trading, submit or close orders.
python -m trading_app.services.p2_demo_run resume --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"
```

Success is `P2_DEMO_RESTART_CHECK_PASSED`; status then says `STOPPED` and
`READY_TO_START`. Use the normal start command separately. Recovery requires a
flat connected approved demo account, reconciled closed orders, matching saved
identity/settings and an unexhausted loss budget. Unknown fills, incomplete pairs,
open positions, missing execution records or changed accounts remain blocked.
It preserves loss totals, order identities, approval and duplicate prevention.
If blocked, ask for inspection instead of deleting ledger/stop/approval files.

Recovery applies to the particular halt inspected. A later fault can create a
new halt and require checked recovery again. Always read current status.

## Reports and later analysis

```powershell
python -m trading_app.services.p2_account_report
Start-Process ".\data\p2\reports\account\index.html"
```

While the controller runs, it rebuilds the saved report about every 15 seconds.
Refresh the browser to see the latest file. It shows run duration, heartbeat,
order eligibility, attempts and available broker results/costs. A saved page is
not a live connection: check the generation and heartbeat times. The manual
report command also works while stopped.

Execution decisions now persist alongside retained source revisions, with decision
time, session time, settings version and result/rejection code. Rehearsal evidence
is also saved. Source deletion/retention applies to the attached decisions. Order
attempts and broker fill/closure/cost evidence remain in the execution ledger.
A complete per-trade visual timeline and billing/multi-user reporting are not
implemented. A crash can leave a decision incomplete; the order ledger is the
source for reconciliation, never an excuse to blindly resend.

Ask: "Analyze P2 demo results from Monday through today: signals, skipped/traded
reasons, entries/exits, TP/SL outcomes, profit and broker charges; identify gaps."
The assistant can inspect saved files. Do not paste credentials. An inactive chat
does not monitor the service; the running Python application does.

## Weekend and Monday

You can turn the PC off over the weekend. Stop gracefully and check MT5 for any
remaining positions first. Broker-accepted SL/TP stay at the broker; this app does
not monitor while the PC is off. On Monday, open MT5 and run the normal start
command. Run `resume` only if a previous interruption left a halt. Restart
reconciles existing execution records and does not trade missed historical posts.

## Verification and limits

Full P2 regression: **531 tests passed in 28.051s**. Final focused continuous-run
checks: **16 passed in 3.637s**. Invented-data tests cover execution after two hours,
short-lived native permits, stop between allocations, stale weekend quotes,
decision persistence/privacy, loss-preserving recovery, uncertain/open orders,
Ctrl+C, watchdog termination and stale report status. Tests do not establish
profitability or prove a real demo fill. Read-only actual MT5 recovery succeeded;
no orders were submitted and no historical strategy result changed.

```powershell
# Already run; optional repeats. No real native orders in these tests.
python -m unittest discover -s tests -p "test_p2_demo_continuous.py" -q
python -m unittest discover -s tests -p "test_p2*.py" -q
```

First actual eligible demo pair and its broker-confirmed closure are still to be
observed. Live-money trading, multiple accounts and server deployment remain off.
