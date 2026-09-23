# P2 independent Exness history: completed bounded acquisition

23 September 2026. The one permitted acquisition job has been run and finished.
**Do not run the download again.** Inspection is offline and repeatable.
Demo execution/settings and P1 were not changed, stopped or restarted.

## Outcome

Requested the frozen calendar interval 23 September 2025 00:00 UTC through
23 September 2026 00:00 UTC (exclusive), independent of Telegram signal times.
All 1,460 six-hour requests completed in **132.193 seconds**.

| Measurement | Observed result |
|---|---:|
| Saved bid/ask ticks | 21,214,949 |
| First returned tick UTC | 2026-06-19 00:00:00.138 |
| Last returned tick UTC | 2026-09-22 23:59:58.238 |
| Compressed page payload | 189,915,953 bytes (about 190 MB) |
| Empty six-hour responses | 1,176 |
| Invalid prices / regressing timestamps / out-of-window rows | 0 / 0 / 0 |
| Conflicting prices sharing a timestamp | 153,971 |
| Observed adjacent-tick gaps over five seconds | 2,977 |
| Largest observed gap | 190,891.272 seconds |

Empty responses do not prove no trading occurred. Gaps include possible scheduled
closures and unavailable data; no historical session calendar was supplied, so the
code does not automatically label them outages or certify continuous coverage.
Same-timestamp conflicts retain their source order and are explicitly flagged;
the code does not invent sub-millisecond ordering or remove awkward observations.

**The acquisition succeeded; the frozen ML experiment is still NOT_READY.**
The designated training period contains **zero returned ticks**. Validation has
3,103,388 and test has 18,111,561. These are tick counts, not independent decisions.
No features, labels or test trading outcomes were generated/opened. Price-quality
inspection is not model evaluation. The frozen dates and model criteria are intact.

We now have an independent broker-price archive useful for a separately specified
experiment. It does not justify claiming Telegram replacement improves returns.
Historical costs/constraints, eligibility, session coverage, causal paired episodes
and sample independence still require evidence. Today's symbol specification is
stored as current-only evidence, never substituted for historical broker rules.

## Implementation

- `p2/independent_history.py`: verifies the frozen protocol, claims one job, checks
  quote quality, writes compressed pages with hashes and actual receipt times,
  commits a checkpoint after each page, and verifies saved hashes offline.
- `services/p2_independent_history.py`: read-only Exness adapter and supervised
  downloader. Checks demo/account identity before and after every request. No login
  switch, deal-history search, execution locks, order APIs or Telegram access.
- `p2/ml_preparation.py`: discovers the acquisition and explicitly reports the
  empty frozen training split; metadata alone cannot certify training eligibility.

The job stops at one year, 30 million saved ticks, 4 GB or one hour, whichever
applies first. Pages have a one-million-row bound; exceeding it stops the job.
A page that would exceed the run budget is not partially saved. Returned rows
outside a half-open requested window are counted and excluded, preventing overlap
at MT5's inclusive range endpoint. Invalid in-window prices remain auditable.

Each saved page is marked HISTORICAL_BACKFILL and records its actual retrieval
completion time separately from tick event times. Partial progress survives a
failure; an in-flight request remains distinguishable from committed pages.
The parent can terminate only its own stuck read-only worker. Ctrl+C stops this
download, not MT5 or the demo controller. Interrupted jobs cannot silently restart.

## Exact commands

In VS Code, open the repository and select `venv\Scripts\python.exe`. Use the
existing activated terminal; if needed, run `.\venv\Scripts\Activate.ps1` once.

**ALREADY RUN — do not repeat the download:**

```powershell
python -m trading_app.services.p2_independent_history download --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"
```

**Already run; safe optional inspection, no MT5 connection required:**

```powershell
python -m trading_app.services.p2_independent_history inspect
python -m trading_app.services.p2_ml_preparation
```

Expected inspection: QUERY_COMPLETE, 21,214,949 rows, 1,460 verified page hashes,
NOT_READY, and zero orders sent. The preparation report names the empty training
split. A second download returns `P2_HISTORY_JOB_ALREADY_ATTEMPTED_USE_INSPECT`;
this protects the frozen budget. Do not delete the directory to bypass it.
Hash mismatch means saved-file corruption: investigate; do not train from it.
FAILED/INTERRUPTED means inspect the saved checkpoint and content-free file/line
diagnostics in `data/p2/logs/`; it does not imply that demo execution stopped.

Saved files (ignored by Git):

- `data/p2/market/independent_v1/manifest.json`: provenance, requests/receipts,
  current specification, row counts, quality, split counts and page hashes.
- `data/p2/market/independent_v1/p0000.npz` through `p1459.npz`: bid/ask/time arrays.
- `data/p2/reports/ml_preparation/report.json`: refreshed readiness result.

No `.env` changes or dependencies. ICMarkets and commented Exness examples remain.
All unchanged demo start/status/stop and acceptance-watcher commands are in
[p2_demo_acceptance.md](p2_demo_acceptance.md). No demo restart is needed here.

## Verification actually performed

- 15 focused downloader tests passed (final run 0.441 seconds), including bounded
  time/rows/bytes, one-job enforcement, interrupted progress, hash corruption,
  quote ambiguity, exclusive endpoints and termination of only the owned worker.
- 14 preparation tests passed (final run 0.245 seconds), including new-source
  discovery and the explicit empty-training-split result.
- Earlier related history suite: 53 tests passed in 3.850 seconds, before the
  additional supervisor regression. These overlap the focused tests; do not add
  them together as distinct tests. Full execution suite was not rerun.
- Real download completed; all 1,460 page hashes verified. Independently opened
  every saved NumPy page with pickle disabled and rechecked its row count and
  price validity: all 21,214,949 rows accounted for, zero invalid prices.

These verify collection/storage behavior. They establish no win rate, profitability,
model quality, historical fill guarantee or complete broker coverage.

## Next step and finite closeout

The frozen v1 acquisition attempt is finished and v1 stays NOT_READY; no training,
repeat acquisition or date changes follow automatically. This avoids spending time
building a model whose declared training split is empty.

Operational work remains Phase 2 demo observation/reconciliation and its finite
acceptance/P1 findings review. If pursuing ML next, the concrete prerequisite is a
**new explicitly versioned protocol using the returned June–September calendar
coverage**, with causal dataset construction and chronological partitions declared
before labels/model outcomes are inspected. It must report its shorter sample and
cannot pretend v1 passed. Alternatively another eligible source is a new decision,
not permission to silently merge P1 or different-broker data.

Remaining roadmap: Phase 4 bounded evaluation only after readiness; Phase 5 fixed
shadow; optional approved Phase 6 ML demo; Phase 7 hosting; Phase 8 two-user demo;
Phase 9 explicit live-release decision. None depends on manufacturing ML success.
P1 next remains Phase 1.3 supervision, then 1.4 assembly/quality; no P1 rerun.
