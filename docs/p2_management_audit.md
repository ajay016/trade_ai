# Management execution audit — 29 September 2026

## Outcome and purpose

This implements the dynamic-management reporting part of Phase **2.1/2.2**.
The reusable page traces retained channel instructions to saved controller decisions,
linked allocations, durable action attempts, confirmations and TP1/runner states.
It replaces repeated manual file inspection with a repeatable command and optional
60-second watcher. It does not start trading, recover a halt or connect to MT5/Telegram.

The previous 2.3a–d execution logic is unchanged. No order policy, risk, sizing,
approval, ledger or P1 data was changed. No .env edits, dependencies or installs
are needed; both ICMarkets and commented Exness blocks are preserved.

## Real saved-file results inspected this turn

- Source journal: **4,703 retained revisions** before this report's time filtering.
- **119 supported management receipts**, with publication times September 21
  08:36:59–September 28 15:08:35 UTC (14:36:59–21:08:35 Dhaka).
- Saved decisions: 11 `NOT_NEW_SIGNAL_MESSAGE`, 11 `NOT_PARSED_INITIAL_SIGNAL`,
  97 without a saved controller decision. These are receipts, not 119 trade signals.
- **Zero dynamic action attempts or confirmations**; no management policy or
  management-action sidecar exists in the inspected local files.
- Saved controller heartbeat remains September 28 16:29:15 UTC, FAILED/HALTED.
  It is not current broker exposure or proof of an active process. No fresh broker
  inquiry, recovery, activation, start, stop or order submission was performed.

Conclusion: reporting is working, but there is **no actual dynamic execution
evidence yet**. `OBSERVATIONS_INCOMPLETE` is the correct result. Historical
reinterpretation does not establish that each message was eligible at its original
receipt, that the controller was running, or what its trade would have earned.
The separate 222-message download from the previous turn was a different history
review and was not injected into the controller journal or treated as live.

## Changed functions/files

- `src/trading_app/p2/demo/management_audit.py::summarize`: pure saved-evidence
  join, account/settings checks, exact executor-key association, per-allocation
  timelines, unresolved-intent flags and lifecycle evidence requirements.
- `src/trading_app/services/p2_management_audit.py::build`: coherent, read-only
  source snapshot with mutation checks; writes only the derived report.
  `render` produces escaped local HTML; `main` provides one-shot/`--watch` operation.
- `src/trading_app/p2/storage/live_report_cache.py`: adds the new report's fixed
  cache files to existing source privacy invalidation. Execution ledgers are retained.
- `src/trading_app/services/p2_account_report.py` and `p2_demo_acceptance.py`:
  link to the management audit page. Its watcher is separate from trading.
- `tests/test_p2_management_audit.py`: 13 new tests, including full fake
  early-close/runner-stop/runner-close sequences, wrong account/position,
  duplicate report builds, retention/removal, unresolved actions, later amendments,
  chronological errors and HTML escaping.

Report: `data/p2/reports/management_audit/index.html`, `report.json`, `binding.json`.
No message bodies, account identity or credentials are exported. Separate source
publication, actual local observation, decision, intent, confirmation and broker
close times are shown where available. Confirmation time is not fill time.
An action confirmed earlier can differ from the current snapshot after another
amendment; this alone does not prove failure. Removed/expired source details are
withheld, while outstanding uncertain actions still flag execution risk.

`READY_FOR_MANUAL_LIFECYCLE_REVIEW` is only an invitation to review the evidence:
it does not grant operational acceptance, profitability, ML readiness or order authority.
The page lists supported interpretations only; it does not claim universal language
coverage. It has no counterfactual tick replay or predictions. Closed-runner evidence
can retain the prior confirmed entry-stop action without inventing an SL observation.

## Commands and tests

Open this repository in VS Code; choose `venv\Scripts\python.exe` with **Python:
Select Interpreter**. All commands below run from the repository root.

**Already run by Codex:** `p2_demo_run status`, the one-shot audit, account report,
and the regression below. Saved JSON counts/date ranges/decisions were inspected.
**88 targeted tests passed in 12.088 seconds**. These are fake/offline software
checks, not real broker lifecycle validation or strategy evidence. No need to repeat
them merely to complete this implementation.

