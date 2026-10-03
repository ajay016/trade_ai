# Native group admission — 3 October 2026

The Phase **2.3e** reservation component is now connected to native demo entry
admission and controller reconciliation. This is a single-pair integration under
the existing approved settings. Hedge/add-on execution is still disabled.
No actual MT5/Telegram connection, orders, controller restart, training or data
collection was performed in this implementation turn.

## Implementation and purpose

- `src/trading_app/p2/demo/native_groups.py`: `NativeGroups.capture()` joins the
  account-bound native attempt ledger, engine requests, native positions/orders
  and verified fill/terminal evidence. It checks stable exposure and ownership,
  then supplies normalized proofs to the reservation store. `amounts()` uses native
  `order_calc_profit` and `order_calc_margin`, including the existing slippage and
  cost buffers. `admit()` reserves both allocations before the first send intent
  and rechecks reservations before the second. `sync()` is read-only toward MT5
  and serialized against native entry submission.
- `native_broker.py`: `submit()` now runs group admission before recording the
  native attempt, followed by existing native checks and fresh authorization/
  deadline checks. Only the original native sender can submit; the adapter cannot.
- `controller.py`: periodic reconciliation updates the reservations and exposes
  `group_reservations` in status. Reservation errors block advertised entry readiness
  and are privately logged; they do not independently disable valid risk-reducing
  close/SL instructions. Native admission independently rechecks entry eligibility.
- `group_reservations.py`: accepts verified RESERVED evidence for allocations whose
  native send intent was never recorded, updates their money estimates, and still
  refuses to turn an already opened allocation back into an unsent reservation.
- `run_control.py` and `engine.py`: read-only resume can retire a proven-unsent
  allocation when the account is flat, the account-bound reservation matches, and
  the intact native journal contains no attempt for it. It records NOT_SENT and
  never resends it. A persisted unknown attempt cannot use this path. Group state
  is reconciled before restart success/clearing the halt, preserving interruption
  safety. The original loss budget and ledgers remain intact.
- `tests/test_p2_native_groups.py`: 14 new fake native/controller integration tests.

Entry price and calculated risk can refresh between allocations, as before.
The group contract binds everything else (including size, SL/TP, side, allocation,
source and deadlines); exact submitted requests remain in the engine/native ledgers.
Repricing is not permission to alter protection or bypass broker risk checks.

The adapter enforces one active group and the existing combined-risk limit. The
gross margin ceiling derives from the existing baseline equity, with current free
margin and the original native risk/margin checks still applied. It adds no user
configuration, approval or new exposure allowance. No `.env` or `.env.example`
changes were needed; ICMarkets and commented Exness blocks are preserved.

Existing installations without a group ledger return NOT_INITIALIZED; this does
not block management of legacy owned positions. The next new admitted pair creates
the group store beside the native ledger as `<native-ledger-stem>.groups.json`.
It contains hashed ownership/request bindings and amounts, not Telegram bodies or
credentials. Do not delete it to clear a fault. Existing account/engine checks still
prevent a new pair while legacy exposure remains open.

## Tests actually run and conclusion

**209 unique targeted tests passed**:

| Test module | Tests |
|---|---:|
| test_p2_native_groups.py | 14 |
| test_p2_group_reservations.py | 20 |
| test_p2_native_broker.py | 22 |
| test_p2_demo_controller.py | 21 |
| test_p2_pending_native.py | 40 |
| test_p2_management_execution.py | 26 |
| test_p2_workflow_execution.py | 14 |
| test_p2_demo_continuous.py | 16 |
| test_p2_replacement.py | 27 |
| test_p2_broker_recovery.py | 9 |

The affected recovery suites were rerun after adding group reconciliation before
resume reports success. Counts above are unique tests, not inflated by repeat runs.
A new test initially exceeded its old fake quote age after an extra reconciliation;
the fixture now supplies a fresh invented tick. Production freshness checks were
not relaxed. Redundant preflight work was also removed, retaining the final native
check after reservation and before submission.

Checks demonstrate two-leg reservation before the first fake send, verified per-leg
release, restart without resend, broker-calculated money, second-entry price
refresh, blocked unknown fills/unowned exposure, zero sends on failed reservation
writes/calculations, and read-only retirement of wholly/partly unsent pairs. A
management test confirms a group reconciliation error does not prevent TP1 close
and runner SL protection. Existing pending cancellation/expiry, replacement,
continuous operation and broker outage tests also pass.

