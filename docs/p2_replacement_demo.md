# Losing-only opposite-signal demo replacement — 25 September 2026

## Outcome and exact scope

Implemented **LOSING_OPPOSITE_V1** within existing **Phase 2.1**. It can close the
remaining allocations of one verified P2 demo pair when a fresh, qualified
opposite MARKET signal arrives while the open allocations are losing. It waits
for exact broker history to prove the old pair closed, then rechecks and attempts
the normal two-allocation entry. Both operations remain account-bound/demo-only.

The owner already requested implementation of this strategy. The signed
`EXECUTE` policy was saved locally for the **next normal run**. This setup command
does not connect to MT5, close a position, start a controller or send an order.
No additional approval of the existing settings is required.

The actual close-and-reopen sequence has been tested against fake native API
responses, **not demonstrated on a real demo account yet**. No new trading P&L
or profitability evidence was produced. The earlier historical findings remain
conditional, capital-unconstrained results; they do not guarantee that the
funded controller can take the same signals.

## Procedure when a signal arrives

1. Persist the receipt and parse the selected provider's initial live signal.
   Backfill, edits, stale receipts and duplicate signals remain ineligible.
2. If no pair is active, follow the existing entry procedure. Existing pending
   cancellation/replacement rules also remain unchanged.
3. With an active pair, require a fresh opposite **market** instruction, exactly
   two known allocation records, and one or two still-open owned positions.
   A pair whose TP1 already closed can replace its remaining TP2 allocation.
4. Sum the remaining positions' floating profit and swap; require it to be
   negative. Previously realized TP1 profit stays in accounting but is not added
   to this remaining-position decision. Positive/zero floating P&L means HOLD.
5. Check new entry geometry/distance, quote/spread, lot size, account identity,
   projected risk/loss usage, margin and native order checks **before closing**.
   Floating losses already included in loss usage are not counted twice. Add a
   conservative close-slippage allowance plus the existing $1 cost buffer.
   Do not assume margin has already been released by the future close.
6. Save a durable replacement transaction. Close each old allocation using its
   verified **position ticket**, full volume and opposite-side market request.
   Read exact deal/position history to confirm closure. A retcode alone is not
   sufficient. Already-closed allocations are never closed again.
7. Only after every old allocation is confirmed closed and the account is flat,
   rerun normal entry/risk/freshness checks and submit the new TP1/TP2 pair.
   Quote movement, expiry, costs or broker rejection can leave the account flat
   without a replacement entry. The old trade is never reopened as a rollback.

Example: the remaining BUY allocation(s) are losing when a valid SELL arrives.
If the SELL passes the checks, close the BUY allocation(s), confirm the closes,
then attempt two separate SELL orders, 0.01 lot each. A same-direction BUY or a
SELL LIMIT does not reverse the active pair. A new opposite signal is not proof
the old signal would eventually lose.

