# P2 runner-exit ML preparation — 26 September 2026

## Runner-exit source attempt closed NOT_READY — 26 September 2026

Phase3.1 saved-source audit implemented and run. All1,460 independent broker
archive hashes matched (189,915,953bytes;21,214,949 declared rows reconciled).
Returned June19–September22 envelope96days yields at most20 test calendar days;
VIP June26–September24 requested envelope91days yields at most19. Frozen requirement
is30 actual test market dates. No suitable known source; no outcome replay,
feature/label extraction, model fits, date changes, downloads or trading changes.

40 focused TP-exit tests passed, including11 new source-audit cases. Full P2 suite
not rerun. Hash integrity is not tick-value/cost validation. Saved audit/report JSON
inspected; protocol unchanged. P1 work, .env broker blocks and demo preserved.
Command already run: `python -m trading_app.services.p2_tp_exit_preparation --audit-data`.
Existing page: `data/p2/reports/tp_exit_preparation/index.html`; new evidence:
`source_audit.json` beside it. Functions/commands/results/full phases:
[p2_tp_exit_source_audit.md](p2_tp_exit_source_audit.md).

Phase3 current-source attempt is CLOSED_NOT_READY;3.2 dataset and4–6 ML remain
unstarted/conditional. Do not add more readiness packages or repeat this archive
without changed evidence. Next is Phase2.1/2.2 Monday demo collection/review under
existing settings and acceptance criteria. Phase7 hosting is independent of ML
success;8 multi-user and9 live release remain later. P1 next step unchanged.

## What this package completes

This is Phase 3.1 readiness inspection / Phase 3.2 **experiment design**, developed
while Phase 2 awaits Monday's prospective demo observations. It registers one
question: after TP1 is actually observed and the second allocation remains open,
can seven causal inputs improve closing that allocation versus keeping TP2?

This completes the specification and chronology helpers, not the feature dataset,
labels, independent audit, or Phase 3 as a whole. The older hold/replace ML v1/v2
attempts remain separate and CLOSED NOT_READY. No model was fitted here.

Actual VIP demo stays TP1/TP2, 0.01 lot each, with the existing approved pending,
stop-cap, loss/risk and losing-opposite replacement policies. The existing TP1-only
observer continues separately. This preparation is not a prerequisite to Monday.

## Frozen experiment and finite exit

Full machine-readable specification: [p2_tp_exit_ml_protocol.json](p2_tp_exit_ml_protocol.json).
The first run copies it with a digest into ignored runtime storage. Later runs
cannot silently overwrite a changed/corrupt registration.

- Seven inputs: relative TP distances, SL/ATR, remaining TP2/ATR, completed five-minute
  return, time to actionable TP1, prior adverse excursion and current spread/ATR.
  Only information available at decision time; train-only preprocessing.
- A reactive close uses the first executable bid/ask after a one-second delay,
  with a five-second sensitivity. It cannot use the earlier TP1 price. Existing
  server SL/TP2 has priority; missing chronology, quotes or costs stay unresolved.
- Always HOLD and delayed always CLOSE are decision baselines. Both targets fixed
  at TP1 from entry is a separate descriptive baseline, not a reactive fill price.
- UTC calendar split 60/20/20; whole warmup/entry/outcome interval must fit one
  split; 60-minute embargo. Connected overlapping intervals are dependence clusters.
  Exact dates and source hash are **not yet bound**; they must be frozen before
  outcome inspection. Already inspected historical/daily reports are not untouched test.
- Independent resolved floors: 300 training, 100 validation, 185 test; at least
  30 test market dates, adequate action balance and no more than 10% censoring per
  split. These are planning floors, not proof of profitability or statistical power.
- Two families: logistic regression and histogram gradient boosting. Six candidate
  fits and one selected refit planned, absolute cap 12; unused capacity is not
  permission for extra searches. Thresholds fixed in advance.
- Validation selects against both baselines; final test opened once. Promotion
  requires positive cost-stressed improvement, daily uncertainty bounds, drawdown
  and temporal stability checks. Otherwise REJECT or INCONCLUSIVE ends the attempt.
- NOT_READY ends this preparation attempt without automatic acquisition, relaxed
  criteria or shifted dates. A separately eligible source and independent dataset
  audit are needed before Phase 4. Broker prices alone do not establish eligibility
  of provider-derived timing, selection and labels. An independent broker-only
  experiment would need its own setup and cannot claim validation on VIP signals.

## Code and report

- `src/trading_app/p2/tp_exit_preparation.py`: `calendar_splits()` derives date-only
  boundaries; `episode_split()` rejects future feature availability, boundary
  crossings, unresolved outcomes and embargo violations. These are reusable pure
  helpers, not yet wired to a feature/label extraction pipeline.
- `prepare()` freezes the protocol, reuses the bounded metadata inventory and saves
  a readiness report. This deliberately cannot certify READY from manifest claims.
  It does not open outcome arrays or train a model; an independent audit remains.
