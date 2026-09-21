# Pending-entry replay and demo policy proposal

## Implementation update — 22 September 2026

Phase1.2 native LIMIT execution/reconciliation is now implemented and read-only
broker checks passed. See [p2_native_pending.md](p2_native_pending.md). The policy
below remains the design basis; owner startup explicitly adopts its signed addendum.
No native pending orders were sent during implementation. Next is Phase2 observation,
not another pending implementation package. Historical replay results below unchanged.

22 September 2026. Phase 1, package 1 of [p2_delivery_roadmap.md](p2_delivery_roadmap.md)
is implemented: offline replay, measured comparison and a concrete policy proposal.
Package 2 (native pending execution/reconciliation) remains next. No pending orders
were placed or enabled. Existing immediate-signal demo behavior is unchanged.

## Evidence inspected and limits

The older frozen cohort has 139 revisions. Under the CURRENT configured 10-day
retention window, 12 are retained/in-window, 97 are outside the window and 30 exact
revisions are unavailable. None of the 12 usable historical cohort revisions are
LIMIT signals. Unavailable revisions are not automatically called deletions.
Older material was not reinstated or used to manufacture a larger pending sample.

The usable pending sample is the three LIMIT signals on 21 September, alongside
five immediate signals. Replay reused 110,269 saved Exness bid/ask ticks through
23:00:32 Bangladesh time. No new broker connection, Telegram download, retention
change, ML training, order, controller start/stop or deployment occurred.

Fixed comparison declared in code: near/far range endpoint x 1-hour/4-hour expiry,
with cancellation of an UNFILLED pending pair when a qualifying new initial signal
arrives. The existing market-only policy is the baseline. Both first-rehearsal
skipped and already-satisfied variants are reported. There are 10 portfolio cases
and 12 independent LIMIT cases, not 22 independent real trades.

## Measured conditional results

Starting $100, 0.01 lot per allocation, original provider SL, current account/risk
constraints, observed spread, prior slippage/cost assumptions. Limit entries fill
at their specified price; two simultaneous full fills, successful cancellation and
no cancel latency are assumptions, not measured broker behavior. All reported
profits/losses below are hypothetical, not new account results.

| First signal skipped for rehearsal | Closed P&L | Floating P&L | Combined | Max drawdown |
|---|---:|---:|---:|---:|
| Current market-only rule | -$34.004 | $0 | -$34.004 | $48.594 |
| Add pending entries, all four tested variants | -$30.104 | +$4.268 | -$25.836 | $59.420 |

Adding pending improves cutoff equity by $8.168 but increases maximum drawdown by
$10.826. Floating profit is not booked profit. The 17:42 LIMIT is skipped because
the earlier losing pair remains open. The 20:30 LIMIT activates around21:05;
TP1 later closes, TP2 remains open at cutoff. Therefore it blocks the21:34 LIMIT,
even though that later signal independently reaches both targets.

If rehearsal had already passed BEFORE the first BUY, current-rule P&L is
-$74.052. Adding pending gives -$65.252 closed, no floating, all four variants tied.
Lower equity rejects the20:30 pending pair on affordability; the smaller-risk
21:34 pair qualifies and reaches both targets. This difference is account/risk
path dependence, not a model selecting a future winner.

Near/far endpoint choices matter for the independent17:42 range signal but not
this day's one-pair portfolio because that signal is blocked. One-hour versus
four-hour expiry cannot be distinguished by these three cases. No optimal expiry
or general profitability claim is justified. The package is complete with this
evidence limit; do not extend research indefinitely to force a positive answer.

## Concrete next demo policy proposal (not enabled/approved by this change)

Proposed version: PENDING_V1. This is operationally bounded, not an optimized rule.

1. Initially support explicit SELL LIMIT instructions with complete entry/SL/TP1/
   TP2. Replay also covers BUY LIMIT, but STOP/STOP LIMIT remain unsupported.
2. For a SELL range use its lower endpoint; for a BUY range the upper endpoint.
   Freeze this choice before observing the outcome. Each of two allocations uses
   that same entry, existing0.01 lot size and provider's original SL.
3. A pending pair reserves the ONE permitted signal-pair slot and its combined
   risk/margin. It is not free exposure because no position has filled yet.
4. Proposed owner timeout: **one hour from placement**. A provider-specified expiry
   can shorten it. This is not claimed as the provider's instruction or as the
   most profitable duration. Four hours remains a measured alternative with no
   distinguishing evidence in this sample. Native implementation must label the
   owner policy explicitly; do not silently change the approved market settings.
5. A qualifying new initial signal may replace an UNFILLED pending pair: cancel,
   verify both cancellations/no fills, then revalidate the new pair. Rejected,
   unparseable or unrelated messages cannot cancel a valid pending pair.
6. An exact linked provider CANCEL can cancel its unfilled pending pair. Orphan
   instructions cannot be guessed. Amendments remain unsupported in this version.
