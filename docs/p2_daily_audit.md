# Daily signal and portfolio audit

## Automatic page now available

Use [p2_automatic_report.md](p2_automatic_report.md) to start a local page that
rebuilds every five minutes without an assistant. The commands below still work
for a one-off static snapshot. The dated findings below retain their original cutoff.

## 21 September 2026: measured findings

This is a partial-day reconstruction through **22:26:07 Bangladesh time**, not a
completed trading day or a promise about future results. Read-only collection
retrieved one bounded Telegram history page and 105,394 Exness XAUUSDm bid/ask
ticks, covering 14:48:13–22:26:07 Bangladesh time. The accessible text sample has
94 messages today: eight structured initial gold signals, of which five are
immediate provider-price instructions and three explicitly say SELL LIMIT.
Images/general commentary were not converted into invented signals.

Actual broker result already verified: ONE 0.01-lot SELL closed at its original
SL, profit **-$20.47**, commission/swap/fee zero on its two recorded deals. The
second allocation was never sent. Balance/equity $79.53. The earlier confirmation
failure and checked recovery are documented in p2_handoff.md. This audit submits
no orders and does not alter the controller, approval, risk settings or account.

Independent paths below do not mean every trade could coexist under the current
one-pair rule. All times are Bangladesh time, seconds truncated for readability.

| Signal posted | Instruction | Original-stop chronology in saved broker quotes |
|---|---|---|
| 14:49:13 | BUY | SL 15:35:34, before either target. Maximum bid before SL was 4356.391, below TP1 4359. Actual system used this signal for rehearsal. |
| 15:43:29 | SELL | SL 17:44:20, before either target. Matches actual deal closing time. |
| 16:18:40 | SELL | TP1 16:20:08, TP2 16:23:53. Current policy would skip because the previous pair remained open. |
| 17:09:20 | SELL | SL 17:35:49 before either target. Current policy would also skip this losing signal. |
| 17:42:11 | SELL LIMIT range | Lower endpoint touched 17:46:39; TP1 17:48:43, TP2 18:02:49. Upper endpoint touched 17:52:47; TP1 18:01:57, TP2 18:02:49. Neither path touched SL first. Unsupported by current controller. |
| 19:51:13 | SELL | TP1 19:53:28, TP2 19:54:23. Eligible in the fault-free, first-rehearsal-skipped reconstruction. |
| 20:30:41 | SELL LIMIT | Entry touched 21:05:54; neither target nor SL touched afterward by the cutoff. Unsupported; incomplete outcome. |
| 21:34:25 | SELL LIMIT | Entry touched 21:36:45; TP1 21:37:46, TP2 21:38:11 before SL. Unsupported by current controller. |

All seven later initial signals were SELLs. There was no opposite BUY signal
after the actual losing SELL. This does not establish the provider's intent or
foreknowledge of a loss. An unlinked stop-widening instruction at 17:35:27 cannot
be assigned safely to a specific signal. As a separate quote-touch check, if
assigned to either of the still-open earlier SELLs, the proposed wider SL was
touched at 18:05:38, before their targets around 20:02:24–25. This is not an
instruction to widen stops and is not included in the approved-policy totals.

## Portfolio comparison

Start $100, two 0.01-lot allocations, actual bid/ask spread, original SL, no
automatic move to entry. First two signals use original recorded live receipts;
other signals use the accessible edit/publication timestamp plus an assumed
10 seconds. Original backfilled text revisions and receipt times are unknown.
Entry uses the latest quote available at that decision, at most two seconds old.
Adverse slippage assumption is 0.10 at each fill; commissions/swaps assumed zero.
Current broker specifications and approximate current margin estimates are used.
Combined risk, remaining loss budget, spread, entry distance and affordability
checks reuse the demo planner. Actual historical acceptance/latency/fills and
broker stop-out are not reconstructed. Pending orders are excluded from P&L.

| Policy, with first signal skipped for rehearsal in every row | Conditional realized P&L |
|---|---:|
| Current one active pair, original SL | **-$34.004** |
| Replace only on an opposite-direction eligible signal | -$34.004 |
| Close and replace on any eligible new immediate signal | -$38.208 |
| Allow overlapping eligible immediate signals, diagnostic only | -$59.088 |

Current-policy arithmetic: simulated losing pair -$41.350 plus later winning
pair +$7.346 = -$34.004. It skips both the intervening winner and loser. Actual
-$20.47 is not this counterfactual: only one allocation really traded.
Replacement cuts the original losing pair to -$20.470 and adds the intervening
winner +$5.206, but then admits the next losing pair -$30.290, plus +$7.346 later.
It is therefore **$4.204 worse** over this sample, despite initially helping.

If rehearsal had already been satisfied before the first BUY, the current-rule
result is **-$74.052**: the BUY loses too, and the reduced account then fails the
later pair's margin-plus-risk requirement. Replacement is -$83.462. An overlapping
diagnostic reaches negative equity (-$104.342 P&L); this is an infeasible account
path, not a prediction that this broker would permit that loss. Stop-out is absent.

