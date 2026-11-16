# Queued real-account signal — November 17, 2026

Read-only investigation around 00:08–00:10 Asia/Dhaka. No orders, replay, recovery, reload, settings or ML changes.

Latest actionable entry found: message **21063**, receipt **804**, **OPEN GOLD SELLS NOW**, published **November 16 17:42:13 UTC / 23:42:13 Dhaka**.

- **Ajay Real 1:** delivery remains `queued`, attempts **0**, empty decision, no completion timestamp. Native submission ledger still contains zero attempts.
- **Ajay Dmo 3:** `PROVISIONAL_OPEN_PAIR`, two recorded FILLED allocations, attempted at 17:42:19.375261 and 17:42:20.731605 UTC. This is saved execution evidence, not a new broker-history query.
- Real runtime remains FAILED / PRODUCT_GRANT_UNAVAILABLE, last heartbeat 15:17:58 UTC. Supervisor remains BLOCKED / ACCOUNT_AUTOMATIC_RECOVERY_BLOCKED since 15:27:07 UTC. Its last lease expired at 15:17:48 UTC. Saved running intent does not mean a worker is running.
- Last real control event remains the November 16 02:56:13 UTC web start; no subsequent resume event is recorded.
- The prior 16:09:41 UTC read-only reconciliation succeeded but explicitly returned START_SEPARATELY. It did not reload services, issue a new lease or resume trading. See [repair and verification report](product_zero_margin_recovery_20261116.md).

Conclusion: this latest entry was received centrally but never processed by the blocked real worker. It is not evidence of another zero-margin rejection; no order check or submission happened for this delivery. The code repair exists in commit ba759eb, while service loading and real-worker resume were not performed in the prior task. Do not replay the old entry. Future execution requires controlled loading/recovery and fresh listening evidence; real order placement remains outside this investigation's authorization.