7. Once either allocation fills, exposure is active. Do not automatically close
   it, reverse it or widen/move its SL for a later signal. Partial activation needs
   explicit ledger reconciliation; no blind replacement or duplicate submission.
8. Already-marketable/too-close limit instructions must not silently become market
   orders. Check broker-supported order type, tick/lot steps, stop/freeze distances,
   expiry mode, filling policy and order_check before placement.
9. Resolve cancellation/fill races and expiry using broker evidence. If a fill or
   cancellation is uncertain, stop new entries and preserve the durable intent.
   A filled position retains its SL/TP; expiry must not close it.
10. Keep current spread, combined-risk, loss-budget and one-pair controls. The
    immediate-entry distance cap does not mean a pending price must be within$2
    of the CURRENT market; its eventual limit fill must respect its specified price.

The next implementation is native adapter/ledger support, crash/restart/cancel-race
tests and read-only broker feasibility checks. This proposal needs adoption for
demo execution; this replay does not modify the owner's existing consent. Do not
defer that implementation into a new ML project. Phase2 is operational acceptance;
Phases3–6 are the separately bounded ML experiment, then hosting/multi-user/live gates.

## Important code and verification

- `p2/shadow/day_audit.py`: extends the existing replay with optional pending state,
  reserved exposure, expiry, linked cancellation, prevalidated replacement and
  limit-price activation. Default market-only behavior is preserved.
- `p2/shadow/pending_study.py`: fixed comparison grid plus independent LIMIT cases;
  does not import a native broker interface or send orders.
- `services/p2_pending_study.py`: read-only retained-cohort inventory and saved-data
  analysis command; prints results without writing to the live journal/ledger.
- `services/p2_day_audit.py`: attaches source-bound pending experiments to the
  existing automatic/static report. Existing retention/deletion guards apply.
- `tests/test_p2_pending_study.py`:16 synthetic regressions for fills on bid/ask,
  exact expiry, provider expiry, range endpoints, reservation, rejection, cancellation
  races, late cancellation/unknown coverage, gap stops and risk/margin.

Tests actually run: **597 P2 tests passed in39.984 seconds**. After the final
expired-replacement safeguard, all16 focused pending tests passed in0.008s. The real saved-data
command completed; a temporary separate local report served the new table, charts,
10 portfolio cases and12 independent cases, with orders_sent0. That temporary
report process was stopped; existing demo/report processes were untouched.
Tests verify software behavior and calculations, not actual broker pending fills,
atomic two-order execution, an error-free system or strategy profitability.

## Commands now

Open the repository in VS Code, select `venv\Scripts\python.exe`. No editable
install, new environment or .env edits required. ICMarkets and commented Exness
example blocks are unchanged. Do not restart demo merely to view this analysis.

```powershell
.\venv\Scripts\Activate.ps1

# ALREADY RUN: saved-data pending analysis; optional to reproduce.
python -m trading_app.services.p2_pending_study --date 2026-09-21

# Existing reporting terminal ONLY: Ctrl+C, then restart to load updated code.
# This does not stop demo trading in its separate terminal.
# Fixed date displays the inspected historical comparison, without MT5 downloads.
python -m trading_app.services.p2_day_report --date 2026-09-21 --saved-only
# Open http://127.0.0.1:8766/ and find 'Pending-entry experiment'.

# For ordinary automatic current-day reporting, use THIS instead of the fixed date.
python -m trading_app.services.p2_day_report --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"

# Read-only demo status; keep an already-running instance running.
python -m trading_app.services.p2_demo_run status
# Only if stopped and you want to start the existing approved market-order demo:
python -m trading_app.services.p2_demo_run run --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"
# Stop demo entries only when desired; does not close existing positions:
python -m trading_app.services.p2_demo_run stop

# Refresh/open actual account reporting separately from hypothetical analysis:
python -m trading_app.services.p2_account_report
Start-Process ".\data\p2\reports\account\index.html"

# ALREADY RUN: offline regression checks, no broker connection or orders.
python -m unittest discover -s tests -p "test_p2_pending_study.py" -v
python -m unittest discover -s tests -p "test_p2_*.py" -q
```

Use only ONE reporting command at a time. The fixed-date saved-only mode does not
collect new prices. Normal mode needs MT5 and the separate recorder/demo process
for new messages. Stopping a reporting terminal stops reporting only.

Success: P2_PENDING_REPLAY_COMPLETE and orders_sent0; the HTML table explicitly
says the experiment is not enabled for trading. P2_ALREADY_RUNNING can mean the
report worker is briefly using its separate analysis lock; retry later, do not
stop demo. P2_DAY_SOURCE_CHANGED means messages changed during the read-only
analysis; retry from the latest saved snapshot. Missing saved tick files need a
bounded read-only history collection, not fabricated prices. Missing/expired source
messages cannot be reinstated merely to enlarge the sample.
