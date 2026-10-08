# P2 actual-source verification — 8 October 2026

## Result and conclusion

The planned **Phase 3.2 real-data acquisition and assembly verification** was
actually performed after the owner opened MT5. This is no longer a zero-data or
synthetic-only result. There were no orders or new model fits, and no controller
start/stop, approval, sizing, risk-policy or P1 changes.

| Saved evidence | Actual result |
|---|---:|
| Five-minute pages queried | 1,291 |
| Empty pages (including closed-market periods) | 370 |
| Bid/ask ticks | 796,425 |
| M1 bars in assembled earliest-version series | 4,598 |
| Compressed page bytes | 12,230,946 |
| Sampled M1/tick OHLC alignment | 2,756 / 2,756 matched, zero offset |
| Independent broker-only setups selected | 35 |
| Setups producing decisions | 20 |
| Setups with no usable decisions | 14 |
| Setups still awaiting full horizon | 1 |
| Decision points | 59 |
| Resolved gross comparisons | 18 across 8 distinct setups |
| Censored/unknown comparisons | 41 |

Actual source ticks span **October 5 04:01:30.476 through October 8 11:44:58.904,
2026, Asia/Dhaka** (raw API epochs interpreted as UTC October 4 22:01:30.476
through October 8 05:44:58.904). Absolute UTC alignment is not independently
certified. The sampled relative alignment across five UTC dates passed.

The checkpoint reached **October 8 11:45 Bangladesh time**, within the original
October 4–14 window. Empty early weekend pages were preserved, not replaced or
called complete coverage. Of all pages,146 passed the strict local continuity
check; that count is not a count of whole usable exit episodes.

| Stage | Decision rows | Resolved rows | Distinct resolved setups | Close better | Hold better | Tie |
|---|---:|---:|---:|---:|---:|---:|
| Before TP1 | 48 | 12 | 6 | 8 | 4 | 0 |
| After TP1 | 11 | 6 | 5 | 4 | 1 | 1 |

The pre/post setup groups overlap, so 6+5 is not 11 independent resolved trades.
The eight distinct resolved setups were not manually selected: all35 independent
setups were considered under the frozen rules. Tick counts are quote updates,
not independent training examples. Twenty-six episode scans encountered a
gap/quality censor; one lacked a timely entry quote. These are diagnostic counts,
not mutually exclusive trade outcome categories. Missing quotes do not prove
broker data loss: quiet trading and market closure can also create gaps. The
existing protocol does not invent an exposed price path through those gaps.

**Conclusion:** actual collection, relative alignment and the full assembly path
work on this broker data. There is still insufficient resolved evidence for a
deployable exit model. The table describes hindsight gross close/HOLD comparisons,
not executed trades, dollars, win rates or VIP performance. No retraining or
promotion was performed; the prior four-fit experiment remains unchanged.

## Code fixes made during verification

`src/trading_app/services/p2_prospective_market.py`:

- `failure_code` emits collector-specific safe codes rather than mislabelling an
  unrelated exception as a demo-shadow failure.
- `failure_summary` now prints saved cause, cursor/page counts and an actionable
  recovery instruction before a failed collect command exits. Previously it could
  print only `P2_PROSPECTIVE_WORKER_FAILED`, hiding the saved connection cause.
- `worker` preserves safe constructor/configuration failure codes before exiting;
  account details and exception text are excluded from terminal/status output.
- `collect --batches N` performs up to120 checkpointed batches without the watch
  sleep. Existing `--pages`1–12, time and storage bounds still apply. It stops
  when caught up, at budget/window end, or on a failed batch. One-shot collection
  keeps its original one-batch default; watch behavior remains unchanged.

`tests/test_p2_prospective_market.py`: six added regression tests for safe error
codes, saved constructor failures, CLI failure output and bounded/caught-up stops.
**19 collector tests passed.** The first sandbox run failed because Windows denied
temporary test-directory access; the unsandboxed fake-source runs passed. This
was an environment failure, not an assertion failure. The original connection
attempts in the sandbox failed; read-only MT5 collection outside it succeeded.
This does not imply the owner must run VS Code as administrator.

Independent saved-file inspection verified all snapshot output hashes,59 unique
matching decision/label IDs, feature chronology and zero net-profit labels. No
broader P1 or trading-execution test suite was rerun for this isolated CLI change.
No `.env` or dependency changes; ICMarkets and commented Exness blocks preserved.

## Commands: already run versus future operation

Open this repository in VS Code, select `venv\Scripts\python.exe`, then activate:

