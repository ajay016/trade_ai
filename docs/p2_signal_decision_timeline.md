# P2 acceptance page: per-signal decision and execution timeline

24 September 2026. Phase 2 reporting improvement; no execution-policy change.

## What the page now explains

The existing acceptance page includes each retained, parsed initial signal in the
current Phase 2 window. It shows provider/side, publication time, actual local
observation time, capture mode, live receipt delay, saved decision time/code,
plain-English explanation, intended/recorded allocation states and verified closed
net USD when available. Display times are Asia/Dhaka (UTC+6); JSON retains UTC offsets.

Publication, observation and decision are separate events. A historical receipt
has no claimed original live latency. Negative live delay is a clock warning, not
silently clamped to zero. A missing decision has the existing 30-second grace
period, then needs investigation; it is not automatically a missed eligible trade.

A controller decision is not broker-fill evidence. Pending remains pending; an
intended second leg without a native attempt is NOT_SUBMITTED. An old unconfirmed
submission decision remains visible even if later saved broker evidence confirms
its eventual close. Closed amounts require verified history and matching signed
profit/commission/swap/fee totals; unknown amounts do not become zero. The JSON
includes per-leg signed amounts. This report makes no fresh MT5 inquiry.

The table contains no raw message bodies, account numbers, channel/message IDs or
broker tickets. Redaction/retention filtering is inherited from the journal
snapshot; removed messages disappear on the next successful report refresh.
Older reports left open without the watcher are snapshots, not current evidence.

## Actual results inspected

The regenerated page/JSON contain two retained Phase 2 initial signals:

| Published, Dhaka | Side | Actual receipt delay | Saved decision | Recorded attempts |
|---|---|---:|---|---:|
| 22 September 2026 14:58:13 | SELL | 9.092 s | P2_DEMO_ENTRY_DISTANCE | 0 |
| 22 September 2026 19:49:40 | BUY | 3.650 s | P2_DEMO_STALE_QUOTE | 0 |

No new Phase 2 trade outcome: zero attempted/completed pairs, zero Phase 2 realized
P&L; the earlier -20.47 USD remains separate. Acceptance is still
INSUFFICIENT_OBSERVATIONS with one sampled date, not a strategy pass/fail.

Read-only controller status at inspection: CONNECTED_IDLE, fresh heartbeat,
DEMO_EXECUTION/PENDING_V1, no last error, zero positions/pending orders, but
STALE_QUOTE and orders_enabled false. This was a running controller temporarily
unable to submit on that quote, not evidence it stopped. The reason the quote was
stale was not diagnosed in this reporting task; do not infer an outage or closure.

## Files and functions

- `src/trading_app/p2/demo/signal_audit.py`: `signal_detail()` joins the selected
  observation to exact saved engine/native keys internally and emits a private
  timeline row; `realized()` validates closed cost totals; explanations retain
  original decision meaning instead of rewriting history from later evidence.
- `src/trading_app/p2/demo/acceptance.py`: `summarize()` adds the chronological
  timeline using the same selected rows and retention window as existing counts.
- `src/trading_app/services/p2_demo_acceptance.py`: `render()` adds the escaped,
  horizontally scrollable table and explicit saved-evidence/timezone limitations.
- `tests/test_p2_demo_acceptance.py`: seven new timeline cases and strengthened
  redaction coverage; 28 total tests passed in 1.033 seconds.

Tests cover receipt chronology, clock warnings, backfill, pending/partial pairs,
later confirmations, unknown fees, identifier exclusion and HTML escaping, plus
the previous acceptance tests. Full execution tests were not rerun because no
execution code changed. Real JSON/HTML and both timeline records were inspected.
Tests establish reporting behavior, not fills, uptime or strategy profitability.

## Commands: what to run now

Use the repository's VS Code terminal and existing `venv\Scripts\python.exe`.
The page is already regenerated; no need to rerun the one-time build.

```powershell
Start-Process ".\data\p2\reports\acceptance\index.html"
```

For automatic minute-by-minute refresh, use a separate activated terminal:

```powershell
python -m trading_app.services.p2_demo_acceptance --watch
```

If an older REPORT watcher is running, Ctrl+C in that report terminal and restart
only the watcher to load this change. Do not stop/restart the DEMO controller.
Do not run two watchers. This implementation did not leave a watcher running.

Already run; optional reproduction when no watcher holds its lock:

```powershell
python -m trading_app.services.p2_demo_acceptance
python -m unittest discover -s tests -p "test_p2_demo_acceptance.py" -q
```

Existing trading commands are unchanged:

```powershell
# Read status in a second terminal.
python -m trading_app.services.p2_demo_run status
# Start ONLY if stopped; never start two controllers.
python -m trading_app.services.p2_demo_run run --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"
# Stop only when you intend to stop demo trading.
python -m trading_app.services.p2_demo_run stop
```

Stopping Python does not cancel broker-held orders or close positions. Full
operating instructions remain in [p2_demo_acceptance.md](p2_demo_acceptance.md).
SOURCE_CHANGING means the writer raced the report read; the existing bounded retry
or next refresh applies. A watcher-lock message means another report watcher may
already be running. Neither requires restarting the trading controller.

No `.env`/dependency changes. ICMarkets and commented Exness example blocks,
P1 code, saved next step and dirty work are preserved. No broker connection,
orders, ML training or additional history download occurred.

## Next

Continue Phase 2 actual observation/reconciliation and its scheduled acceptance
review. This table is part of Phase 2.2, not an additional release phase. No
further reporting code is required merely to wait for new signals. Investigate
actual missing decisions/uncertain fills if they appear; do not force trades to
meet sample targets. ML v2 stays NOT_READY/closed; hosting after operational
acceptance, then isolated multi-user demo and explicit live-release remain later.
