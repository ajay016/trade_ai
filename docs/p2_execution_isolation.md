# October 29: controller continuity and Telegram delivery repair

This repairs Phase 2.3e/f execution/recovery behavior. It does not complete the
ten-trading-day operational acceptance or implement ML. No risk settings change.

## What failed

The 20:14 Dhaka halt was a TP-only difference on a previously verified SELL TP1
allocation: intended TP 4016.488, current broker TP 4015.923, unchanged SL 4041.488
and volume 0.02. The origin of that change remains unknown. Reconciliation treated
it as a fatal execution error, and the supervisor canceled Telegram collection.

A separate missed EXTRA at 20:08 was received about 1.5 seconds after publication
as NEW with an existing edit timestamp. The freshness check rejected that transport
shape even though it already supported a first-observed EDIT.

## Implemented behavior

- `OBSERVE_TP_ONLY_V1`: a positive, profit-side TP difference on a previously
  verified owned position is a visible `protection_warnings` entry. Original
  intent stays in the ledger; broker TP is preserved. Account, identity, volume
  and expected SL must still match. This allowance cannot approve a bad initial fill.
- Execution uncertainty disarms orders and sets `EXECUTION_PAUSED`, while the
  existing receive loop continues recording Telegram messages. Every remaining
  message in a failed batch gets a blocked outcome. No delayed replay as fresh orders.
- Safe explicit SLTP rejection retries from the previous repair remain enabled.
  Lost acknowledgements, unknown fills, changed volume, missing SL and account
  changes still require reconciliation before further execution. No blind resend.
- Status distinguishes collection from execution. Paused observations do not
  count as healthy operational acceptance. Cached account facts retain their
  `last_reconciled_at`; a live heartbeat is not proof that those facts are current.
- NEW messages already edited before first observation use the same chronology,
  prior-revision and original publication-age checks as first-observed EDIT messages.
  Backfill, future timestamps, pre-session edits and changed prior messages stay blocked.
- Storage failures and a hung worker can still stop the process. Running without
  an audit trail or pretending a blocked worker is healthy is not permitted.

## Tests and native verification

Validation: 559 distinct tests passed across the broad regression and targeted reruns;
latest-outcome manifest: data/p2/reports/execution_isolation_test_results.json.
The broad run initially had one temp-log-path test assertion failure; the corrected
recorder/boundary rerun passed 59/59. Final delivery suite 183/183, acceptance suite
57/57. Full-stream fake MT5/Telegram tests are not native order-execution trials.

Operator command: read-only p2_demo_run resume PASSED at 2026-10-29 15:31:29 UTC
(21:31:29 Dhaka). Saved halt cleared, two open positions preserved, zero pending,
zero orders sent; trading left stopped. Balance 503.27 USD, equity 493.25 USD are
that snapshot only. Owner may use normal run then status; no second resume needed
unless another halt occurs.

Private logs:
`data/p2/execution_isolation_regression.log` and
`data/p2/execution_isolation_delivery_final.log`.

Tests use the complete receive loop/supervisor and native adapter with fake
Telegram/MT5 boundaries. Coverage includes consecutive and overlapping groups,
OPEN/EXTRA/later details, targeted closes, SL/TP changes, TP1 close then runner
entry stop, TP2 close, pending fills/expiry/cancellation, wrong replies, duplicates,
manual coexistence, quotes moving between allocations, disconnect/reconnect,
partial/unknown fills, rejected changes, lost acknowledgements and journal failure.

Read-only native verification against the actual incident found two SELL positions,
both confirmed under the revised checks, zero pending orders, and the expected
TP-only warning. No native order, close or protection modification was sent.
Evidence stays local: `data/p2/reports/execution_isolation_native_20261029.json`.

Tests establish these cases, not every possible future message, broker response,
OS failure or profitable outcome. Unexplained TP provenance is still unknown.
New free-form messages and operational recovery must continue to be observed.

## Run and verify

Open the repository in VS Code and select `venv/Scripts/python.exe`. Use the short
[start/status/stop/recovery guide](p2_project_start_commands.md). No `.env` change is
needed; both broker examples remain unchanged.

```powershell
python -m unittest discover -s tests -p "test_p2_execution_isolation.py" -v
python -m unittest discover -s tests -p "test_p2_controller_stream.py" -v
python -m unittest discover -s tests -p "test_p2_pending_sequences.py" -v
```

These respectively verify the new fault/delivery boundaries, complete controller
sequences, and pending-order lifecycles. Each must end in `OK`.

`EXECUTION_PAUSED` means messages are being collected but orders/management are
blocked. Stop the controller normally, inspect the cause, run read-only `resume`,
and restart only after `P2_DEMO_RESTART_CHECK_PASSED`. Do not run a second controller.

Next: owner-controlled deployment and operational observation of these repairs;
continue the ten-day acceptance record without counting paused periods as healthy.
ML stays with the other chat. MetaApi migration remains after the ten-day test.
