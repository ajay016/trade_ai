# Durable group reservations — 3 October 2026

This implementation belongs to **Phase 2.3e**, following the controlled scenario
comparison. It builds the durable reservation component and exercises it alongside
existing native management in a fake broker. It does not activate hedge/add-on
orders or change the current controller's single-pair policy.

## What changed

`src/trading_app/p2/demo/group_reservations.py`:

- `GroupReservations.reserve()` locks and atomically persists both allocations
  before a future caller could submit either. Records bind to account, settings,
  limits, group role, parent and immutable per-allocation request digests.
- `reconcile()` consumes normalized, verified broker evidence. A missing allocation
  becomes UNKNOWN and keeps its reservation. Only verified terminal evidence
  releases that allocation. An opened trade cannot later be called a rejected
  entry, even after an intervening uncertain snapshot.
- `exposure()` sums gross risk and margin without cancelling opposite sides.
  Pending/reserved/uncertain orders count. Open and broker-booked pending margin
  are not subtracted twice from broker free margin; unknown margin is reserved
  conservatively. Equity, free margin and separate total caps constrain admission.
- One optional hedge requires an opposite direction and losing parent; one optional
  add-on requires the same direction and winning parent. At most one extra group
  is permitted until fully flat. A pending/unconfirmed parent cannot get an extra.
  The default maximum is one group; two is used explicitly in synthetic experiments.
- Stop tightening never recycles the original risk reservation while that allocation
  remains open. Evidence of a higher fill risk increases the reserve and can block
  new entries. Existing close/SL execution remains available outside this component.
- Atomic write failure returns no successful reservation. Restart retries return
  EXISTING, not permission to submit. Stale, changed, foreign or unowned snapshots
  are rejected. The file lock serializes this store's writers.

`src/trading_app/services/p2_group_reservations_selftest.py` runs eight invented
reservation/recovery steps using a temporary ledger, then writes a local report.
No real account/session/ledger is read or changed. `tests/test_p2_group_reservations.py`
adds 20 tests, including an existing native fake-broker management integration.

No `.env`/`.env.example` edits or new configuration keys were needed. Both broker
blocks, approvals, lots, loss limits, controller state and unrelated P1 work remain.

## Commands actually run and outcome

```powershell
.\venv\Scripts\python.exe -m unittest discover -s tests -p test_p2_group_reservations.py -q
.\venv\Scripts\python.exe -m unittest discover -s tests -p test_p2_workflow_execution.py -q
.\venv\Scripts\python.exe -m trading_app.services.p2_group_reservations_selftest
```

**20 new tests + 14 management regression tests passed.** The group test was rerun
after strengthening the native integration to inject a lost TP2-close acknowledgement.
The service returned `PASS`, `checks: 8`, `synthetic: true`, `orders_sent: 0`.
Its saved JSON was inspected. The eight-step risk sequence was
**20 → 20 → 40 → 40 → 30 → 20 → 0 → 20 dollars**, all invented amounts:

1. Reserve the original pair.
2. Restart and retry without doubling the reservation.
3. Reserve an opposite hedge without netting its risk against the original.
4. Keep all risk reserved and report BLOCKED when one fill is unknown.
5. Confirm TP1 closure: release only its allocation, even when runner SL tightens.
6. Close the original runner: the hedge still retains its own reservation.
7. Confirm the hedge closed: total reservation becomes zero.
8. Begin a new episode with an original pair.

The native fake-broker test verifies TP1 close + runner entry SL, ledger reload,
TP2 close with lost acknowledgement, and read-only history recovery. It observes
three fake native management calls total (two closes and one amendment), no resend.
Other tests cover account/settings mismatch, stale/future snapshots, insufficient
equity/margin, partial/unverified fills, risk increases, single-group defaults,
terminal conflicts and storage failure. These are software tests, not profitability
evidence or actual broker operational acceptance.

## What it cannot do yet

