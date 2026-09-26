# Runner-exit saved-source audit — 26 September 2026

## Conclusion and scope

**CLOSED_NOT_READY for this ML attempt using the known saved sources.** This is
a Phase 3.1 source-feasibility result, not evidence that P2 trading has failed.
No model fits, new outcome replay or new trading results. The Phase 2 demo stays
TP1/TP2 with its separate TP1-only observer. Do not keep adding preparation tasks
or rerunning the same data hoping to obtain READY.

The previous offer to build training examples was conditional on source suitability.
That condition failed. We therefore did not build a feature/label dataset from
an unsuitable source or silently alter the frozen experiment to make it fit.

## Actual files inspected and result

| Source | Recorded period / bound | Calendar envelope | Optimistic 20% test calendar days |
|---|---|---:|---:|
| Independent broker archive | First event 19 June 2026 00:00:00.138 UTC; last event 22 September 23:59:58.238 UTC | 96 days | 20 |
| VIP history request | 26 June 2026 14:23:56.512831 UTC to 24 September 14:23:56.512831 UTC | 91 enclosing days | 19 |

The frozen protocol requires **30 actual test market dates**. Even counting
weekends, partial days and gaps as available days, neither window can satisfy it.
These hypothetical split boundaries are capacity calculations, not a new dataset
registration or an outcome-driven replacement of the frozen protocol.
The VIP window is a requested-history envelope, not proof of continuous messages
or broker price coverage. The broker's year-long requested range is not the
shorter period actually returned.

Broker archive integrity: **1,460 files, 189,915,953 bytes, all SHA-256 hashes
matched**. Manifest page totals reconcile to **21,214,949 declared rows**.
Hash verification does not decode or revalidate those tick values. Existing
manifest quality counters report 153,971 conflicting same-timestamp rows,
2,977 gaps above five seconds and 1,176 empty pages; these counters were not
recomputed. Empty pages are not proof of market-data loss without a session audit.

Other unresolved requirements remain: causal runner episodes, verified historical
costs/constraints, suitable source provenance and an untouched evaluation source.
Already inspected historical reports cannot serve as an untouched holdout.
The independent broker fallback also needs its own registered setup; it cannot
silently substitute for a VIP-signal experiment.

## What was implemented

- `src/trading_app/p2/tp_exit_source_audit.py`: `coverage()` calculates an optimistic
  calendar capacity using the frozen split; `verify_archive()` validates bounded
  file names, size/hash and manifest totals; `audit_sources()` combines the known
  source evidence without reading message bodies or prior outcome reports.
- Existing `p2/tp_exit_preparation.py` adds an explicit audit option, writes
  `source_audit.json`, and renders measured source limits in its existing page.
- Existing `services/p2_tp_exit_preparation.py` exposes `--audit-data`.
- `tests/test_p2_tp_exit_source_audit.py` adds synthetic corruption, bounds,
  privacy, calendar, integration and unchanged-registration checks.

Reads are bounded to 1,464 archive pages / 4 GB. Missing, changed, duplicate,
out-of-directory or hash-mismatched files cannot pass integrity. Manifest identity
is rechecked after hashing. Neither metadata flags nor a sufficiently long date
range can by themselves authorize training. No new dependency or `.env` key.
ICMarkets/Exness example blocks, P1, demo settings and controller remain unchanged.

## Commands, expected output and actual tests

In VS Code open the repository, select `venv\Scripts\python.exe`, then:

```powershell
.\venv\Scripts\Activate.ps1
python -m trading_app.services.p2_tp_exit_preparation --audit-data
Start-Process '.\data\p2\reports\tp_exit_preparation\index.html'
```

**Already run by Codex; no need to repeat.** Saved JSON inspected. Expected current
result: `SOURCE_ATTEMPT_CLOSED_NOT_READY`; the source audit says `CLOSED_NOT_READY`.
This is a successful negative readiness assessment, not a demo-controller error.
Use `--audit-data` when rebuilding this evidence page; omitting it runs only the
older metadata-preparation check and does not perform/archive a new hash audit.

Tests actually run:

```powershell
python -m unittest discover -s tests -p 'test_p2_tp_exit*.py' -q
```

**40 tests passed**, including 11 new source-audit tests, existing preparation
tests and existing TP-exit tests. They verify calendar bounds, use of returned
rather than requested history, hash/size failures, duplicate/path/byte bounds,
manifest totals, source redaction and report integration. Software tests do not
establish market quality or strategy returns. Full P2 suite not rerun because
trading modules were not changed. No visual browser verification claimed.

`UNAVAILABLE_OR_INVALID` means inspect the source's fixed error code: hash/size
mismatch indicates archive inconsistency, a page/byte bound prevents excessive
reads, and missing metadata means unknown—not an empty successful dataset. Errors
never include account fields or source bodies. Top-level failures retain the
existing content-free diagnostic logging under `data/p2/logs`.

## Normal demo commands — not run in this task

Start only one controller, with the approved Exness demo connected in MT5:

```powershell
python -m trading_app.services.p2_demo_run run --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"
```

In another activated terminal:

```powershell
python -m trading_app.services.p2_demo_run status
python -m trading_app.services.p2_exit_comparison
Start-Process '.\data\p2\reports\exit_comparison\index.html'
python -m trading_app.services.p2_account_report
Start-Process '.\data\p2\reports\account\index.html'
```

Reports refresh automatically with the controller; manual refresh is optional.
Check recent heartbeat and connected state. Stop when intended with Ctrl+C in the
running terminal or `python -m trading_app.services.p2_demo_run stop` in another.
Stopping does not close positions/cancel pending orders. Recovery instructions:
[p2_demo_operator_guide.md](p2_demo_operator_guide.md). No controller start, stop,
MT5/Telegram connection or native order occurred in this task.

## Phases, remaining work and next step

| Phase/subphase | Current status |
|---|---|
| 1.1 pending replay / 1.2 native pending lifecycle | Implemented |
| 2.1 monitoring / 2.2 reports and acceptance | Implemented; Monday's actual fills, comparison/replacement evidence and existing 10 market dates / 10 complete-pair review remain; no PASS |
| 3.1 source readiness | This task completes the known-source audit: CLOSED_NOT_READY |
| 3.2 causal dataset preparation | Protocol/helpers exist; real feature/label dataset and independent audit not built because the source gate failed |
| 4.1 candidates / 4.2 untouched evaluation | Not started; no fitting under current sources |
| 5.1 recommendations / 5.2 ML shadow | Not started; conditional fixed 10 market days |
| 6.1 approved model policy / 6.2 demo validation | Not started; conditional approved 10-day exercise |
| 7.1 Linux/MT5 feasibility / 7.2 hosting and recovery | Not started; independent of ML success, follows operational acceptance |
| 8.1 account isolation / 8.2 accounting / 8.3 isolation tests | Not started |
| 9.1 live release / 9.2 bounded deployment | Not approved/started |

**Next: Phase 2.1/2.2 Monday collection and actual evidence review.** No extra ML
preparation is needed before running it. This source attempt is closed; revisit
Phase 3 only when a genuinely new eligible source/unexamined evaluation period is
available, not merely because another implementation turn is requested. One Monday
does not cure the frozen sample/window requirements. Ask this chat to review the
saved reports afterward; it does not automatically monitor while inactive.
P1 and its recorded next step are preserved.
