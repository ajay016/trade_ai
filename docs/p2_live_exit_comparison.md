# Monday VIP demo exit comparison - 26 September 2026

## Daily review update - 26 September 2026

The same page now includes an automatic **daily review**, grouped by signal receipt
date in Bangladesh. Overnight outcomes stay with that receipt day, not the broker
cash-book close date. It shows all retained completed pairs' actual net results,
the smaller matched gross comparison, comparison coverage, missing-evidence
reasons and each signal's mutually exclusive execution category. An unmatched
actual loss cannot disappear into the matched sample. A gross leader describes
only the sample; no trade settings or acceptance criteria are changed.

Saved controller heartbeat/state appears on the page. A refreshed HTML page is
not proof that trading is running. No results display Unavailable and
NO_MATCHED_RESULTS. Future receipts are excluded pending a valid observation time.
Days/retained counts do not establish full-day uptime or coverage of unseen posts.

Actually run this update: **35 focused tests passed**:
`python -m unittest discover -s tests -p 'test_p2_exit_*.py' -q`.
Report/account page regenerated and inspected:SCHEDULED,0signals,0matches,
saved controller STALE_STATUS. No new native connection, order, trading start,
ML fit or .env change. Full suite not rerun;880 below is the prior implementation's
result. New review code: `src/trading_app/p2/demo/exit_review.py`; renderer/CLI:
`src/trading_app/services/p2_exit_comparison.py`; tests: `tests/test_p2_exit_review.py`.

This completes the daily-review slice of **Phase2.2**. Next remains Phase2.1/2.2
actual Monday collection, replacement verification and evidence review. **No
additional prerequisite feature is needed before that session.** All commands
below remain unchanged; there is still only one demo controller.

## Outcome

Actual demo orders remain **0.01 lot TP1 + 0.01 lot TP2**, including the saved
losing-only opposite replacement and existing pending/stop-cap/risk rules.
The normal controller now automatically observes a **TP1-only counterfactual**
on the same confirmed native fills. It places no extra orders and adds no exposure.

The prospective cohort starts **Monday 28 September 2026, 00:00 Asia/Dhaka**
(27 September 18:00 UTC), for provider alias `fxtradingvision_vip`. Earlier source
receipts, backfill, edits, other providers and positions opened before the monitor
started cannot become fresh paired evidence. No Telegram account or MT5 connection
was started by Codex in this implementation task.

This belongs to existing **Phase 2.1 monitoring / 2.2 reporting**, not a new ML
phase or a change to the real execution strategy.

## What the comparison measures

1. Preserve publication, actual local receipt and native deal-fill times separately.
2. Enroll only a confirmed two-allocation pair. Use each allocation's actual fill
   price, volume and SL. Both simulated allocations target the pair's TP1.
3. About every five seconds, read a bounded recent Exness tick interval, using
   bid for BUY exits and ask for SELL exits. Nothing is downloaded across downtime.
4. First observed SL/TP1 event determines the simulated exit. Existing actual
   early closes, including replacement, bound the counterfactual holding period.
   A TP1-only exit already reached is not overwritten by a later actual loss.
5. Compare fully resolved matched pairs. Actual broker profit, commission, swap,
   fee and net remain separate from **simulated gross**. TP1-only hypothetical
   broker charges are unknown; simulated gross is never presented as net profit.

TP1-only means **all 0.02 lots target TP1**, not half the trade size. Actual demo
keeps TP2. This is a matched-entry exit comparison, not a second independent
portfolio: TP1-only does not independently admit additional signals after it
would have exited sooner. Skipped signals still appear with recorded decisions;
they have no fabricated fills. The separate historical portfolio studies remain
the evidence about different admissions/overlaps.

## Evidence limits and failures

- Short tick reads are retrospective market observations collected during a live
  session, not proof of alternative native fills or broker TP acceptance.
- The saved adverse slippage allowance applies to simulated target/SL exits;
  target fills do not claim favorable sampled price overshoots. Actual early
  close prices are broker evidence and do not receive a second slippage charge.
- A quote gap above five seconds, invalid/conflicting same-millisecond quotes,
  missing close chronology, or an unobserved interval above 30 seconds yields
  `UNKNOWN`. A restart marks outstanding simulated allocations unknown; already
  completed outcomes remain. Missing observations never become wins or zero P&L.
- If TP1 is already behind an allocation's actual fill, its shadow result is
  unknown rather than pretending that TP could have been placed normally.
- Partial/unconfirmed pairs are not included in matched totals. Pending orders
  join only after both actual fills are confirmed. No broker entry acceptance,
  risk or margin checks are bypassed to increase the comparison sample.
- A read-only comparison failure sets `exit_comparison_state: DEGRADED` and logs
  details. It sends no orders and does not itself halt normal demo trading.
  An underlying shared journal failure is still a recorder failure.
- Research reads run outside incoming-signal qualification. They use the same
  foreground worker and native bridge; a hung native call remains subject to the
  existing worker watchdog. The observer does not guarantee uninterrupted uptime.
- Source deletion/expiry removes the attached comparison and invalidates its
  managed report. Close already-open browser tabs after privacy deletion.

## Monday: one start command

Open the repository folder in VS Code. Select `venv\Scripts\python.exe`.
No install, .env edit, new approval or policy adoption is required. Both ICMarkets
and commented Exness blocks remain unchanged in `.env.example`.