Conclusion: the reservation component now participates in the actual entry code
path rather than remaining an isolated demonstration. This is software evidence,
not a new trading outcome or actual broker acceptance. The earlier 513-signal study
is unchanged. No claim is made that all possible broker failures are covered.

## Commands

Open this repository in VS Code and select `venv\Scripts\python.exe`. In PowerShell:

```powershell
.\venv\Scripts\Activate.ps1
# ALREADY RUN; optional repeat, no MT5 connection or orders:
python -m unittest discover -s tests -p test_p2_native_groups.py -q
```

To repeat the full targeted set already run:

```powershell
foreach ($testFile in @('test_p2_native_groups.py','test_p2_group_reservations.py','test_p2_native_broker.py','test_p2_demo_controller.py','test_p2_pending_native.py','test_p2_management_execution.py','test_p2_workflow_execution.py','test_p2_demo_continuous.py','test_p2_replacement.py','test_p2_broker_recovery.py')) {
    python -m unittest discover -s tests -p $testFile -q
    if ($LASTEXITCODE -ne 0) { throw "Failed: $testFile" }
}
```

Success is OK for every test module. No need to rerun unchanged tests.
These existing operator commands were **not run** in this turn:

```powershell
# ONE controller only. Your next start loads the updated code.
python -m trading_app.services.p2_demo_run run --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"
# Separate activated terminal:
python -m trading_app.services.p2_demo_run status
python -m trading_app.services.p2_demo_run stop
# Refresh existing saved-data reports:
python -m trading_app.services.p2_management_audit
python -m trading_app.services.p2_account_report
Start-Process ".\data\p2\reports\account\index.html"
```

An already running Python process does not load this update automatically. Stop
and restart once when you intend to load it; do not run a duplicate controller.
Stop/Ctrl+C does not close positions or cancel pending orders. No weekend start is
needed to repeat the offline tests. If a saved halt prevents startup:

```powershell
python -m trading_app.services.p2_demo_run resume --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"
```

Only start after P2_DEMO_RESTART_CHECK_PASSED. Resume is read-only toward the broker.
The full operating guide remains [p2_demo_operator_guide.md](p2_demo_operator_guide.md).

`group_reservations.status` is NOT_INITIALIZED before the first new reserved pair,
RECONCILED after verified accounting, or BLOCKED on uncertainty/limit failure.
Its `execution_eligible: false` means the accounting result is never an order
permit; the top-level controller readiness and normal approvals remain authoritative.
P2_GROUP_BROKER_CALCULATION_UNAVAILABLE means MT5 could not supply the required
money calculation; P2_GROUP_EXPOSURE_CHANGED means the snapshot moved during the
check; mismatched request/account/store means stop and inspect private diagnostics.
Do not remove ledgers or bypass a block. A lost acknowledgement remains uncertain
unless verified history resolves it. Nothing here promises an unattended retry.

## Plan accounting

| Phase/subphase | Status after this turn |
|---|---|
| 1.1–1.2 pending entries | Existing implementation retained; native regressions pass |
| 2.3a–b interpretation/binding | Implemented; broader sequence acceptance remains |
| 2.3c–d direct management/recovery | Implemented; integration regressions pass; conditional future-price continuation remains unsupported |
| **2.3e groups/risk** | Scenario comparison, durable reservations and **single-pair native adapter implemented**; simultaneous hedge/add-on execution remains disabled/unapproved |
| **2.3f sequence/fault acceptance** | Partial integrated coverage now; **next planned package** is the complete approved-policy sequence matrix and explicit unsupported-case disposition |
| 2.1–2.2 monitoring/reporting | Tooling exists; real dynamic-demo operational acceptance pending |
| 3.1–3.2 dataset/preparation | Existing work preserved; no new readiness claim |
| 4.1–4.2 bounded ML evaluation | Pending; two families/max 12 fits retained |
| 5.1–5.2 ML shadow; 6.1–6.2 optional ML demo | Pending/conditional |
| 7.1–7.2 hosting; 8.1–8.3 multi-user; 9.1–9.2 real release | Pending; real-money execution not authorized |

Next is **2.3f**, from the existing plan: consolidate end-to-end channel sequences,
entry/pending/management/restart faults and expected skips into one acceptance
matrix for the current approved policy. Do not silently count unsupported hedges
or conditional continuations as successful execution. Then collect 2.1/2.2 observed
dynamic demo evidence. P1's latest recorded state and unrelated changes are preserved.