```powershell
.\venv\Scripts\Activate.ps1

# ALREADY RUN successfully: bounded read-only catch-up (0.166667 hours ~10 minutes).
# You do not need to repeat it for the saved period.
python -m trading_app.services.p2_prospective_market collect --pages 12 --batches 120 --hours 0.166667 --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"

# ALREADY RUN: verify/assemble saved evidence and display current progress.
python -m trading_app.services.p2_prospective_dataset
python -m trading_app.services.p2_prospective_market status
Start-Process '.\data\p2\reports\prospective_dataset\index.html'

# ALREADY RUN:19 fake-source collector tests, including6 new tests.
python -m unittest discover -s tests -p test_p2_prospective_market.py -q
```

The read-only catch-up command finished. **No background collector was left running
by this task.** Saved status is `WAITING_FOR_CLOSED_PAGE`, with null last_error;
that means catch-up reached the available boundary, not that a process is active.

To continue saving new pages, run this in a separate terminal with the approved
Exness demo connected in MT5:

```powershell
# NEW ongoing action; one collector only. No trading orders.
python -m trading_app.services.p2_prospective_market watch --hours 8 --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"
```

Keep PC/MT5/internet available. Ctrl+C stops this collector only. Restart the same
command to resume after eight hours/reboot; the source window ends October14
00:10 Bangladesh time. Do not re-register or delete files. Rerun the assembler
after additional data accumulates. No automated startup or monitoring was installed.

Connection/timeout failure: verify the configured terminal and approved demo,
then retry; the command now displays the saved cause and preserved cursor.
Changed-source/hash/binding errors require investigation; do not bypass them.
`PROSPECTIVE_PROXY_DATASET_BUILT` means assembly succeeded, not ML readiness.
The failure/report detail is in [p2_prospective_dataset.md](p2_prospective_dataset.md).

Demo trading remains a separate process. None of these commands was run here;
leave an existing controller running and never start a duplicate:

```powershell
python -m trading_app.services.p2_demo_run run --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"
# In another terminal:
python -m trading_app.services.p2_demo_run status
python -m trading_app.services.p2_management_audit
python -m trading_app.services.p2_account_report
Start-Process '.\data\p2\reports\management_audit\index.html'
Start-Process '.\data\p2\reports\account\index.html'
# Stop only when wanted; does not close positions/cancel pending orders:
python -m trading_app.services.p2_demo_run stop
# Only for a saved halt; retry run after P2_DEMO_RESTART_CHECK_PASSED:
python -m trading_app.services.p2_demo_run resume --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"
```

## Phase/subphase accounting and next step

| Phase/subphase | Status |
|---|---|
| 1.1–1.2 pending orders | Previously implemented |
| 2.3a/b interpretation/linkage | Supported instructions implemented |
| 2.3c/d guarded management/runner | Implemented; actual operational verification remains |
| 2.3e/f reservations/offline acceptance | Current single-pair policy implemented/tested; simultaneous hedge/add-on disabled |
| 2.1–2.2 monitoring/operational acceptance | Tools implemented; actual dynamic-demo acceptance remains |
| 3.1 chronology | Registered window/relative alignment verified; absolute UTC/live receipt parity unverified |
| **3.2 prospective acquisition/assembly** | **First actual broker run verified this turn; full window and sufficient resolved coverage remain** |
| 4.1–4.2 historical ML | Previous four-fit experiment completed; no deployable edge established |
| 5.1–5.2 ML recommendations/shadow | Not activated |
| 6.1–6.2 ML demo | Pending evidence/approval |
| 7.1–7.2 Linux/MT5 hosting | Pending operational acceptance, independent of ML success |
| 8.1–8.3 multi-user isolation/accounting/tests | Pending |
| 9.1–9.2 live release/deployment | Not approved/started |

**Next from the existing plan:** continue this registered window and refresh
Phase3.2 coverage; review the resolved pre/post-TP1 evidence at its end before
authorizing another bounded experiment. Eight resolved setups are not a reason
to rerun the old model search. No additional preparation module is needed now.
Operational2.1/2.2 received-management-versus-broker reconciliation can proceed
independently when the owner runs demo trading. Explicit channel instructions
still do not wait for ML agreement.

Runtime artifacts remain ignored: source NPZs/manifest under
`data/p2/market/prospective_exit_v1/`, updated dataset snapshots/report and
`inspection_20261008.json` under `data/p2/reports/prospective_dataset/`; bounded
catch-up output under `data/p2/reports/prospective_market/catchup_20261008.log`.
