# Pending-order expiry confirmation fix — 28 September 2026

## Cause and observed evidence

The 16:03:58 Dhaka SELL LIMIT request used expiration epoch 1790593438
(17:03:58 Dhaka). The exact broker history ticket recorded expiration
1790593380 (17:03:00 Dhaka), state EXPIRED, unchanged price/volume/SL/TP,
zero position ID and no fill. The broker floored expiry to a minute boundary.
Exact-second comparison incorrectly returned UNKNOWN, causing
P2_DEMO_FILL_UNCONFIRMED and P2_DEMO_RECONCILIATION_REQUIRED. This was a new
incident after the earlier account-movement recovery, not that earlier bug.

## Change

`src/trading_app/p2/demo/pending.py::verify_limit_order` accepts exact requested
expiry or its earlier minute boundary only. It does not accept arbitrary shifts,
extended expiry, changed order fields, absent broker evidence or different tickets.
Both live pending and historical expired orders use this check. Requests, ledger
identities, risk limits and original approvals are preserved. No uncertain order
is resent. Existing history/deal checks still establish no-fill expiry.
`tests/test_p2_pending_native.py` adds four regression tests for live confirmation,
partial-pair recovery, invalid expiry changes and altered order fields.

## Validation actually performed

Before the fix, the regression tests reproduced both original errors.
After the fix, 35 pending-order tests and 106 related tests passed (141 total).
The venv has no pytest; verification used its standard-library unittest runner.

From this repository in VS Code, select the existing venv interpreter, then:

```powershell
python -m unittest discover -s tests -p test_p2_pending_native.py -q
```

Success: `Ran 35 tests` and `OK`. These tests simulate brokers and send no orders.
Related suites tested: test_p2_native_broker, test_p2_broker_recovery,
test_p2_demo_controller, test_p2_demo_continuous, test_p2_account_movements,
test_p2_replacement.

## Actual recovery and current state

Ran the existing recovery command after the fix:

```powershell
python -m trading_app.services.p2_demo_run resume --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"
```

At 14:40:19 UTC / 20:40:19 Dhaka it returned P2_DEMO_RESTART_CHECK_PASSED:
4 tracked attempts, 2 recovered partial pairs (including the older one),
0 open positions, 0 pending orders and 0 orders sent. Balance/equity $390.46;
gross loss budget used $54.10. Status subsequently returned READY_TO_START,
STOPPED, last_error null. Halt cleared through normal broker reconciliation;
no ledger deletion, reset, direct halt bypass, controller start or order submission.

The owner can now start with:

```powershell
python -m trading_app.services.p2_demo_run run --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"
```

In another terminal:

```powershell
python -m trading_app.services.p2_demo_run status
```

Do not repeat recovery merely because the controller is STOPPED: it has already
passed and trading has not been started. Any new reconciliation failure needs its
own broker evidence; do not delete ledger or halt files. This repair does not
replay missed signals or prove future profitability. Research priorities unchanged.
