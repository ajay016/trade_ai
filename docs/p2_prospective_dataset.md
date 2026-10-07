# P2 prospective exit assembler — 7 October 2026

## Outcome and conclusion

Implemented the planned remaining **Phase 3.2 prospective dataset assembler**.
It reads the registered collector's saved pages offline, constructs independent
broker-only setups, and produces separate pre/post-TP1 features and close-versus-
hold outcomes. It reuses existing feature/setup/exit rules; this is not a new
strategy or another model search.

The real command was run. **Actual source still has zero pages and zero ticks.**
Report status is `WAITING_FOR_SOURCE_DATA`, with zero decisions/labels/fits/orders.
The registered source window remains October 4–14, 2026, 00:10 Asia/Dhaka
(UTC October 3 18:10 through October 13 18:10, end exclusive). Registration is not
collection. No current collector/controller process-health claim was made.

**Conclusion:** collection and assembly code are implemented and offline-tested;
actual source coverage and usable prospective outcomes remain unverified. No new
profit/loss result or ML advantage was established. The previous four-fit ML
experiment remains closed and unchanged. No MT5/Telegram connection, controller
start/stop, orders, .env, sizing, approvals or risk-policy changes occurred.

## How it works

- Reads a committed page prefix under the collector's lock, then releases that
  lock before assembly. Collection can append pages; hashes prevent mixing
  changed committed files into the snapshot.
- Reuses `market_features.compute_features`, the 20-bar breakout definition and
  unconditional 120-minute setup reservation. Warmup candles inform features but
  cannot create/reserve prospective trades. Setup IDs derive from time/direction.
- Keeps the earliest saved candle version. Later overlapping warmup revisions
  are counted and ignored; missing earlier candles cannot be retroactively filled
  by a later warmup download. Gaps reset recursive indicators as before.
- Reuses the relative bar/tick OHLC alignment test: at least 1,000 comparable
  minutes across three dates, >=95% agreement and >=20-point lead over alternate
  offsets. The best offset must be zero; timestamps are never shifted to pass.
  This is a relative alignment check, not proof of correct absolute UTC.
- Lists immature setups as `PENDING_HORIZON` until the saved checkpoint covers
  their full two-hour path plus three seconds. Early winners cannot receive
  preferential admission. Setups crossing the registered end are listed separately.
- Reuses `dynamic_exit_dataset.episode_rows` for both trade directions, executable
  bid/ask sides, slippage, latency, server-exit priority and delayed runner entry
  stop. Cross-page gaps/conflicts reach its censoring logic unchanged. Unknown
  branches remain null rather than invented losses.
- Features and future labels are separate JSONL files. Actual feature-bar receipt
  time is preserved, and `live_receipt_parity=false`: these are reconstructed
  decisions, not predictions actually recorded before the price moved.
- Saves immutable snapshots identified by source content. Appended data creates a
  new snapshot; old snapshots remain intact. Repeating against the same pages
  verifies/reuses the existing snapshot. Source shrink/rewrite, altered outputs
  or changed bound algorithm/protocol is refused.

All rows use `PROSPECTIVE_OBSERVATION`, not an automatic train/validation/test
assignment. Training stays disabled. This can assemble the fixed first-close/HOLD
research question; it cannot certify net account returns, handle arbitrary changing
provider instructions as ML labels, or promote a model into trading. Explicit
applicable provider management remains independent of this research.

## Important files/functions

- `docs/p2_prospective_dataset_protocol.json`: versioned assembly and chronology
  rules, separate from existing closed research protocols.
- `src/trading_app/p2/prospective_dataset.py`: `load_pages` verifies/merges saved
  data; `select_registered` selects causally and excludes warmup; `assemble`
  checks alignment/maturity and calls existing exit logic; `build` binds and
  saves immutable snapshots; `render` generates the local report.
- `src/trading_app/services/p2_prospective_dataset.py`: offline command and safe
  failure diagnostics.
- `tests/test_p2_prospective_dataset.py`: 12 new integration/invariant tests.
- Ignored `data/p2/reports/prospective_dataset/`: `index.html`, latest `report.json`,
  `binding.json`, `prefix.json`; `snapshots/<hash>/` contains `decisions.jsonl`,
  `outcomes.jsonl`, `episodes.jsonl`, source prefix and report/output hashes.

Both handoffs, command guide, file map, research plan and P2 roadmap/plan were
updated. No .env keys were added; both broker example blocks and P1 work preserved.

## Tests and real artifacts inspected

**56 unique targeted tests passed:** 12 assembler, 18 dynamic-exit dataset,
13 collector and 13 market-feature tests. Coverage includes pending paths, both
TP stages, cross-page gaps, stable setup selection, bar revision/missingness,
feature chronology, append-only snapshots, hash tampering and caching.

Additional synthetic assembly: **27 pages / 8,100 invented ticks**, one setup,
**27 decisions (7 pre-TP1, 20 post-TP1)** with 27 resolved synthetic comparisons.
Its alignment gate was explicitly stubbed to isolate assembly behavior; this is
not evidence of actual broker alignment. Alignment logic has its own regression
tests. Only labelled synthetic summary `selftest.json` was retained; temporary
fake source/decision files were discarded. No synthetic data entered the real source.

