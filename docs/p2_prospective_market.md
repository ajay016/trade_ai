# P2 prospective market collection — 4 October 2026

## Outcome and purpose

Implemented the **Phase 3.2 prospective acquisition component**. The previous
four-fit exit experiment remains closed: only 12 evaluation setups had a shared
resolved comparison. This collector obtains new calendar-selected bid/ask paths
and M1 context to support a later, separately versioned exit dataset. It does not
select dates using channel signals or known profits, and does not rerun P1.

The real local window is registered, but **no real broker data was collected this
turn**. It is October 4 00:10 through October 14 00:10, 2026 **Asia/Dhaka**
(UTC October 3 18:10 through October 13 18:10, end exclusive). The actual saved
registration receipt is 2026-10-03T18:09:36.180432+00:00. Re-running registration
returns that window; it cannot move it forward or overwrite earlier evidence.

This is ten calendar days, not ten trading dates or a promise of sufficient ML
examples. Start collection when convenient; late retrieval stays labelled as
retrieval, not original real-time receipt. Broker history availability determines
whether missed periods can be recovered. An inactive chat does not collect.

## What it can and cannot do

- `register`: records a future start, fixed ten-day end and resource limits before
  inspecting those outcomes. No MT5 connection.
- `collect`: requests up to 12 completed five-minute pages, with a five-second
  completion delay. Each page includes bid/ask ticks and 180 minutes of M1 warmup
  plus its five source minutes. It reuses `BrokerHistory` / `BarSource` and their
  read-only Exness demo identity checks.
- Checkpoints, hashes, a single-writer lock and atomic files allow resume after
  interruption. A failed page does not advance its cursor. Saved pages cannot be
  silently replaced. Changed market/server identity is rejected; no account number
  or credentials are serialized.
- `watch`: repeats bounded collection calls, default eight hours, maximum 24 hours
  per invocation. It retries transient read failures, stops at the registered end
  or budget, and can be restarted against the same cursor. Each worker has a
  120-second maximum; only that read-only worker may be terminated.
- Source epochs and actual tick/bar receipt timestamps are separate. Warmup is
  historical backfill; all pages explicitly say retrieval is not live receipts.
  Bad prices, conflicting timestamps, gaps and empty pages remain visible.
- Limits: ten million ticks / 512 MB committed compressed payload, plus manifests
  and at most one bounded temporary page. Page API returns are subject to the
  existing one-million-tick limit. Empty weekends are not valid exit coverage.

`CONTIGUOUS_OBSERVED_PAGE` means that page passed tick-edge/internal-gap and M1
coverage checks. It is **not** a resolved two-hour exit episode, complete market
calendar, absolute clock-alignment certificate or model training approval.
Cross-page continuity still needs checking during dataset assembly.

This does **not** yet construct prospective decisions/labels, train or promote ML,
interpret messages, place/close/modify orders, or change the demo controller.
Existing channel management continues independently. No `.env` edits or dependency
installation: both ICMarkets and commented Exness example blocks remain unchanged.

## Changed files/functions

- `src/trading_app/p2/prospective_market.py`: `register` freezes the window;
  `inspect` verifies saved plan/checkpoints/page hashes; `collect` saves paired
  tick/M1 pages and quality; `compact` returns an operator summary.
- `src/trading_app/services/p2_prospective_market.py`: reuses the existing source,
  isolates reads in a bounded process, persists timeout causes, provides
  register/status/collect/watch and prevents duplicate watch commands.
- `tests/test_p2_prospective_market.py`: 13 new focused tests.
- Ignored `data/p2/market/prospective_exit_v1/`: `plan.json`, `manifest.json`,
  numbered `pNNNNN.npz` pages containing `ticks` and `bars` arrays.
- Ignored `data/p2/reports/prospective_market/selftest.json`: explicitly synthetic
  saved smoke-test evidence. This is not market data and cannot enter training.

Handoffs, commands, file map, P2 plan/roadmap and research-plan notices were updated.
Unrelated P1 work, old research bindings, execution ledgers and approvals preserved.

## Commands to run

Open this repository in VS Code and select `venv\Scripts\python.exe` with
**Python: Select Interpreter**. Existing `.env` and approved Exness demo terminal
configuration are reused; do not paste credentials into chat.

```powershell
.\venv\Scripts\Activate.ps1

# ALREADY RUN. No need to repeat; no broker connection or orders.
python -m trading_app.services.p2_prospective_market register

# Check saved progress and verify archived page hashes. No broker connection.
python -m trading_app.services.p2_prospective_market status

# NEW: run in a separate terminal with MT5 connected to the approved Exness demo.
# Read-only collection for up to eight hours. THIS DOES NOT START DEMO TRADING.
python -m trading_app.services.p2_prospective_market watch --hours 8 --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"

# Alternative to watch: one bounded catch-up call. Do not run alongside watch.
python -m trading_app.services.p2_prospective_market collect --pages 12 --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"
```