Native position-ticket closure follows the official
[MetaQuotes order_send request documentation](https://www.mql5.com/en/docs/python_metatrader5/mt5ordersend_py).
The implementation uses supported FOK requests and validates the current
stop/freeze context; it does not assume the broker will accept every close.

## Settings preserved

- Existing Exness USD hedging demo account and signed account identity.
- **0.01 lot for TP1 + 0.01 for TP2**, no DOUBLE LOTSIZE or equity tiers.
- Existing original/`CAP_BELOW_500_V1` stop policy. This task does not remove the
  cap to reproduce the original-stop historical +$444.30 scenario.
- Existing $50 estimated pair stop-risk cap and $100 cumulative gross-loss budget;
  no loss reset, no balance reset and no credit for depositing more money.
- Existing 300s source age / 10s receipt-processing age, $2 entry-distance limit,
  quote/spread limits, slippage allowance and pending policy.
- No simultaneous old/new pair, real-money execution, multi-account execution,
  ML selector or general provider-prose management.

No `.env` or `.env.example` edits or new dependencies. Both ICMarkets and Exness
example blocks are preserved.

## Failure and recovery behavior

- A failed initial preview keeps the existing pair. A late preflight failure
  **before any durable native close intent** is recorded as `SKIPPED_BEFORE_CLOSE`
  without introducing a new halt. The same incoming signal is not retried later.
- A lost response, partial close or unresolved close **after an attempt** stops
  the transaction and blocks the new entry. Remaining positions keep their
  server SL/TP. No blind close retry and no automatic reopen.
- Restart during a closing transaction halts rather than continuing it. Existing
  `resume` performs read-only reconciliation; it requires confirmed flat exposure
  and intact budget/history. It can mark `RECOVERED_NO_REENTRY`, never replay the
  old incoming signal. Do not delete halt, engine, ledger or approval files.
- Closing and opening are separate broker transactions. A failure can leave
  one old allocation open or leave the account flat. The system cannot guarantee
  an atomic reversal, eliminate trading losses or eliminate all software faults.

## Commands to run now

Open the repository in VS Code; select `venv\Scripts\python.exe`. Use the existing
environment. No install is required for this change.

**Already run by Codex; do not repeat it:**

```powershell
python -m trading_app.services.p2_demo_run adopt-replacement --replacement-mode EXECUTE
```

Result: `P2_DEMO_REPLACEMENT_POLICY_SAVED`, mode `EXECUTE`, `orders_enabled:false`,
`NEXT_RUN_ONLY_NO_CONNECTION_OR_ORDER_SENT`. The policy persists across starts.
The account page was refreshed. Codex did **not** start/stop/connect your controller.

If a controller terminal is still running old code, press **Ctrl+C once and wait
until it returns to the prompt**. Stopping does not close positions or cancel
pending orders. Do not start a second controller alongside it.

In the trading terminal, after MT5 is connected to the approved Exness demo with
Algo Trading enabled:

```powershell
.\venv\Scripts\Activate.ps1
python -m trading_app.services.p2_demo_run run --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"
```

This is the **single normal start command**. Saved pending, stop-cap and replacement
policies load automatically. Omit `--seconds`: it runs until stopped or a blocking
fault. Keep the PC awake, internet available and MT5 running while collecting and
executing. An inactive chat does not keep a stopped Python process running.

In a separate terminal, for status and reports:

```powershell
.\venv\Scripts\Activate.ps1

# Read-only process status. Recent advancing heartbeat is required.
python -m trading_app.services.p2_demo_run status

# Refresh and open saved account / detailed decision reports.
python -m trading_app.services.p2_account_report
Start-Process '.\data\p2\reports\account\index.html'
python -m trading_app.services.p2_demo_acceptance
Start-Process '.\data\p2\reports\acceptance\index.html'

# Optional ongoing report refresh; one watcher only, Ctrl+C stops this watcher.
python -m trading_app.services.p2_demo_acceptance --watch
```

Expected controller status after normal start: a fresh heartbeat, connected state,
`replacement_policy: LOSING_OPPOSITE_V1`, `replacement_mode: EXECUTE`.
`orders_enabled:true` additionally depends on existing rehearsal/account checks.
`STALE_PROCESS` is not evidence of active monitoring. A saved `open_position_count`
is not a fresh broker inquiry. `replacement_states` reports durable transaction
counts, not a promise that any new pair filled.

To stop, press Ctrl+C in the trading terminal, or use another terminal:

```powershell
python -m trading_app.services.p2_demo_run stop
```

If startup reports a saved fault, **inspect `status` first**. When broker history
and flat-account conditions permit checked recovery:

```powershell
python -m trading_app.services.p2_demo_run resume --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"
# Only after P2_DEMO_RESTART_CHECK_PASSED, start separately:
python -m trading_app.services.p2_demo_run run --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"
```

Do not routinely run `resume`; it is not needed for every normal restart. If an
old allocation remains open after a fault, inspect MT5 and the saved ledger; the
read-only recovery command does not close it for you.

Optional policy changes, **with the controller stopped**:

```powershell
# Record replacement eligibility without closing; normal base demo entries continue.
python -m trading_app.services.p2_demo_run adopt-replacement --replacement-mode SHADOW
# Restore the implemented replacement policy on next normal start.
python -m trading_app.services.p2_demo_run adopt-replacement --replacement-mode EXECUTE
# Return to the existing hold-one-pair behavior on next normal start.
python -m trading_app.services.p2_demo_run adopt-replacement --replacement-mode DISABLED
```

SHADOW here applies to **replacement decisions only**; it does not disable normal
approved demo trading. These switches neither reset the ledger nor close anything.
`--replacement-mode` belongs to `adopt-replacement`, not to the `run` command.

## Files/functions and audit trail

- `p2/demo/replacement.py:preview`: deterministic eligibility, projected closing
  cost/loss allowance and pair preview; no broker side effects.
- `p2/demo/engine.py:_replace_record`: durable transaction, sequential close
  confirmation, flat check and normal entry revalidation; restart/dedup protection.
- `p2/demo/native_broker.py:close_for_replacement`: account/permit/intent checks,
  exact ticket close, durable native attempt, history confirmation, no resend.
- `p2/demo/controller.py`: loads selected mode, records decision diagnostics and
  exposes mode/transaction counts in status.
- `p2/demo/run_control.py`: flat read-only recovery retires interrupted reversals
  without resubmitting their incoming signal.
- `services/p2_demo_run.py`: signed policy adoption/loading, separate from start.
- `p2/demo/signal_audit.py`, `services/p2_demo_acceptance.py` and
  `services/p2_account_report.py`: replacement reason, state, costs/qualification
  and configured-next-run versus current-run mode.
- `tests/test_p2_replacement.py`: 27 native-shape synthetic fault tests.

Private runtime files: `data/p2/demo/owner_demo/replacement_approval.json`,
`engine.json` replacement transactions and `native.json` close attempts.
Existing local error logs retain the failing stack/module. Raw account IDs,
credentials and private session files remain out of Git and chat.

## Tests and operational evidence

Commands actually run:

```powershell
python -m unittest discover -s tests -p 'test_p2_replacement.py' -q
python -m unittest discover -s tests -p 'test_p2*.py' -q
python -m trading_app.services.p2_demo_run --help
python -m trading_app.services.p2_demo_acceptance
```

Targeted result: **27 passed**. Final full P2 suite: **856 passed in 50.172s**. Coverage includes full/remaining-leg BUY/SELL reversal,
shadow mode, duplicate calls, unchanged risk/margin limits, foreign exposure,
partial/failed close, lost response, stale signal, account switch, stop request,
server exit race, post-close entry rejection, restart/recovery and signed-policy
tampering. A durable-JSON target-key mismatch was caught and fixed before activation.

The read-only saved report refresh returned `INSUFFICIENT_OBSERVATIONS`: two
observed market dates, zero complete closed pairs, two phase entry attempts,
no audit issues and outstanding exposure/health evidence. Its saved +$3.40 phase
realized and -$20.47 legacy realized amounts predate this implementation and are
**not replacement results**. The inspected saved heartbeat was stale; no fresh
MT5 position inspection or real replacement order was run in this task.

Software tests establish behavior on the covered scenarios, not native broker
acceptance, uninterrupted uptime, future profitability or an error-free system.

## Existing phases: done and left

| Phase / subphase | Done | Left |
|---|---|---|
| 1.1 pending replay; 1.2 native pending lifecycle | Implementation | Operational evidence in Phase 2 |
| 2.1 observation/reconciliation | Recorder/demo tooling, historical joint study, now guarded replacement implementation + saved next-run policy | First actual eligible replacement, close/reopen reconciliation and prospective outcomes |
| 2.2 acceptance / P1 findings | Reporting, replacement audit fields | Existing 10 market-date / 10 completed-pair acceptance; final findings handoff; no PASS yet |
| 3.1 eligibility/readiness | Prior attempts documented NOT_READY | Eligible new dataset and unexamined evaluation period |
| 3.2 causal question/features/criteria | Exit-question preparation | Frozen ML evaluation splits and sample/cost criteria |
| 4.1 candidates; 4.2 untouched evaluation | Not started, zero fits | Conditional bounded training/evaluation |
| 5.1 recommendations; 5.2 paired ML shadow | Not started | Conditional shadow evidence |
| 6.1 approved ML policy; 6.2 demo verification | Not started | Conditional approved ML demo trial |
| 7.1 Linux/MT5 feasibility; 7.2 hosted recovery | Not started | May follow Phase 2 independently of ML |
| 8.1 isolated accounts; 8.2 accounting; 8.3 isolation checks | Not started | Multi-account demo pilot |
| 9.1 live release; 9.2 bounded deployment | Not approved/started | Explicit live-money release |

**Next:** use the next naturally qualifying signal to inspect the actual
replacement transaction, both old closes, both new fills or an explained skip,
and broker charges. This is Phase **2.1 verification / 2.2 acceptance**, not a new
feature phase or another historical rerun. Do not force a trade to manufacture
test evidence. Once those records exist, compare observed fills/latency with the
historical assumptions and continue the already-defined acceptance sample.
P1 remains untouched; no P1 retraining, sealed-outcome access or automatic P2 join.