Sensitivity: current policy with first rehearsal skipped gives -$33.204 at zero
slippage and -$34.804 at 0.20 per fill. Uniform source-delay alternatives of zero
and 60 seconds, including the first BUY, give -$72.046 and -$62.444. These are
different assumptions, not measured delivery times. Maximum saved tick gap is
5.415 seconds. Reversing the order within all 553 same-millisecond tick pairs
changed neither the four rehearsal-skipped policies' totals nor their outcomes.
Unobserved intra-gap prices still cannot be guaranteed absent.

Conclusion: missed winning opportunities exist, but taking every later signal
or automatically replacing the current position did not improve this day's
tested totals. Pending-entry support is a concrete capability gap. One day is
not enough to select a universally better exit policy, and earlier small winning
samples do not establish profitability. No execution policy was changed.

## What was built and verified

- `p2/shadow/day_audit.py`: offline chronological portfolio comparison and separate
  pending-entry quote-touch diagnostics; no native order interface.
- `services/p2_day_audit.py`: bounded read-only broker tick download, saved-data
  replay, exact per-signal event tables and eight visual price paths. Backfill is
  never promoted to fresh execution data. Analysis respects configured retention.
- `p2/storage/live_report_cache.py`: invalidates the report when retained source
  changes or is deleted. Charts are embedded in the HTML, avoiding orphan images.
- `tests/test_p2_day_audit.py`: 15 regressions for bid/ask chronology, SL-before-TP,
  original SL after TP1, overlap, replacement, rejected replacement, pending-entry
  distinction, actual receipt timing, quote staleness, margin, negative equity,
  source redaction/blocking and report invalidation.

Tests actually run: **570 P2 tests passed in 29.437 seconds**. Read-only download
and saved-data replay ran successfully; generated chart inspected. These tests
verify software calculations, not broker execution or future profitability.
No new order, approval, ML training, .env change or P1 run occurred.

## Commands and operating alongside analysis

Open this repository in VS Code; select `venv\Scripts\python.exe`. No install or
configuration edit is required. Existing ICMarkets/Exness example blocks remain.

```powershell
.\venv\Scripts\Activate.ps1

# Open the report already generated. No collection or trading starts.
Start-Process ".\data\p2\reports\day_audit\index.html"

# OPTIONAL: recompute this same snapshot; no broker/Telegram connection.
python -m trading_app.services.p2_day_audit --date 2026-09-21

# OPTIONAL: refresh broker ticks for the selected date, then rebuild.
# Already run for this audit; no need to repeat the download.
python -m trading_app.services.p2_day_audit --date 2026-09-21 --collect --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"

# Focused offline regression tests; no orders or connection.
python -m unittest discover -s tests -p "test_p2_day_audit.py" -v

# Read controller status first; do not start a duplicate controller.
python -m trading_app.services.p2_demo_run status

# Owner starts the existing approved DEMO controller, if stopped.
python -m trading_app.services.p2_demo_run run --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"

# In another terminal: refresh/open the account report.
python -m trading_app.services.p2_account_report
Start-Process ".\data\p2\reports\account\index.html"

# Stop new demo entries when desired; this does not close existing positions.
python -m trading_app.services.p2_demo_run stop
```

The controller was STOPPED/READY_TO_START when checked in this audit. The assistant
did not start, stop or restart it; startup remains with the owner. Once the owner
starts it, continuous operation needs the PC awake, internet and MT5 connected.
Use [p2_demo_operator_guide.md](p2_demo_operator_guide.md) for recovery/status details.
Analysis publication briefly needs the shared recorder lock; if another collector
owns it, it fails instead of stopping that process. Do not launch a second Telegram
recorder beside the controller. Saved audit data can be studied independently.

Success is a generated HTML report and JSON totals with `orders_sent: 0` and
`execution_eligible: false`. These do not indicate the demo controller is running.
`P2_DAY_SOURCE_SELECTION_CHANGED` means the saved tick metadata and selected
message revisions differ; do not combine stale assumptions. Missing tick files
require one read-only `--collect`; unavailable MT5 requires the owner to connect
the existing terminal. A privacy invalidation may remove the derived report.

## Next implementation and ML research

Keep the approved demo available while development runs against saved data. Do
not automatically switch exits based on this day's outcome. First verify a real
two-allocation fill after the confirmation fix. Next compare pending-entry and
replacement rules over the retained larger sample, explicitly handling entry
touch, expiry/cancellation, original SL, concurrent exposure and the $100 budget.
Then implement the measured missing capability separately with demo regressions;
deploy it in a short controlled restart rather than pausing for a new ML project.

ML is a possible research branch, not a repair for order-confirmation errors.
Its target should be specific: given only information available now, does holding
or replacing improve expected net result? Include losing and unresolved signals,
costs, complete price paths and feature timestamps. A year of records can help,
but its number of independent setups and regimes matters more than its calendar
length. Split training/validation chronologically and keep overlapping trades
together; compare against the current rule on unseen periods before adoption.
Future P1 combination remains a separate research decision and does not change
P1's saved next step: LOCK_DECISION_EPISODE_DEVELOPMENT_BUILD_PROTOCOL.
