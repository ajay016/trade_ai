# P2 first-order quote-race repair â€” October 21, 2026

## Problem and correction

VIP message 17592, OPEN NEW GOLD SELLS, arrived at 01:43:14 Dhaka,
about 1.4 seconds after publication. Initial checks passed. The native adapter's
last price check proved no order had been submitted, but the engine immediately
settled both unsent allocations. Details message 17594 then had no positions to
update. This was not a lost Telegram message or a controller crash.

The engine now uses its existing maximum of three quote attempts for either
allocation. It revalidates the original receipt deadline, entry distance,
spread, SL policy, sizing, account and funding. The reservation adapter can
atomically rebind BOTH never-submitted requests after a first-leg quote rejection.
It requires the engine's no-send proof, no native attempts, and unused account-bound
reservations. Volume, target prices, source identity, lineage and deadline cannot
change; only freshly calculated entry/SL/risk fields can change. A filled first
allocation remains immutable while refreshing the second.

If a retry becomes ineligible before any new submission intent, the engine skips
the remaining allocation(s), records the reason and keeps listening. Exhaustion
still means a skip, not a guarantee of a fill. Unknown submissions, malformed
state and storage failures still stop execution. Read-only resume can reconcile
a crash after a proved-unsent first-pair reservation refresh, without opening or
replaying any trade. Status/journal decisions expose quote exhaustion or the
revalidation rejection instead of the vague PROVISIONAL_SETTLED outcome.

## Validation and limits

240 distinct tests passed: 179 actual tests in the first regression batch and
101 in the final batch, with 40 duplicates counted once. The final batch includes
all 13 new quote-retry tests plus controller/concurrency/native/recovery suites.
The first command also requested a nonexistent test module (loader error, no
failed executed test); corrected coverage used test_p2_demo_continuous and the
existing recovery modules. An initial pytest attempt found pytest not installed;
unittest required no installation. Sandbox temporary-file permissions blocked
fixture setup, so actual runs used the normal temporary directory outside it.

| Tested sequence/failure | Observed result |
|---|---|
| Incident OPEN + HIGH LOTSIZE + later details, actual wording/prices | Two fake fills, both amended to SL 4135, TP1 4117 / TP2 4105. |
| Two first-leg quote races, OPEN -> details -> overlapping EXTRA -> details -> SL/TP updates -> closes -> next BUY | Six fake allocations across three groups; four concurrently; correct targets; no halt. |
| Re-delivery of the same events | No additional fills or management requests. |
| BUY first-leg / SELL second-leg quote movement | Both allocations filled; already-filled first request immutable. |
| Three failed quote checks | Zero first-pair sends; explicit skip; next eligible signal filled. |
| Second-allocation exhaustion | First fill stayed protected; close and next signal succeeded. |
| Retry exceeds entry distance / original deadline | No stale/far entry; no controller halt; subsequent fresh signal filled. |
| Lost fill acknowledgement / generic post-submit price-code error | No blind retry; intentional halt. |
| Modified target/volume/deadline/lineage or existing native attempt | Reservation rewrite refused. |
| Reservation write failure | No order sent; intentional halt. |
| Crash after refresh, before send | Flat-account recovery retired unsent reservations without entry; missing proof was rejected. |

Machine-readable final test IDs/results: data/p2/quote_retry_tests.json.
First-batch executed IDs: data/p2/quote_retry_first_batch_ids.json.

These tests run the real async controller, supervisor, parser, journal, engine,
reservation logic and NativeBroker adapter with fake Telegram and broker APIs.
Quote movement is injected at the final native check AFTER group admission,
which reproduces the missed path. Earlier lifecycle tests did not establish
successful continuation at this precise first-leg boundary. Simulated fill
counts are not account trades, profits, or proof that every future signal fills.
No live demo orders were needed to reproduce this deterministic defect.

The existing demo process was not stopped/restarted. Its settings digest remains
b31eed49a6896db0613d28692081e5fb478ad60b0380619362db198bbdaf533d.
No .env or approval/risk settings changed; Exness and ICMarkets alternatives stay.
The running process has not loaded this repair. A controlled restart is required
when the owner permits it. Do not replay the old missed signal.

## Files and phases

- p2/demo/engine.py: bounded first/second-leg retry and ordinary retry rejections.
- p2/demo/native_groups.py: atomic rebind of proved-unsent reservations.
- p2/demo/run_control.py: explicit flat-account recovery of an empty unsent pair.
- p2/demo/controller.py: specific skip/rejection outcome in the journal/status.
- tests/test_p2_quote_retry.py: controller sequences and fault/corruption tests.

This is a Phase 2.3f reliability correction, with reservation work in 2.3e.
Previously implemented 2.3a-d parsing/linking/management stays in place; this
incident demonstrates why operational verification is separate from code tests.
2.1-2.2's ten active trading days and reconciliation remain. Phase 3.1 dataset
work and the Phase 3.2 extension remain intact. The next research implementation
is the remaining Phase 3.2 fixed experiment protocol/later untouched evaluation,
then conditional 4.1-4.2 model fitting/evaluation. Conditional 5.1-5.2 shadow,
6.1-6.2 ML-assisted demo, 7.1-7.2 hosting, 8.1-8.3 multi-user/accounting and
9.1-9.2 real-money release remain. This repair does not activate ML.

## Exact commands

In VS Code open the repository folder and select venv/Scripts/python.exe through
Python: Select Interpreter. In its PowerShell terminal:

```powershell
.\venv\Scripts\Activate.ps1
# Isolated fake-broker regression, no real orders. Success: OK.
python -m unittest discover -s tests -p test_p2_quote_retry.py -v
# Read the existing controller status from a second terminal.
python -m trading_app.services.p2_demo_run status
```

Only when YOU choose to reload the tested fix (not executed by this task):

```powershell
# Request stop, then wait for the original run terminal to return to its prompt.
python -m trading_app.services.p2_demo_run stop
# If a saved halt exists, read-only reconciliation; never delete the ledgers.
python -m trading_app.services.p2_demo_run resume --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"
# After a clean stop, or P2_DEMO_RESTART_CHECK_PASSED if resume was required,
# start ONE controller. Do not run a second controller alongside the first.
python -m trading_app.services.p2_demo_run run --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"
```

Stop does not close positions or remove broker SL/TP. Resume requires a flat
account; if it reports RESUME_REQUIRES_FLAT_ACCOUNT, do not force it or delete
state. Inspect the outstanding positions/recovery reason first. A normal stop
without a saved halt does not require resume. Do not attempt this optional halt
recovery concurrently with a running controller.

```powershell
# In another terminal, verify a fresh heartbeat, orders_enabled=true,
# DEMO_EXECUTION, and last_error=null. These are readiness, not a fill guarantee.
python -m trading_app.services.p2_demo_run status
python -m trading_app.services.p2_account_report
Start-Process ".\data\p2\reports\account\index.html"
```
