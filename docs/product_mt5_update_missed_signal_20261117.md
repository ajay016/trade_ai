# November 17 missed signal: MT5 update handover

Read-only investigation around 12:27–12:35 Asia/Dhaka. No orders, replay, process changes, risk changes or ML changes.

- Telegram message 21121, `OPEN EXTRA GOLD SELLS`, published 06:27:11 UTC (12:27:11 Dhaka), was captured as receipts 881/882 (new/edit). Ajay Real 1 and Ajay Dmo 3 deliveries remain queued with zero attempts.
- Message 21120, `Move all gold stoplosses to 3900`, at 05:17:55 UTC (11:17:55 Dhaka), is also queued with zero attempts for those accounts. No claim of current broker-side SL or open-position state is made by this inspection.
- Windows boot time was 10:08:06 Dhaka. Host recovery was scheduled at 10:08:47. Both accounts recorded READ_ONLY_RECOVERY_STARTED and then ACCOUNT_TERMINAL_START_FAILED at 10:09:13.
- Both terminal journals show startup config initialization at 10:09:10, LiveUpdate spawning a replacement process at 10:09:11, and original process exit code 0. At 10:09:26 the replacement reports that it cannot load the same temporary config; build 6306 starts at 10:09:30.
- `trading_terminal_probe.await_start` raises ACCOUNT_TERMINAL_START_FAILED on original-process exit without recognizing this update handover. `terminal_start_file.login_config` unlinks the encrypted temporary config in its finally block. The observed missing-config sequence is consistent with that premature cleanup.
- ACCOUNT_TERMINAL_START_FAILED is absent from the supervisor's TERMINAL_RETRY_CODES, leaving both account processes BLOCKED. The host heartbeat is current, publisher alive, worker_count=0.

Conclusion: message capture worked; account execution did not run. This is an MT5 startup/update-handover and automatic-recovery gap, not a new risk rejection or an EXTRA parsing decision. Earlier successful owner resume is confirmed in history, but the subsequent Windows startup exposed this failure.

Repair target under existing 8.6e–f: verified update handover with bounded protected-config lifetime and precise retry classification; retain identity/build checks and reconciliation before execution. Never replay the old entry. No repair or successful recovery is claimed in this investigation.