If an old controller is still running, Ctrl+C once and wait for its prompt.
Then connect MT5 to the approved Exness demo and enable Algo Trading. In one terminal:

```powershell
.\venv\Scripts\Activate.ps1
python -m trading_app.services.p2_demo_run run --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"
```

There is **one controller**, not separate TP1 and TP2 controllers. It runs until
stopped or a blocking execution fault. Keep the PC awake, internet connected and
MT5 running during the sessions you want observed. The code collects; an inactive
chat does not monitor or automatically start the process on Monday.

In another activated terminal:

```powershell
.\venv\Scripts\Activate.ps1
python -m trading_app.services.p2_demo_run status
Start-Process '.\data\p2\reports\exit_comparison\index.html'
```

Expect a recent advancing heartbeat plus `exit_comparison_state: MONITORING`
after the start date (`SCHEDULED` beforehand). That field alone is not proof of
an active process: `STALE_PROCESS` or an old heartbeat still means no verified
current monitoring. Existing order/rehearsal flags separately control demo orders.

The parent controller refreshes the new page roughly every 15 seconds. The page
reloads automatically; check its generated timestamp. No watcher command is needed.
The account report contains a link to the comparison page.

Optional read-only refresh and existing reports:

```powershell
python -m trading_app.services.p2_exit_comparison
python -m trading_app.services.p2_account_report
Start-Process '.\data\p2\reports\account\index.html'
python -m trading_app.services.p2_demo_acceptance
Start-Process '.\data\p2\reports\acceptance\index.html'
```

Stop with Ctrl+C in the trading terminal, or:

```powershell
python -m trading_app.services.p2_demo_run stop
```

Stopping does not close broker positions or cancel pending orders. Restart with
the same normal command. If startup reports a saved halt, inspect `status` and use
the existing checked recovery instructions in [p2_demo_operator_guide.md](p2_demo_operator_guide.md);
do not delete the ledger or routinely run recovery for ordinary restarts.

## Files and tests

- `src/trading_app/p2/demo/exit_comparison.py`: bounded tick reader, native deal
  timestamps, first-event counterfactual and restart/gap handling; no order calls.
- `p2/demo/native_broker.py`: attaches optional verified fill/close chronology
  to existing native evidence without changing submission requests.
- `p2/demo/controller.py`: periodic observer, independent status/error reporting.
- `p2/storage/journal.py`: comparison persists with deletable source revision.
- `p2/storage/live_report_cache.py`: invalidates comparison page on source changes.
- `services/p2_demo_run.py`: automatic observer attachment and report refresh.
- `services/p2_exit_comparison.py`: private report/JSON and gross-to-gross summary.
- `services/p2_account_report.py`: navigation link to the new report.
- `tests/test_p2_exit_comparison.py`: 24 synthetic timing, gap, privacy, native
  evidence and no-extra-order/controller-isolation tests.

Abbreviated paths above are under `src/trading_app/`. Private generated report:
`data/p2/reports/exit_comparison/index.html`; source-attached derived state lives
in ignored `data/p2/raw/journal.jsonl` and follows its retention. No secrets logged.

Commands actually run by Codex (no need to repeat):

```powershell
python -m unittest discover -s tests -p 'test_p2_exit_comparison.py' -q
python -m unittest discover -s tests -p 'test_p2*.py' -q
python -m trading_app.services.p2_exit_comparison
python -m trading_app.services.p2_account_report
python -m trading_app.services.p2_demo_run status
```

Targeted: **24 passed**. Full P2 suite: **880 passed in 50.736s**.
Inspected new report: `SCHEDULED`, zero observed signals, zero matched pairs,
zero orders sent. Existing saved controller status was `STALE_PROCESS`, not proof
of active trading. No fresh MT5 inspection, Telegram connection, demo start/stop,
actual order or new trading outcome was produced this turn.

Tests establish covered software behavior only. This feature is ready to collect
prospective comparisons, not proven to improve trading results.

## Phases: done and left

| Phase/subphase | Status and remaining work |
|---|---|
| 1.1 pending replay; 1.2 native pending lifecycle | Implemented; operational evidence remains in Phase 2 |
| 2.1 collection/reconciliation | Existing demo and guarded replacement implemented; this turn adds matched prospective TP1 observation. Real eligible replacement and comparison outcomes remain |
| 2.2 acceptance/reporting/P1 findings | Reports implemented; existing 10 observed market dates / 10 complete pairs and evidence review remain; no PASS |
| 3.1 readiness; 3.2 causal preparation | Previous preparation exists, NOT_READY for fitting; eligibility and frozen evaluation design remain |
| 4.1 candidates; 4.2 untouched evaluation | Not started; zero fits |
| 5.1 recommendations; 5.2 paired ML shadow | Not started |
| 6.1 approved ML policy; 6.2 demo verification | Not started |
| 7.1 Linux/MT5 feasibility; 7.2 hosting/recovery | Not started; can follow Phase 2 independently of ML |
| 8.1 account isolation; 8.2 accounting; 8.3 isolation checks | Not started |
| 9.1 live release; 9.2 bounded deployment | Not approved/started |

**Next is still Phase 2.1/2.2:** run the updated controller during Monday's VIP
session, inspect the first actual fills and matched TP1 outcomes/coverage, then
review the existing operational sample. No new history download or ML fitting
is required to start this observation. Ask: “Analyze the live exit comparison and
demo acceptance reports.” P1's work and recorded next step remain unchanged.
