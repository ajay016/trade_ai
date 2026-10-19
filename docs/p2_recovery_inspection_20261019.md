# Recovery inspection without clearing a halt — 19 October 2026

## Outcome

Implemented the next Phase 2.1–2.2 operational-readiness tool:
`p2_demo_account recovery-check`. It runs the existing recovery algorithm on
temporary copies of account journals and signed approvals, queries the broker
read-only, and reports whether those checks would pass at that moment.
It never authorizes a restart, clears the original halt, updates original ledgers,
changes risk/size/approval settings or submits orders.

This closes a practical diagnostic gap: the existing `resume` command can clear a
halt after successful reconciliation. The new command lets us investigate first
without doing that. It is not a fix for a demonstrated new broker defect.

## Behavior and changed files

- `src/trading_app/p2/demo/recovery_inspection.py::inspect_recovery`: verifies
  required source files, copies journals to isolated scratch storage, validates
  account binding through NativeBroker, records current exposure counts and
  positions with zero SL, and runs `recover_halt` against the copies. Before/after
  byte comparisons detect source changes. A changed source invalidates success.
- `inventory()` refuses symlinked sources and fingerprints JSON/stop files without
  exporting their contents. `ReadOnlyModule` rejects order_send/order_check access
  as an additional guard. Exception messages are reduced to safe codes.
- `src/trading_app/services/p2_demo_account.py`: adds `recovery-check` and
  `recovery-status`. The parent holds demo/quote writer locks and owns temporary
  directory cleanup even after the bounded worker times out. Existing account
  inspect/status commands retain their behavior.
- `tests/test_p2_recovery_inspection.py`: 12 tests cover successful flat recovery
  without source mutation, open exposure, absent SL, unknown exposure/history,
  wrong account, missing state, redacted errors, source changes, forbidden sends,
  CLI routing and cleanup on timeout.

Current-count fields are absent if unavailable; missing information is not zero
exposure. Positions without SL is an account-wide count, not a full audit of every
SL's correctness or an instruction to close anything. Open exposure can block
recovery even with a valid SL because existing resume rules require a flat account.
The command does not flatten, modify stops, cancel pending orders or repair fills.

## Evidence actually obtained

- Ran saved `p2_demo_run status`. It reports a FAILED/HALTED snapshot timestamped
  **October 16**, not current account evidence. Its old balance/position counts
  must not be treated as current.
- Initially no terminal64 process was visible. After the owner opened MT5, the
  sandboxed check timed out; the bounded retry outside the sandbox succeeded.
- **Actual broker inspection PASSED at 2026-10-19 11:55:56 UTC / 17:55:56 Dhaka**:
  balance/equity USD438.55, zero open positions, zero pending orders, 20 tracked
  attempts. Four historical partial pairs were retired only in the disposable
  copies (`recovered_partial_pairs=4`), not in the original ledgers. Original
  source bytes unchanged, halt still present, zero orders. The tracked realized
  net field is cumulative scoped accounting, not today's profit or total account
  performance. Current exposure is now known for this timestamp only.
- Ran `recovery-status` and inspected the saved JSON result; no recovery scratch
  directories remained. No actual resume, halt clearing or controller start.
- 79 affected regression tests passed in 11.272 seconds: recovery inspection,
  continuous control, native broker, group reservations, broker recovery and
  account reporting. The Windows sandbox run stalled and was interrupted; the
  successful run used fake brokers outside the sandbox with a 90-second timeout.
- After adding the timeout-cleanup regression, the full new inspection suite
  passed **12 tests in 2.861 seconds**. It overlaps the 79-test run; do not sum them.
- CLI `--help` exposes both new commands. No whole-repository test pass, real
  production-state recovery or new trade outcome is claimed. The previous 46-case workflow
  acceptance run was not rerun; it is historical evidence for that source version.

## Commands

Open the repository in VS Code and select `venv\Scripts\python.exe`.
No installation, .env edit or new credentials are needed. Both ICMarkets and the
commented Exness example blocks remain unchanged.

```powershell
.\venv\Scripts\Activate.ps1

# ALREADY RUN: optional repeat, fake brokers only (12 tests).
python -m unittest discover -s tests -p "test_p2_recovery_inspection.py"

# ALREADY RUN: optional refresh with MT5 on the approved demo and controller stopped.
# Inspect current broker evidence without clearing the saved halt.
python -m trading_app.services.p2_demo_account recovery-check --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"

# ALREADY RUN: display saved inspection; no MT5 connection or trading start.
python -m trading_app.services.p2_demo_account recovery-status

# ALREADY RUN: saved controller status (its timestamp matters).
python -m trading_app.services.p2_demo_run status
```

Report: `data/p2/reports/demo_recovery_inspection.json`. Expected success:
`P2_RECOVERY_INSPECTION_PASSED`, `restart_check_would_pass=true`,
`source_state_unchanged=true`, `halt_cleared=false`, zero orders.
It remains a point-in-time diagnostic, not a permit. A later resume must recheck.

Common failures: `P2_DEMO_RESUME_REQUIRES_FLAT_ACCOUNT` means open positions or
pending orders remain; `P2_DEMO_EXPOSURE_UNKNOWN` means the broker did not provide
exposure; identity/binding errors mean the approved account could not be verified;
`P2_MT5_CHECK_TIMEOUT` means the bounded worker could not finish. None means the
account is flat. A busy writer lock means stop/wait for the existing controller
before inspection. Source-missing/changed errors require investigation, not deletion.

For reproduction, the broader run used unittest discovery for these six patterns:
`test_p2_recovery_inspection.py`, `test_p2_demo_continuous.py`,
`test_p2_native_broker.py`, `test_p2_native_groups.py`,
`test_p2_broker_recovery.py`, `test_p2_account_report.py`.
Its local log is `data/p2/recovery_inspection_tests_20261019.log`.

## Phase/subphase status and next step

| Phase/subphase | Status |
|---|---|
| 1.1–1.2 | Pending-order functionality previously implemented. |
| 2.3a–b | Reviewed interpretation/linkage implemented; ambiguity remains blocked. |
| 2.3c–d | Supported management/runner actions implemented and fake-tested. |
| 2.3e | Group safeguards implemented; concurrent hedges/add-ons disabled. |
| 2.3f | Supported-scope offline sequence checkpoint completed previously. |
| **2.1–2.2** | **Non-mutating recovery inspection implemented/tested and actual broker inspection PASSED. Production resume/start and observed operational acceptance remain pending.** |
| 3.1–3.2 | Prior causal-data assembly implemented; no new acquisition here. |
| 4.1–4.2 | Prior bounded ML experiment completed without a deployable edge. |
| 5.1–5.2; 6.1–6.2 | ML shadow/recommendation activation and ML demo await evidence/approval. |
| 7.1–7.2 | Hosting awaits operational acceptance. |
| 8.1–8.3 | Multi-user isolation/accounting acceptance pending. |
| 9.1–9.2 | Live release not approved or started. |

Next is still within 2.1–2.2: following explicit authorization to restart, run
`p2_demo_run resume` for fresh production reconciliation, then start separately
only if that passes and perform observed supported-workflow acceptance. Current
flatness and recoverability were verified; the historical execution defect is
not retroactively repaired, and no original journal or saved halt was modified.
No ML, hedge/tolerance policy or new risk setting was introduced here; P1 preserved.

All start/status/stop/recovery instructions remain in
[p2_demo_operator_guide.md](p2_demo_operator_guide.md). `stop`/Ctrl+C stops the
controller, not broker positions or pending orders. `resume` may clear a halt;
`recovery-check` cannot. Neither starts trading; `run` can send approved demo orders.
