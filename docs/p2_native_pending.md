# Native pending orders: demo runbook and Phase 1.2 results

22 September 2026. Phase1.2 is implemented. Phase2 operational observation is next.
The owner controls demo startup. No controller/reporter was started, stopped or
restarted during implementation; no native orders were sent. P1 is untouched.

## What changed and why

The previous executor rejected LIMIT signals. PENDING_V1 adds explicit BUY LIMIT
and SELL LIMIT using two broker-held orders, each0.01 lot: TP1 and TP2, original
provider SL. SELL range uses lower endpoint; BUY range uses upper. Entry must be a
valid resting limit, never silently converted to a market trade. Existing immediate
orders still use their original settings and entry-distance rule. A resting limit
is not restricted to being within$2 of the current quote.

The owner timeout is one hour from preparing placement, shortened by explicit
provider expiry. Both orders carry the same broker-side expiration. This expiry
is an operational choice, not a finding of optimal profit. No new risk/lot/SL change.
Broker order_check, supported LIMIT/expiry mode, volume/tick steps, stop geometry,
spread/quote age, combined broker stop risk, margin and cumulative loss limits apply.
A pair reserves the one allowed slot before filling.

A fresh eligible new signal may replace a completely unfilled pair. The incoming
instruction is checked before cancellation; both cancellations must be verified;
then price/account/risk/freshness are checked again before placement. A freshly
received exact native reply CANCEL may retire its linked unfilled pair. Orphan,
backfilled, stale or revised cancellation messages do not authorize cancellation.
Existing filled trades are not reversed, widened or closed for a later signal.

Every placement/removal intent is persisted BEFORE the native call. Exact order
identity and broker history prove pending/filled/closed/cancelled/expired states.
Missing orders are not assumed cancelled. A pending fill can happen long after
placement, so bounded fallback history spans its whole resting lifetime. Known
partial volume, unprotected fill or unknown response blocks new entries; no automatic
resizing, missing-leg resend or guessed fill. Verified filled-plus-pending pairs
remain reserved; expiry never closes a filled position. A cancellation/fill race
leaves the filled position protected and blocks replacement.

Two separate broker requests cannot be atomic. If one succeeds and the other
fails, the first can remain at the broker with its SL/TP and expiry. This is reported
and halted for reconciliation, not called a complete pair or retried blindly.

Native requests use RETURN filling for pending orders and SPECIFIED expiry,
following MetaQuotes' order properties documentation:
https://www.mql5.com/en/docs/constants/tradingconstants/orderproperties

## Evidence actually obtained

- Full offline P2 suite:624 tests passed in36.310s.
- Final focused pending suite:31 tests passed in5.112s, including subsequent
  freeze-band, revalidation, expired partial-pair recovery and margin-reservation checks.
- Full fake controller: fresh message -> existing rehearsal -> two native-shaped
  LIMIT requests -> status/account reservation -> exact linked cancellation.
- Fault checks: duplicate/restart, partial fills, lost acknowledgements, second-leg
  rejection, cancel/fill race, wrong/missing history, expiry, stale/invalid replacement,
  unchanged protection, no blind resends and signed policy binding.
- Real read-only Exness probe at2026-09-21T20:01:24Z (22Sep02:01 Dhaka): both
  order_check retcode0; combined hypothetical stop risk including buffer11.00 USD;
  combined margin4.34 USD; orders_sent0. Levels were invented for feasibility,
  not a channel trade or a profitability test.
- Saved demo status read:STOPPED/READY_TO_START; prior saved balance79.53 USD,
  realized-20.47 USD. These are saved values, not a new live account reconciliation.

Conclusion: native pending software and read-only broker feasibility are ready
for the operational demo observation phase. No actual pending activation/cancellation
has been claimed verified; that needs real demo events in Phase2. No new trading
profit/loss, historical result, ML evidence or guarantee of error-free execution.

## Owner commands now

Open this repository folder in VS Code. Select `venv\Scripts\python.exe` as the
Python interpreter. No .env edits, editable reinstall or new dependency required;
ICMarkets and commented Exness example blocks were preserved.

```powershell
.\venv\Scripts\Activate.ps1

# ALREADY RUN, read-only. Check again only if useful to see the latest heartbeat.
python -m trading_app.services.p2_demo_run status

# FIRST startup with pending support. Run once, in the demo terminal.
# If a controller is already running, Ctrl+C there and wait for it to finish first.
python -m trading_app.services.p2_demo_run run --pending-policy PENDING_V1 --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"
```