Keep the PC awake, connected and MT5 available while collecting. Ctrl+C stops this
collector only. Restart the same watch command after reboot or its time limit; the
cursor resumes. Watch also ends at the registered window/budget. It does not install
a scheduled task, remain active after the terminal closes, or auto-start on boot.
One watch/collect owner at a time; its lock is separate from the demo controller.
Concurrent actual MT5 collection/demo behavior was not exercised this turn.

Success: pages/rows grow, `CHECKPOINTED`, null `last_error`, orders/training zero.
`WAITING_FOR_CLOSED_PAGE` means the next complete page is not available yet.
`WINDOW_QUERIED` means requests reached the end, not all data was complete.
`RETRYABLE_FAILURE` preserves progress and records a cause: connection/identity
failure needs the configured demo terminal; timeout means its bounded read did
not return. `PAGE_CHANGED`/`PLAN_CHANGED` needs investigation, not file deletion.
`BUDGET_REACHED` stops acquisition. `status` verifies saved progress, **not process
liveness**; confirm the watch terminal remains running and progress advances.

## Tests and commands actually run

```powershell
# ALREADY RUN: 13 new collector tests plus 7 existing bar-source tests.
python -m unittest discover -s tests -p test_p2_prospective_market.py -q
python -m unittest discover -s tests -p test_p2_market_bar_extension.py -q
```

**20 tests passed.** Tests cover registration/future-only admission, checkpoint
resume, separate receipts, empty/gappy/bad data, identity changes, corrupted files,
orphan-page recovery, resource caps, clock faults and worker timeout persistence.
An additional synthetic run saved one page, encountered a simulated outage, then
resumed to three pages / 900 ticks; all saved archive hashes verified. Its temporary
archives were discarded; only labelled synthetic results were saved separately.
Real registration/status were inspected: zero pages/rows, zero fits/orders.
No MT5/Telegram connection, trading start/stop, model training or financial result
occurred. The earlier four-fit findings remain unchanged. No current account or
controller-health claim is made. Offline tests do not prove native collection or
profitability; the first actual read-only run is still required.

## Demo commands remain separate

No controller restart is needed for this isolated collector change. If demo
trading is already running, leave it running. Start only one controller when wanted:

```powershell
python -m trading_app.services.p2_demo_run run --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"
# In another terminal:
python -m trading_app.services.p2_demo_run status
python -m trading_app.services.p2_management_audit
Start-Process '.\data\p2\reports\management_audit\index.html'
python -m trading_app.services.p2_account_report
Start-Process '.\data\p2\reports\account\index.html'
# Stop demo controller only when wanted:
python -m trading_app.services.p2_demo_run stop
# Only if a saved halt blocks start, reconcile read-only first:
python -m trading_app.services.p2_demo_run resume --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"
# Retry run only after P2_DEMO_RESTART_CHECK_PASSED.
```

None of those commands was run this turn. Demo stop does not close positions or
cancel pending orders. Complete trading guide: [p2_demo_operator_guide.md](p2_demo_operator_guide.md).

## Phases and next implementation

| Phase/subphase | Done / remaining |
|---|---|
| 1.1–1.2 pending lifecycle | Previously implemented |
| 2.3a/b interpretation/linkage | Supported instructions implemented |
| 2.3c/d guarded management/runner | Implemented; observed broker verification remains |
| 2.3e/f reservations/offline acceptance | Current single-pair policy implemented/tested; simultaneous hedge/add-on disabled |
| 2.1–2.2 monitoring/operational acceptance | Tools implemented; actual dynamic-demo evidence still pending |
| 3.1 registered chronology | Historical protocol preserved; new future window registered |
| **3.2 prospective acquisition** | **This turn: collector/checkpoints/quality/watch implemented and fake-tested. Actual collection and prospective exit assembly remain.** |
| 4.1–4.2 bounded historical ML | Previous four-fit experiment complete; no deployable edge established |
| 5.1–5.2 ML recommendations/shadow | Not activated; conditional on suitable new evidence |
| 6.1–6.2 ML demo validation | Pending |
| 7.1–7.2 Linux/MT5 hosting | Pending operational acceptance, independent of ML success |
| 8.1–8.3 multi-user isolation/accounting/tests | Pending |
| 9.1–9.2 live release/deployment | Not approved or started |

**Next implementation is the remaining Phase 3.2 prospective dataset assembler:**
reuse the frozen broker-only setup/features and close/hold logic; bind the new
archive; validate alignment and cross-page paths; keep decisions and future labels
separate; explicitly exclude warmup as prospective decisions. It can be built and
fake-tested without waiting ten days. Actual usefulness depends on collected
paths; no new fits on the old 12 evaluation setups. Operational 2.1/2.2 continues
independently with supported provider instructions taking precedence over ML.
