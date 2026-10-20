# October 20: SL20 second-allocation reservation repair

## Finding

The October 20 20:12:19 Dhaka `OPEN GOLD SELLS` message was received promptly.
Allocation 1 opened at 0.02 lot. Before allocation 2 was submitted, the refreshed
quote changed its computed SL20 protection and audit fields. Its reservation
still contained the first quote's request digest. `NativeGroups.capture()` raised
`P2_GROUP_REQUEST_CHANGED` during the second allocation's check, and the
controller persisted a halt. Repeated start commands encountered that same halt.

This was an execution defect, not a parsing failure or an operator mistake.
Earlier tests covered price changes with fixed stops and SL20 with stationary
quotes, but missed their combination. The new reproduction failed in all four
initial BUY/SELL and quote-direction cases before the fix.

Broker reconciliation at 20:42:27 Dhaka verified 21 historical attempts, no open
positions or pending orders, balance/equity $398.92. The latest first allocation
was CLOSED with broker profit -$39.63, zero commission/swap/fee. The second
allocation was not sent. This is one incident's result, not today's total P/L.

## Repair

`NativeGroups.refresh_unsent()` now updates only the never-attempted second
allocation's reservation when the approved SL20 calculation changes with a quote.
`NativeBroker.prepare_pair()` invokes it before the usual broker/account checks.

- Require the exact first request and verified protected first fill.
- Require one recorded engine leg, a RESERVED second allocation, no native
  attempt for it, and unchanged account/settings bindings.
- Keep volume, source, side, TP, deadline, lineage and all other contract fields
  unchanged. Recompute and verify the SL/audit from the original provider SL.
- Hold native and reservation locks; persist old/new requests for audit before
  any second send. Preserve or increase reserved risk/margin.
- Continue all existing freshness, margin, protection and admission checks.
- Never rewrite a sent request, resend an uncertain fill, or amend an open trade
  through this reservation operation.

No sizing, SL20/skip30, group-count, approval or environment setting changed.
This repair is Phase **2.3e–2.3f** maintenance. Phase **2.1–2.2** actual operational
acceptance remains; the separate Phase **3.2** bounded data-extension plan remains
next for research. A test pass does not promise all future wording or broker faults.

## Tests actually run

**207 tests passed:** 6 new regression tests, 114 adjacent native/group/SL20/
equity/provisional tests, and 87 concurrency/pending/management tests.

The new suite includes eight moving-quote BUY/SELL sequences, closes, restart
and subsequent entry; forbidden target/size/source/deadline/side/SL changes;
forged audit/first-leg changes; existing uncertain second intent; disk failure;
and recovery after reservation persistence but before second send.
These use fake broker effects, not real orders.

Ignored evidence: `data/p2/group_refresh_before.log`,
`group_refresh_regression.log`, `group_refresh_adjacent.log`,
`group_refresh_execution.log`. The first log deliberately records the failing
reproduction before the fix.

## Operator actions actually run and current restart procedure

The read-only `p2_demo_account recovery-check` passed outside the sandbox
(the sandboxed MT5 attempt timed out). It left production state unchanged.
Then `p2_demo_run resume` passed real broker reconciliation and cleared the saved
halt. A subsequent status check showed `STOPPED`, `READY_TO_START`, no error.
**No orders were sent; trading was not started. Do not repeat resume for this
already-recovered incident.**

Open this repository in VS Code and select `venv\Scripts\python.exe`.
In one terminal:

```powershell
.\venv\Scripts\Activate.ps1
python -m trading_app.services.p2_demo_run run --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"
```

In another terminal:

```powershell
.\venv\Scripts\Activate.ps1
python -m trading_app.services.p2_demo_run status
```

Check for a connected state, a recent heartbeat that advances on another status
call, and `last_error: null`. `STOPPED/READY_TO_START` means recovery succeeded
but the controller is not running. Do not open a second `run` process.

To stop, Ctrl+C in the running terminal and wait for its prompt, or:

```powershell
python -m trading_app.services.p2_demo_run stop
```

Stopping does not close positions or cancel pending orders. If a genuinely new
saved fault occurs, inspect status; the existing recovery command is:

```powershell
python -m trading_app.services.p2_demo_run resume --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"
```

Resume checks broker evidence and requires a flat account; it never closes trades.
Only start after `P2_DEMO_RESTART_CHECK_PASSED`. Do not delete halt or ledger files.

Optional regression rerun (already completed by Codex):

```powershell
python -m unittest discover -s tests -p test_p2_group_quote_refresh.py -v
```

Success is six tests with `OK`. It exercises the quote-refresh failure and guards
without connecting to MT5 or sending actual orders.
