# Pending-order expiry confirmation fix — 28 September 2026

## Filled pending-order history repair - 1 October 2026, 00:54 Dhaka

Latest failure was P2_DEMO_RECONCILIATION_REQUIRED at September30 17:09:39 Dhaka,
after owner had restarted at15:08:56. Distinct from the identical-edit repair.
Two BUY LIMIT4181 orders filled; Exness history changed magic/SL/TP/expiry to0 and
type_time toGTC. Old verification incorrectly required resting-order fields after
fill. Exact opening deals retained strategy magic26091801 and confirmed ownership.
Those two trades later hit broker TP4185/4195: +$4/+14, actual read-only deal evidence.

Implemented pending.verify_filled_limit_order and state-specific native limit_evidence:
filled headers permit observed cleared metadata only; exact order/deal/position,
side, volume and live SL/TP validation remain. Resting and canceled orders retain
strict original contract checks. Added five broker-shaped regression tests including
no-deal/wrong-magic/missing-live-stop/changed-contract rejection.134 targeted tests
passed in17.398s. Before repair the real-shaped fill test failed reconciliation.

Actually ran read-only resume after repair: P2_DEMO_RESTART_CHECK_PASSED at
2026-09-30T18:54:06Z;12attempts reconciled, balance/equity449.08, zero open/pending,
halt cleared,0orders sent. Controller not started. Existing approvals/risk/P1 work
preserved. No .env change. Run only the regular p2_demo_run run command; recovery
already done. Full instructions: p2_pending_expiry_recovery.md (latest notice).
This is Phase1.2 pending-lifecycle repair; dynamic acceptance2.1-2.2 remains pending,
Phase4 research next unchanged. Tests do not establish error-free broker operation.

### Commands for this repair

Recovery already PASSED; no need to repeat it. Controller not started by agent.
In the repository's activated VS Code terminal, start ONE controller:

```powershell
python -m trading_app.services.p2_demo_run run --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"
```

In a second activated terminal:

```powershell
python -m trading_app.services.p2_demo_run status
```

Expect a fresh heartbeat, no last_error and connected state. Ctrl+C in the trading
terminal stops the controller without closing positions/canceling pending orders.
Never delete the ledger/halt files or start two controllers concurrently.

Tests ALREADY RUN, all fake/offline (134 tests, OK):

```powershell
python -c "import unittest; patterns=['test_p2_pending*.py','test_p2_native_broker.py','test_p2_demo_controller.py','test_p2_broker_recovery.py','test_p2_management_execution.py']; suite=unittest.TestSuite(unittest.defaultTestLoader.discover('tests',pattern=p) for p in patterns); result=unittest.TextTestRunner(verbosity=1).run(suite); raise SystemExit(not result.wasSuccessful())"
```

Five new tests cover cleared filled-history fields, wrong deal ownership, absent
deals, missing live stop and changed contract. No fake test proves all future
broker responses. Historical expiration fixes below remain distinct from this
filled-order repair. Initial/remaining TP policies and sizing were not changed.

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