The real build and cached repeat were run and saved outputs inspected: all output
hashes match and the zero-source result is accurate. No broader execution/P1 test
suite or real collection run was performed. Tests establish software behavior,
not strategy profitability or native operational acceptance.

## Exact commands

In VS Code open this repository and select `venv\Scripts\python.exe` through
**Python: Select Interpreter**. Existing configuration/dependencies suffice.

```powershell
.\venv\Scripts\Activate.ps1

# ALREADY RUN: offline assembly. Run again after new pages accumulate.
python -m trading_app.services.p2_prospective_dataset
Start-Process '.\data\p2\reports\prospective_dataset\index.html'

# ALREADY RUN: reads saved collection state; no broker connection.
python -m trading_app.services.p2_prospective_market status

# NOT RUN THIS TURN: read-only collection, with approved Exness demo open in MT5.
# Use a separate terminal. One collector only. This does not start demo trading.
python -m trading_app.services.p2_prospective_market watch --hours 8 --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"

# ALREADY RUN: 12 new tests.
python -m unittest discover -s tests -p test_p2_prospective_dataset.py -q
# ALREADY RUN: 44 relevant regression tests.
python -c "import unittest; ps=['test_p2_dynamic_exit_dataset.py','test_p2_prospective_market.py','test_p2_market_features.py']; s=unittest.TestSuite(unittest.defaultTestLoader.discover('tests',pattern=p) for p in ps); r=unittest.TextTestRunner(verbosity=1).run(s); raise SystemExit(not r.wasSuccessful())"
```

No need to repeat registration or the tests. Keep PC/MT5/internet available during
collection. Ctrl+C stops the collector; rerunning watch resumes the same window.
Its default invocation ends after eight hours, or earlier at the window/budget.
Missed periods are retrieved only if the broker makes them available. Nothing
auto-starts after a reboot. See [p2_prospective_market.md](p2_prospective_market.md).

`WAITING_FOR_SOURCE_DATA`: no saved input yet. `WAITING_FOR_RELATIVE_ALIGNMENT`:
insufficient or mismatching alignment evidence; no exit labels are emitted.
`PROSPECTIVE_PROXY_DATASET_BUILT`: assembly succeeded; inspect counts, including
pending and censored paths, rather than assuming training readiness.
`PAGE_CHANGED`, `PREFIX_CHANGED`, `OUTPUT_CHANGED`, `BINDING_CHANGED`: evidence
or bound code changed; do not delete ledgers/bindings to bypass the check. Keep
snapshots; a changed experiment requires its own version. A lock error means retry
after the current page commit. Failures print a safe code and record diagnostics.

Normal demo commands are unchanged and were **not run** here. Leave an existing
controller running; start only one when you choose:

```powershell
python -m trading_app.services.p2_demo_run run --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"
# In another terminal:
python -m trading_app.services.p2_demo_run status
python -m trading_app.services.p2_management_audit
python -m trading_app.services.p2_account_report
Start-Process '.\data\p2\reports\management_audit\index.html'
Start-Process '.\data\p2\reports\account\index.html'
# Stop demo only when wanted; does not close positions/cancel pending orders:
python -m trading_app.services.p2_demo_run stop
# Only for a saved halt, read-only recovery; retry run only after PASSED:
python -m trading_app.services.p2_demo_run resume --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"
```

## Phase/subphase accounting and next step

| Phase/subphase | Status |
|---|---|
| 1.1–1.2 pending orders | Previously implemented |
| 2.3a/b interpretation/linkage | Supported instructions implemented |
| 2.3c/d guarded management/runner | Implemented; actual broker observation remains |
| 2.3e/f reservations/offline acceptance | Current single-pair policy implemented/tested; simultaneous hedge/add-on disabled |
| 2.1–2.2 operational monitoring/acceptance | Tools implemented; actual dynamic-demo evidence remains |
| 3.1 registered chronology | Registered window preserved |
| **3.2 prospective collection and assembly** | **Code implemented and offline-tested; assembler completed this turn. Real source acquisition/alignment/outcomes still pending.** |
| 4.1–4.2 bounded historical ML | Previous four-fit experiment completed; no deployable edge |
| 5.1–5.2 ML recommendations/shadow | Not activated |
| 6.1–6.2 ML demo | Pending evidence/approval |
| 7.1–7.2 Linux/MT5 hosting | Pending operational acceptance; independent of ML success |
| 8.1–8.3 multi-user isolation/accounting/tests | Pending |
| 9.1–9.2 live release/deployment | Not approved/started |

**Next is real-data verification within Phase 3.2, not another preparatory module:**
run the collector, rerun this assembler, inspect actual alignment/coverage and
resolved pre/post-TP1 setup counts. Diagnose concrete collection failures if any.
Only then decide whether evidence supports the next bounded ML evaluation and
Phase5 shadow work. No more tuning on the old12 evaluation setups. Operational
2.1/2.2 dynamic-demo reconciliation can proceed independently throughout.
