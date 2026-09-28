# P2 account movement recovery — 28 September 2026

The repeated startup halt was a supported-command/unsupported-accounting bug:
the controller expected the original $100 plus only its own trade results. The
broker also recorded a +$341.16 balance adjustment and an outside trade result
of -$9.54. Controller trades totaled -$41.16; the actual balance was $390.46.
No inference is made about who placed the outside trade.

## Correction and limits

`p2/demo/account_movements.py` now reconciles dated, uniquely identified MT5
history events against the account-bound ledger and balance. It saves an ignored
`data/p2/demo/owner_demo/native.movements.json` sidecar. Original submissions,
account binding, starting balance, approval and loss anchors are not reset.
Cash adjustments are separate from controller and external trading results.
Deposits do not erase the gross loss budget; withdrawals are not trading losses.
External negative deal amounts count conservatively even if later profits occur.

`NativeBroker.snapshot` uses the verified movements in account reconciliation and
the loss calculation. New external movements require explicit **read-only resume**;
an armed controller cannot silently admit them. `recover_halt` temporarily permits
this inspection, disarms it afterward, and retains its existing flat-account,
exact-order-history and loss-limit checks. No automatic resume or order restart
was added. `p2_demo_run` now prints the saved fault code when startup is halted.

Missing or duplicate history, changed previously recorded evidence, mismatched
account identity, unmapped controller deals, unsupported monetary event types
and unexplained residual balances still block. History is bounded to 10,000
deals; larger histories require a later paginated extension. Recovery does not
place orders, close positions, cancel pending orders or complete missing legs.
This is an operational Phase 2 correction, not an ML/strategy change.

## Actual verification

137 focused tests passed across the seven files below, including 12 new tests.
They cover this balance-change shape, persistence/restart, loss preservation,
duplicate/missing/changed history, unsupported entries, controller-deal ownership,
explicit recovery and startup diagnosis. Existing order, pending, recovery,
continuous-run and replacement tests passed; no full P1 suite was run.

Already run successfully (no need to repeat):

```powershell
python -m unittest discover -s tests -p 'test_p2_account_movements.py' -q
python -m unittest discover -s tests -p 'test_p2_native_broker.py' -q
python -m unittest discover -s tests -p 'test_p2_broker_recovery.py' -q
python -m unittest discover -s tests -p 'test_p2_pending_native.py' -q
python -m unittest discover -s tests -p 'test_p2_demo_controller.py' -q
python -m unittest discover -s tests -p 'test_p2_demo_continuous.py' -q
python -m unittest discover -s tests -p 'test_p2_replacement.py' -q
python -m trading_app.services.p2_demo_run resume --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"
python -m trading_app.services.p2_demo_run status
```

Real recovery at 2026-09-28 04:25:32 UTC returned
`P2_DEMO_RESTART_CHECK_PASSED`: balance/equity $390.46, external cashflow +$341.16,
external realized -$9.54, controller realized -$41.16, loss budget used $54.10,
zero positions, zero pending orders and **zero orders sent**. The gross-loss
budget differs from net loss because profitable deals do not cancel losing deals.
The existing historical one-leg pair was reconciled closed, not resubmitted.
Status then returned `P2_DEMO_READY_TO_START`, `STOPPED`, `last_error: null`.
This is a point-in-time verification, not a guarantee about later account state.

## Start now

In VS Code, use the existing `venv\Scripts\python.exe` interpreter. MT5 must be
connected to the approved Exness demo. No `.env` or broker example changes needed.
Recovery above is already done; start **one** controller from your terminal:

```powershell
.\venv\Scripts\Activate.ps1
python -m trading_app.services.p2_demo_run run --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"
```

Check in another activated terminal:

```powershell
python -m trading_app.services.p2_demo_run status
```

A recent heartbeat and connected state show that it is running; `READY_TO_START`
and `STOPPED` mean it is not yet running. A future new fault must be diagnosed by
its printed code. For new supported external movements, run the read-only
`resume` command above; only after `P2_DEMO_RESTART_CHECK_PASSED` start again.
Do not delete a halt or ledger to bypass unresolved evidence. Stop intentionally
with Ctrl+C or `python -m trading_app.services.p2_demo_run stop`; this does not
close positions or cancel pending orders. Full operation:
[p2_demo_operator_guide.md](p2_demo_operator_guide.md).

No controller was started this task. Demo strategy, lot allocation, risk limits,
P1 work and its next step were unchanged. P2 research next remains Phase 4.1/4.2
bounded independent-market ML training/evaluation, alongside prospective demo
collection; this accounting repair supplies no new strategy profitability result.