```powershell
.\venv\Scripts\Activate.ps1

# Refresh the saved-evidence page (already run; safe to repeat).
python -m trading_app.services.p2_management_audit
Start-Process ".\data\p2\reports\management_audit\index.html"

# OPTIONAL separate report terminal: refresh every 60 seconds. Not started by Codex.
python -m trading_app.services.p2_management_audit --watch
# Ctrl+C stops only this report watcher, not trading.

# Repeat the exact 88-test regression if wanted (already passed).
python -c "import unittest; patterns=['test_p2_management*.py','test_p2_demo_acceptance.py','test_p2_account_report.py','test_p2_opposite_report_privacy.py']; suite=unittest.TestSuite(unittest.defaultTestLoader.discover('tests',pattern=p) for p in patterns); result=unittest.TextTestRunner(verbosity=1).run(suite); raise SystemExit(not result.wasSuccessful())"
```

Success: a generated report path, `orders_sent: 0`, and a meaningful evidence status;
tests end `OK`. No action evidence yields `OBSERVATIONS_INCOMPLETE`, not an error.
`SOURCE_CHANGING` means the controller wrote during the snapshot: retry/report watcher
will refresh. `BINDING_MISMATCH` means incompatible saved account/settings evidence;
do not combine or delete ledgers. A failed refresh leaves the older page potentially
stale; check its generated time. Privacy invalidation may remove the old page until
the next successful generation.

**Trading commands remain unchanged and were NOT run here.** If an old controller
is running, stop it with Ctrl+C and wait for its prompt first. With the approved
Exness demo connected in MT5:

```powershell
# One-time additive management activation; no orders.
python -m trading_app.services.p2_demo_run adopt-management

# Required for the currently saved halt; read-only broker reconciliation.
python -m trading_app.services.p2_demo_run resume --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"

# Only after P2_DEMO_RESTART_CHECK_PASSED: ONE trading terminal.
python -m trading_app.services.p2_demo_run run --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"

# In another terminal: status / report / stop when wanted.
python -m trading_app.services.p2_demo_run status
python -m trading_app.services.p2_account_report
Start-Process ".\data\p2\reports\account\index.html"
python -m trading_app.services.p2_demo_run stop
```

Trading runs continuously until stopped or faulted. The report watcher does not
place trades. Stopping either process does not close broker positions; only stopping
the trading controller prevents its dynamic management. Existing broker SL/TP remains.
Do not run two trading controllers or delete halt files to force a restart.

## Plan placement and next implementation

| Phase/subphase | Status |
|---|---|
| 1.1 / 1.2 pending replay/native lifecycle | Previously implemented |
| 2.3a interpretation / b linkage / c execution / d runner transition | Previously implemented/tested; actual operational evidence remains |
| **2.1 observation / 2.2 reporting** | **This turn adds repeatable dynamic action audit. Operational acceptance remains unpassed.** |
| 3.1 exit experiment / 3.2 causal decision dataset | **Next implementation:** freeze pre/post-TP1 close/hold decision rows, eligibility and outcome windows; distinguish missing outcomes from labels |
| 4.1 baseline/models / 4.2 chronological evaluation | Pending suitable exit dataset; two families, at most 12 fits; explicit instructions do not wait for prediction |
| 5.1 recommendations / 5.2 ML shadow | Pending evaluated candidate and bounded prospective comparison |
| 6.1 approved ML policy / 6.2 demo evaluation | Pending, no automatic promotion |
| 7.1 Linux/MT5 feasibility / 7.2 hosting/recovery | Pending operational acceptance, independent of ML success |
| 8.1 isolation / 8.2 accounting / 8.3 multi-user tests | Pending |
| 9.1 live release / 9.2 deployment | Not approved or started |

Operationally, the owner can activate/reconcile/start as above; the audit can then
observe real channel management while Phase 3 development proceeds separately.
No further reporting feature is a prerequisite to starting that observation.
No P1 rerun, sealed outcome access, automatic P1 join or new training occurred.