The extra flag saves the signed PENDING_V1 policy alongside existing consent;
it does not reset account identity, attempts, loss budget or rehearsal evidence.
Your subsequent starts use the normal command because that policy persists:

```powershell
python -m trading_app.services.p2_demo_run run --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"
```

Keep that terminal, PC/internet and connected Exness demo MT5 running. With no
`--seconds`, collection/execution runs until stopped, a fault halts it, or the
process/PC stops. Only eligible fresh signals are evaluated; old signals are not
replayed as orders. Existing valid rehearsal proof is reused; if unavailable,
the existing no-order rehearsal requirement applies.

In another activated terminal:

```powershell
# Check state, heartbeat age, errors and policy.
python -m trading_app.services.p2_demo_run status

# Optional current-day automatic analysis/reporting, separate from execution.
python -m trading_app.services.p2_day_report --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"
# Open http://127.0.0.1:8766/
```

Expected demo status:recent heartbeat, CONNECTED_IDLE/RECORDING, no last_error,
DEMO_EXECUTION when proof is valid, pending_policy PENDING_V1. Pending count can
be zero until an eligible LIMIT arrives. Orders_enabled alone is not a promise
that the next signal passes the risk/price/account checks. The account page also
shows pending policy/count; ordinary live controller refreshes it periodically.

```powershell
# Refresh/open account report separately if wanted.
python -m trading_app.services.p2_account_report
Start-Process ".\data\p2\reports\account\index.html"

# Stop controller: separate terminal, or Ctrl+C in the demo terminal.
python -m trading_app.services.p2_demo_run stop

# Only after a fault: READ-ONLY checked recovery; this does not start trading.
python -m trading_app.services.p2_demo_run resume --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"
```

**Stopping Python does not cancel broker pending orders or close positions.**
Pending orders may still fill while your PC is off, until their broker expiry.
To prevent that, cancel the unfilled pending orders in MT5 yourself and inspect
open positions. Startup reconciles the broker's resulting state. Filled positions
keep their broker SL/TP. Never delete execution/approval files to bypass a halt.
`resume` requires a flat, fully reconciled account; it cannot guess away an unknown
send or close positions. Keep report and demo terminals separate. Do not run a
standalone Telegram recorder beside the demo controller.

Already run; optional reproduction, not required before starting:

```powershell
# Read-only synthetic request checks against MT5, no placement/ledger changes.
python -m trading_app.services.p2_pending_check --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"

# Offline tests; no broker connection and no real orders.
python -m unittest discover -s tests -p "test_p2_pending_native.py" -q
python -m unittest discover -s tests -p "test_p2_*.py" -q
```

Success is P2_PENDING_CHECK_PASSED with orders_sent0, or OK in tests. LIMIT_OR_EXPIRY_
UNSUPPORTED means the connected symbol cannot support this server expiry policy;
LIMIT_NOT_RESTING means entry was already crossed/too close/invalid tick. PENDING_
FROZEN means broker freeze distance prevents cancellation. CANCEL_UNCONFIRMED or
RECONCILIATION_REQUIRED means no replacement is permitted until broker state is
resolved. Detailed content-free diagnostics are in ignored data/p2/logs/.

## Files and remaining scope

`p2/demo/pending.py` holds policy geometry, request/evidence and combined read-only
broker checks. `engine.py` handles reservation/replacement/cancellation states.
`native_broker.py` owns native sends and exact order/deal evidence. `controller.py`
connects fresh cancellations and publishes pending status. `native_checks.py` and
`coordinator.py` support rehearsal. `run_control.py` recovers terminal pending
records. `services/p2_demo_run.py` loads/saves signed policy; `p2_pending_check.py`
is the bounded no-send probe; `p2_account_report.py` displays pending state.
`tests/test_p2_pending_native.py` covers the new paths with invented data.

Immediate next:Phase2.1 observe/reconcile actual demo events; Phase2.2 publish
acceptance/P1 findings after10 active market days, target10 complete pairs. Declare
PASS/FAIL/INSUFFICIENT; no indefinite extension or new hidden1.3. Named defects
may require scoped repairs. Full phases/subphases are in p2_delivery_roadmap.md.
Later:bounded ML preparation/evaluation/shadow/optional demo(3–6), hosting(7), two
isolated demo users(8), separately approved live release(9). No ML, live-money,
TP3/TP4 execution, multi-user service or hosting was implemented here. P1 saved
next step remains LOCK_DECISION_EPISODE_DEVELOPMENT_BUILD_PROTOCOL.