- `render()` creates the local page; the service wrapper provides content-free
  diagnostic errors. `tests/test_p2_tp_exit_preparation.py` covers the new behavior.
- Saved files: `data/p2/reports/tp_exit_preparation/{protocol.json,report.json,index.html}`.
  These are research artifacts; nothing changes the controller's settings/ledger.

## Commands and actual results

Open the repository in VS Code and select `venv\Scripts\python.exe` as Python
interpreter. No `.env` changes or new dependencies. Existing ICMarkets and
commented Exness example blocks remain unchanged.

Already run by Codex with the existing venv interpreter; no need to repeat:

```powershell
python -m unittest discover -s tests -p 'test_p2*preparation.py' -q
python -m trading_app.services.p2_tp_exit_preparation
```

**26 tests passed** (12 new runner-exit cases plus 14 existing preparation cases).
Covered date-only split math, future receipts, boundary/embargo exclusion,
unresolved outcomes, immutable registration, input preservation, private-data
exclusion, bounded inventory reporting and HTML escaping. Full P2 suite was not
rerun: this isolated research service does not alter trading modules.

Actual saved JSON inspected: **PROTOCOL_REGISTERED / NOT_READY**, 18 metadata
files inspected, bounded inventory complete, zero verified training datasets,
dataset binding null, zero fits, zero orders. The HTML file was generated and
its escaped output tested; this is not a browser-rendering verification. No new
market replay, outcome analysis, MT5/Telegram connection or profitability finding.

Optional report opening / rerun:

```powershell
.\venv\Scripts\Activate.ps1
python -m trading_app.services.p2_tp_exit_preparation
Start-Process '.\data\p2\reports\tp_exit_preparation\index.html'
```

NOT_READY is a successful readiness report, not a controller failure. A protocol
change/corruption error means the frozen experiment no longer matches its source;
do not delete it to evade the check. Diagnose or explicitly register a new experiment.
File/lock errors save content-free diagnostics under `data/p2/logs`.

## Monday operation — unchanged

Start **one** demo controller in the first terminal, with MT5 connected to the
approved Exness demo and the PC awake/internet available:

```powershell
.\venv\Scripts\Activate.ps1
python -m trading_app.services.p2_demo_run run --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"
```

It can place approved demo orders and runs continuously until stopped or halted.
Do not start a second controller if one is running. In a second terminal:

```powershell
.\venv\Scripts\Activate.ps1
python -m trading_app.services.p2_demo_run status
python -m trading_app.services.p2_exit_comparison
Start-Process '.\data\p2\reports\exit_comparison\index.html'
python -m trading_app.services.p2_account_report
Start-Process '.\data\p2\reports\account\index.html'
```

The controller refreshes reports itself; manual report commands are optional.
Check a recent heartbeat and connected state, and read any gate/rejection reason;
an old saved status does not prove it is running. Stop when intended with Ctrl+C
in the first terminal, or:

```powershell
python -m trading_app.services.p2_demo_run stop
```

Stopping the controller does not close positions or cancel pending orders. For a
saved halt use [p2_demo_operator_guide.md](p2_demo_operator_guide.md), not deletion
of halt/ledger files. No demo start/stop/status or recovery was run in this task.
Monday night ask: “Analyze the saved demo and exit comparison reports.” An inactive
chat does not monitor or automatically return on Monday.

## Full phase/subphase status and next work

| Phase/subphase | Done and remaining |
|---|---|
| 1.1 pending replay; 1.2 native pending lifecycle | Implemented; operational observations belong to Phase 2 |
| 2.1 monitoring/reconciliation; 2.2 reports/acceptance | Code implemented, demo observation ongoing. Actual replacement/comparison evidence and existing 10 market dates / 10 complete-pair review remain; no acceptance PASS |
| 3.1 eligibility/readiness | This metadata check completed NOT_READY. Eligible source, exact frozen binding and independent audit remain |
| 3.2 causal experiment preparation | This turn completes runner-exit protocol and chronology helpers; audited features, branch labels, independent samples and untouched split remain |
| 4.1 candidates; 4.2 untouched evaluation | Not started; at most two families / 12 fits, conditional on Phase 3 READY |
| 5.1 recommendations; 5.2 ML shadow | Not started; only for a promoted candidate, fixed 10 market days |
| 6.1 approved ML policy; 6.2 demo validation | Not started; separate approval and bounded 10-day validation |
| 7.1 Linux/MT5 feasibility; 7.2 hosting/recovery | Not started; can follow Phase 2 independently of ML |
| 8.1 user isolation; 8.2 accounting; 8.3 isolation checks | Not started |
| 9.1 live release; 9.2 bounded deployment | Not approved or started |

**Immediate next work is Phase 2.1/2.2 Monday collection and evidence review.**
For the next research implementation, Phase 3.1 must establish an eligible source
and untouched time window; then Phase 3.2 can build/audit causal runner episodes
under this frozen protocol. Without that evidence, stop this ML attempt and keep
the deterministic demo; do not spend fits or block the operational plan.
P1 and its recorded next step remain unchanged.
