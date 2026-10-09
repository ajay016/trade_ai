# P2 shutdown repairs — 9 October 2026

## Confirmed failures

On October 8 at 21:28 Bangladesh time, a SELL filled 0.359 below its requested
price versus the saved 0.10 adverse-slippage allowance. The bot called the
verified protected position unconfirmed and stopped before allocation 2. The
position later closed for +USD 3.82. After recovery and restart, at 22:22 a Windows
sharing violation deleting a cached report propagated through the journal and
stopped the controller again. The old log did not identify the locked filename.

## Changes and boundaries

`p2/demo/engine.py::confirmed` now answers whether the known position has the
correct identity, side, size and protection. Price quality is checked separately
by `adverse_slippage` after submission. A confirmed first fill outside tolerance
records `P2_DEMO_SLIPPAGE_EXCEEDED` and enters `OPEN_PARTIAL`. Allocation 2 is
explicitly skipped and will never be resent for that signal, including after
restart. The controller continues monitoring and processing supported management
instructions. New entries remain blocked while that position is open, consistent
with the existing one-active-signal restriction. Broker-confirmed closure settles
the partial record automatically; subsequent eligible signals can execute.

If the second allocation already filled outside tolerance, both confirmed
positions remain monitored with a warning. No request is resent or auto-closed.
`native_groups.py` retires the unused reservation only when there is durable
skip proof and no native attempt. Group accounting uses actual fill risk.
Unknown fills, wrong volume, missing protection, lost acknowledgements, identity
changes and critical ledger failures retain their safe halt behavior. The 0.10
allowance, combined-risk limit, account approvals, lot sizes and loss limits are
unchanged. This is handling an already-filled order, not raising a price limit.

`p2/storage/cache_cleanup.py` now owns deletion of fixed report-cache filenames.
Windows sharing/lock errors 32/33 get bounded retries. Persistent locks produce
a durable `cleanup.pending.json` marker before the source mutation continues.
Logs include the exact safe relative filename and operation, without message
bodies or account credentials. Recorder heartbeat retries cleanup every 10 seconds;
startup/source reconciliation also retries. After unlock, cached content and the
marker are removed. Other access, path and storage failures are not swallowed.

`live_report_cache.py` and `report_cache.py` use that cleanup routine. Journal
redactions still commit and remove source records while cleanup debt is tracked.
The dynamic daily HTTP report refuses cached content when cleanup is pending;
the live exit-comparison writer refuses to republish over pending cleanup.
A local HTML file already opened/locked by another application cannot be remotely
erased from that application's memory. Its physical removal can remain pending
until the lock is released; status exposes this rather than claiming deletion
finished. Close that page/application if its cache remains pending.

Controller status and account HTML expose `report_cleanup_pending` and
`execution_warnings`. `controller_version` is `resilient-execution-3`.
The first execution error is preserved rather than overwritten by a subsequent
generic halt. The October 8 parser/edit fix remains included (parser 1.4.2).

## Verification

Tests include the observed 0.359 adverse-fill scenario; no second send; restart
without resend; confirmed close followed by a later signal opening a pair;
management of known slipped positions; second-allocation slippage; continued
signals during a locked report; deferred cleanup after unlock/restart; durable
redaction; exact-path logging; and a real Windows handle opened without sharing
on a temporary HTML file. Existing unknown-fill/protection tests remain.

The initial broader run had two errors in new test callback binding, corrected
in the test fixture. The subsequent 93-test focused run passed. The final affected
suite passed all 387 tests in 57.354 seconds. Tests use temporary files and
fake brokers; they do not establish profitability or continuous demo acceptance.

No real broker query/order, controller start/stop, recovery, or risk-setting
change was performed during this implementation. Existing halt/ledger files
were not deleted. P1 changes and both broker .env.example blocks are preserved.

## Load the repair

Open the repository in VS Code, select `venv\Scripts\python.exe`, and activate
the existing environment. If a controller is still running, first press Ctrl+C
once in its terminal and wait for the prompt. That does not close positions or
cancel pending orders. Keep MT5 connected to the approved Exness demo account.

```powershell
.\venv\Scripts\Activate.ps1
python -m trading_app.services.p2_demo_run status
```

Yesterday's durable halt is not automatically cleared by installing code.
If the status is halted/failed, run the existing read-only reconciliation:

```powershell
python -m trading_app.services.p2_demo_run resume --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"
```

Only after `P2_DEMO_RESTART_CHECK_PASSED`, start exactly one controller:

```powershell
python -m trading_app.services.p2_demo_run run --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"
```

Leave that terminal open. In a second activated terminal:

```powershell
python -m trading_app.services.p2_demo_run status
```

Check `controller_version: resilient-execution-3`, a fresh heartbeat and no blocking
error. `OPEN_PARTIAL`/slippage warnings describe a monitored single allocation,
not successful execution of two allocations. Cleanup warnings mean report files
are waiting for unlock; they are separate from execution health. If recovery
cannot prove a flat reconciled account, do not delete files or start a duplicate.

To request a graceful stop from the second terminal:

```powershell
python -m trading_app.services.p2_demo_run stop
```

Wait for the trading terminal's prompt. For full shutdown including exposure,
follow `docs/p2_demo_operator_guide.md`; stop alone never closes/cancels trades.

Optional offline verification:

```powershell
python -m unittest discover -s tests -p "test_p2_cache_cleanup.py"
python -m unittest discover -s tests -p "test_p2_demo_controller.py"
python -m unittest discover -s tests -p "test_p2_management_execution.py"
```

Expected result: `OK`. These checks include fault injection and do not use your
real account. No new dependency or .env changes are needed.

## Plan placement

This repairs Phase 2.3 guarded execution and Phase 2.1/2.2 monitoring reliability.
Operational acceptance remains pending observed broker results after restart.
Next is verifying continuity across fresh signals and management events; the
prospective data/ML plan is unchanged. No LLM/ML model was added, and no claim of
universal crash-free operation or profitable trading is made.
