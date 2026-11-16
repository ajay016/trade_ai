# Real-account missed-signal diagnosis — November 16, 2026

Read-only investigation of Ajay Real 1; all times below Asia/Dhaka unless explicitly UTC. No orders, replay, recovery, permission/risk changes or ML work. No code repair performed in this diagnosis.

## Confirmed entry failures

The two latest messages exactly matching OPEN NEW GOLD SELLS were received and delivered to the real worker:

| Message | Channel time | Decision | Following details |
|---|---|---|---|
| 21051 | 12:04:40 | P2_REPLAY_NUMBER_INVALID, before native submission | 21052, SELL 3854, skipped because original provisional call did not execute |
| 21059 | 12:53:14 | P2_REPLAY_NUMBER_INVALID, before native submission | 21060, SELL 3842, skipped because original provisional call did not execute |

Saved journal request checks passed, with no blockers and fresh quotes (~0.51s and ~0.20s). Equity sizing was USD233.14 / USD243.52, 0.02 lot per allocation. Native execution ledger has zero submission attempts. No claim of a broker order rejection: execution failed before submission. Six distinct new entry messages show this numeric error today (21033, 21036, 21038, 21046, 21051, 21059); duplicate transport receipts/edits are not counted as separate signals.

Root-cause evidence: `src/trading_app/p2/demo/native_groups.py:98` calls `number(margin, positive=True)`. This rejects zero. The connected real Exness account reports leverage 2,000,000,000; read-only MT5 `order_calc_margin` for SELL 0.02 XAUUSDm at 3854.288 and 3840.835 returned 0.0, while stop-loss profit calculations returned -40.0. Historical snapshots around both signals also report zero margin and the journal equities. An offline call to the unchanged `NativeGroups.amounts` using those observed calculation results reproduces exactly P2_REPLAY_NUMBER_INVALID, with no file writes or broker connection. The code incorrectly rejects a valid zero-margin calculation on this unlimited-leverage account. Historical decisions do not retain a complete exception stack/calculation return; present broker calculation + matching offline reproduction establishes the defect and strongly explains the repeated error, rather than proving a full historical stack for each event.

## Other separate findings

- 12:09:36 OPEN AGAIN NEW GOLD SELLS (21054): P2_MANUAL_RISK_UNKNOWN. The 12:08:26 snapshot shows an existing 0.06-lot position with SL=0; the code cannot reserve its defined stop-loss risk. This is separate from the zero-margin validation error.
- 09:21:04 SELL 3872 details: configured entry-distance check rejected 3.979 units against the existing 2.00-unit allowance. That policy was not changed.
- 08:50/08:51 entries preceded this account's initial listening readiness at 08:58 and have no real-account delivery; distinguish these from later received-but-failed entries.
- At inspection (~21:42 onward) the worker was Needs attention with stale heartbeat and ACCOUNT_AUTOMATIC_RECOVERY_BLOCKED. Later gateway/broker recovery events at 20:59–21:27 are separate from the morning missed-entry errors. Two intermediate recoveries had succeeded; the final recovery did not.
- Latest stored broker snapshots and an identity-checked read-only MT5 read both show balance=0, equity=0, margin=0 now. This is not the account equity when the morning signals failed. Do not attribute the balance change to bot orders: its native attempts ledger is empty. Cause of the balance change was not audited here.
- A separate sanitized log at 17:15:26 traces numeric rejection to NativeChecks.snapshot's strictly positive equity check; do not confuse that later zero/non-positive-equity path with the earlier positive-equity group-margin failure.

## Repair targets

Allow broker-confirmed finite zero required margin through the account-group reservation path while continuing to reject negative, missing or nonfinite values and enforcing unchanged stop-risk/free-margin checks. Regression-test shared demo/live multi-group requests with zero margin, including OPEN → details and EXTRA sequences. Improve actionable zero-equity/recovery reasons separately. Do not bypass manual unknown-risk checks, change risk settings, replay missed signals or place real-money test orders.

Earlier 'Listening for signals' verification was accurate at 08:58 but did not prove a native order could pass this broker-specific margin path. This audit supersedes any inference of actual order acceptance.