This component does not connect to MT5, authorize submissions, open hedges/add-ons,
or choose a profitable scenario. It trusts normalized evidence from its caller;
the production adapter must verify native ownership, fills, actual monetary stop
risk/margin, complete exposure and freshness before supplying that evidence.
The current controller does **not** call this component for entry admission yet.
The fake integration is not a complete production broker adapter. Reservations
do not guarantee maximum loss during gaps or actual available leverage.

No new historical analysis, source-message inspection, downloads, model fit or
real account inspection happened. The preceding 513-signal results are unchanged.
No trading was started/stopped and no actual orders were sent.

## Owner commands

Open this repository in VS Code and select `venv\Scripts\python.exe`. In PowerShell:

```powershell
.\venv\Scripts\Activate.ps1
# Open the report already generated; no need to rerun the tests/selftest above.
Start-Process ".\data\p2\reports\group_reservations\index.html"

# Optional offline repeat: no broker connection or orders.
python -m trading_app.services.p2_group_reservations_selftest
python -m unittest discover -s tests -p test_p2_group_reservations.py -q
```

Success is PASS for the service and OK for tests. The synthetic UNKNOWN-fill row
intentionally says BLOCKED; that is the expected protective result, not a failing
test. Missing dependencies/interpreter errors mean select the existing venv; do not
create a second venv. A lock conflict means another copy owns that report/store;
do not delete its lock. Storage failures must be resolved before trusting a new
reservation. Never delete a real execution or reservation ledger to clear a fault.

Existing demo operation, **not run this turn**:

```powershell
# ONE controller terminal only, when you intend to run approved demo execution:
python -m trading_app.services.p2_demo_run run --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"
# Separate terminal: inspect or request stop.
python -m trading_app.services.p2_demo_run status
python -m trading_app.services.p2_demo_run stop
# Saved account/management report refresh:
python -m trading_app.services.p2_account_report
python -m trading_app.services.p2_management_audit
```

This isolated component requires no trading restart. Do not launch a duplicate
controller. Stop/Ctrl+C does not close positions or cancel pending orders. For a
saved halt, inspect status, then use the existing read-only reconciliation:

```powershell
python -m trading_app.services.p2_demo_run resume --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"
```

Only start after RESTART_CHECK_PASSED. Full instructions remain in
[p2_demo_operator_guide.md](p2_demo_operator_guide.md).

## Plan accounting and next implementation

| Phase/subphase | Status |
|---|---|
| 1.1–1.2 pending entries | Existing implementation complete, preserved |
| 2.3a–b interpretation and allocation binding | Implemented; actual/unseen workflow acceptance remains |
| 2.3c–d direct close/amend/recovery | Prior implementation; regression tests pass, conditional future-price continuation still unsupported |
| **2.3e groups/aggregate risk** | Scenario study previously done; **durable reservation component + fake management integration done this turn**; native evidence/admission adapter remains |
| 2.3f integrated sequence/fault acceptance | Partial coverage; full controller sequence remains |
| 2.1–2.2 monitoring/reporting | Tooling exists; observed dynamic-demo acceptance pending |
| 3.1–3.2 ML data/preparation | Prior work preserved; no new readiness claim |
| 4.1–4.2 bounded ML evaluation | Pending; two families/max 12 fits unchanged |
| 5.1–5.2 shadow; 6.1–6.2 optional ML demo | Pending/conditional |
| 7.1–7.2 hosting | Pending, independent of ML after operational readiness |
| 8.1–8.3 multi-user/accounting/isolation | Pending |
| 9.1–9.2 real-money release | Pending, not authorized |

Next is the remaining **2.3e native evidence/admission adapter**, followed by
**2.3f full controller sequence tests**: obtain owned allocation evidence and
broker-calculated risk/margin, reconcile reservations, then reserve before entry
attempts. Preserve single-pair execution and existing signed limits during that
integration; the earlier scenario ranking does not authorize more exposure.
This is from the existing plan, not a new ML detour. After integrated checks,
2.1/2.2 needs observed dynamic-demo operation. P1's recorded next step is preserved.
