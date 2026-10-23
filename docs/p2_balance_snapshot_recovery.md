# Balance/history snapshot race repair

## What changed

MT5 supplies account balance, positions, pending orders and deal history through
separate API calls. A TP/SL closure between those calls could combine the old
balance with the new realized profit and immediately raise
`P2_DEMO_UNRECONCILED_BALANCE_CHANGE`. A saved halt then blocked every subsequent
start until explicit recovery, even after the broker records became consistent.

The native adapter now repeats the entire read-only observation up to three
times, waiting 0.1 seconds between failed reads. It retries only balance mismatch,
new unmapped controller deals, incomplete account history and exposure changes
during collection. Each attempt recomputes the deal totals and position ownership.
Before returning it checks the balance and structural position/order state again.
Zero-net closes and pending fills are therefore detected even without a balance
change. Ordinary floating profit changes do not cause retry. Equity and available
margin use the final validated account response.

No order submission or management operation is retried by this mechanism.
Persistent discrepancies still block. Identity failures, duplicate deals, changed
historical records and uncertain submissions retain their existing handling.
New external account movements still require explicit disarmed recovery.
The existing 0.02-dollar accounting tolerance and all signed risk settings remain
unchanged. The mechanism reduces inconsistent reads; it cannot make independent
broker APIs atomic or guarantee that a broker never changes after the last read.

Local retry evidence is written to
`data/p2/demo/owner_demo/native.snapshot-check.json`: recovered/blocked outcome,
failed-read codes, and numeric reconciliation operands where available. It contains
no account login, credentials or channel text. This ignored diagnostic is private;
a failed diagnostic write does not undo a successfully recovered observation.

## Files and phase

- `src/trading_app/p2/demo/native_broker.py`: bounded full-snapshot retries,
  structural exposure comparison and local diagnostic output.
- `src/trading_app/p2/demo/account_movements.py`: numeric mismatch evidence.
- `tests/test_p2_snapshot_race.py`: native-shaped closure, fill and fault timing.
- `tests/test_p2_controller_stream.py`: real controller/supervisor code with fake
  transport/broker, including a TP closure during reads and subsequent signals.
- `src/trading_app/p2/demo/acceptance_matrix.py`: permanent acceptance scenarios.

This is Phase 2.3 reconciliation/reliability maintenance, including 2.3f regression
acceptance. It does not complete Phase 2.1-2.2's ten-day operational review or
change the ML plan. Phase 3.2 experiment protocol remains the next research work;
MetaApi migration follows the agreed demo observation period and separate testing.
No `.env.example` change is needed; Exness and ICMarkets presets are retained.

## Test results

Validation completed: 14/14 snapshot-race tests, 16/16 full controller-stream
checks, 104/104 related broker/accounting/pending/recovery/report-tooling checks,
and 202/202 fixed acceptance cases (workflow-acceptance-13). Final-source saved
week replay: 780 messages, 160/160 reviewed expectations passed, 620 unlabelled,
zero halts. The replay uses synthetic quotes/fills and is not profit evidence.
Startup acceptance/source-digest validation passed. All orders were simulated.
Operational acceptance and real runtime observation remain pending.

## Run and test

Open the repository folder in VS Code, select `venv/Scripts/python.exe` using
**Python: Select Interpreter**, and use a PowerShell terminal in that folder.

```powershell
.\venv\Scripts\Activate.ps1
# Fake broker only: timing races and full controller sequences.
python -m unittest discover -s tests -p test_p2_snapshot_race.py -v
python -m unittest discover -s tests -p test_p2_controller_stream.py -v
# Full fixed offline acceptance; real broker and Telegram imports are blocked.
python -m trading_app.services.p2_workflow_acceptance
# Saved local week replay; no live Telegram session or broker orders.
python -m trading_app.services.p2_workflow_week_acceptance --input data/p2/reports/week_messages_20261012_16.json --expectations data/p2/reports/week_workflow_expectations_20261022.json
```

Unittest success is `OK`; fixed acceptance must be `OFFLINE_ACCEPTANCE_PASSED`.
Private saved-week inputs are local prerequisites, not files distributed in Git.

The repair does not automatically clear a saved halt or reload a running Python
process. The owner controls recovery and startup. If already running, stop it
first and wait for that terminal to return to its prompt. Do not run two controllers.

```powershell
# Read saved status; this does not connect or send orders.
python -m trading_app.services.p2_demo_run status
# Only if running and you intend to reload: request a graceful stop.
python -m trading_app.services.p2_demo_run stop
# Optional read-only recovery preview on copied ledgers; does not clear the halt.
python -m trading_app.services.p2_demo_account recovery-check --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"
# If halted: reconcile and clear only a successfully recovered saved halt.
python -m trading_app.services.p2_demo_run resume --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"
# Only after P2_DEMO_RESTART_CHECK_PASSED (or no saved halt), start ONCE.
python -m trading_app.services.p2_demo_run run --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"
# In another terminal, verify a fresh heartbeat and absence of a saved error.
python -m trading_app.services.p2_demo_run status
```

Stopping the controller does not close positions or cancel pending orders. A
persistent balance mismatch still requires investigation: retain the halt,
ledgers and new numeric diagnostic rather than deleting them or repeatedly
trying startup. A passing offline report does not prove the owner-run process
has loaded this version or passed live operational acceptance.
