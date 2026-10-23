# First-fill slippage no longer cancels TP2

The owner requested removal of the rule that abandoned the second allocation
when the confirmed first fill exceeded the 0.10 slippage buffer. `Engine.execute`
now records the actual slippage as a warning and proceeds to the normal second-leg
checks. It rechecks the original deadline, current quote/entry distance, actual
first-fill protection and risk, available margin and group exposure before sending.
No uncertain order is retried. A funding/price/protection failure can still leave
one filled allocation; that failure is recorded separately.

The numeric buffer remains in cost/risk estimates and execution-quality reporting.
Its value is not an automatic post-fill TP2 cancellation threshold anymore.
Lot sizes, SL policy, group limits and the 2.00 entry-distance setting are unchanged.
Old saved PARTIAL_PAIR_SLIPPAGE records remain recoverable and are never backfilled
with a stale second order on restart.

## Tests

```powershell
python -m unittest discover -s tests -p "test_p2_slippage_continuation.py" -v
python -m unittest discover -s tests -p "test_p2_demo.py" -v
```

Success is OK. Synthetic tests cover the observed 0.119 adverse fill, OPEN NEW,
EXTRA, complete later details, TP1/SL-to-entry/TP2 closes, a consecutive new signal,
changed funding after first fill, second-order lost acknowledgement, duplicate
execution and preservation of legacy partial records. No real orders were sent.

## Applying the change

Python processes already running do not load this source edit. The owner must
restart when ready; this implementation does not stop or restart automation.
Follow [p2_project_start_commands.md](p2_project_start_commands.md): stop, wait for
process exit, start; use resume only if a saved halt requires reconciliation.
Existing trades and broker protection remain in place during a stop.

This is Phase 2.3e/f maintenance. The separately diagnosed missing/deleted source
blocking unrelated management is still unresolved. Removing this cancellation
rule does not claim that linking issue or ten-day operational acceptance is done.

Verification result: 120 offline regression tests passed. Private log:
`data/p2/slippage_continuation_tests.log`. No controller restart was performed.
