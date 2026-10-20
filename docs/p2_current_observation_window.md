# Current-release demo observation window — Phase 2.1–2.2

Implemented October 20, 2026. This separates prospective observations of the
current supported signal workflow from the legacy September policy window.
It does not change the controller or its eligibility/risk rules.

## What was done

`p2_demo_acceptance --begin-window` now creates a signed, ignored local
`data/p2/reports/acceptance_current/window.json`. It records the actual start time,
settings/policy/account binding, controller version, and source fingerprint at
registration. There is no backdating option. Repeating the command returns the
existing window instead of resetting it. Restarts retain its start and samples.

The existing `acceptance_dynamic` report and observations remain separate.
The new report counts receipts and attempted orders from the new window only:

- A fresh signal published before the start but received afterward can count.
- Earlier completed pairs cannot become new-trial wins or completed trades.
- Earlier open/pending exposure and account-wide mapping/integrity problems
  remain visible and can still prevent acceptance.
- Changed account/policy/settings require review, never a silent reset.
- A different controller release cannot contribute healthy samples.
- Source-retention gaps remain explicit; this does not extend message retention.

The signed window is reporting metadata, not trading approval. No execution
ledger, halt, consent, pending policy, lot size, risk limit or .env was changed.
ICMarkets and Exness example configuration blocks remain unchanged.

## Actual registration and first result

Actually ran the registration at **2026-10-20 08:57:33.187234 UTC**, which is
**14:57:33 Dhaka**. It returned `P2_ACCEPTANCE_WINDOW_PINNED`, zero orders sent.

The first saved current report returned:

- `INSUFFICIENT_OBSERVATIONS`
- zero new attempts and zero complete closed pairs
- zero realized net in this new window
- no detected integrity issues in that snapshot
- legacy saved net $1.10, explicitly outside the new-window result

These figures do not establish profitability or completion. Initial observed-date
count was zero because the last controller heartbeat preceded registration;
only subsequent fresh observations count. One sampled date is not a full test day.
The historical acceptance report was not reset or marked passed.

## How to run now

In VS Code select the existing `venv\Scripts\python.exe` interpreter, then:

```powershell
.\venv\Scripts\Activate.ps1

# Already run successfully. No need to repeat; repetition will not reset it.
python -m trading_app.services.p2_demo_acceptance --begin-window

# One saved-file refresh; does not contact MT5 or place orders.
python -m trading_app.services.p2_demo_acceptance --current
Start-Process ".\data\p2\reports\acceptance_current\index.html"
```

For ongoing observation, use a separate terminal:

```powershell
python -m trading_app.services.p2_demo_acceptance --current --watch
```

If the OLD acceptance reporter is already running, Ctrl+C in that **reporter**
terminal first, then run the new command above. Do not stop the trading controller.
Only one acceptance watcher runs at a time. An HTML browser tab is not a watcher.
Ctrl+C stops only the reporter; it never closes trades or stops trading.
No watcher was left running by this implementation.

For comparison, the old policy report is still available at
`data/p2/reports/acceptance_dynamic/index.html`; the command without `--current`
continues to refresh that older window. This is deliberate, not a migration.

Trading start/status/stop/recovery remain in
[p2_demo_operator_guide.md](p2_demo_operator_guide.md). Do not start a duplicate
controller or run resume while it is already running.

## Common results

- `P2_ACCEPTANCE_WINDOW_NOT_STARTED`: run the one-time begin command.
- `P2_ACCEPTANCE_WINDOW_CONTROLLER_NOT_READY`: registration needs a fresh, approved,
  healthy version-5 controller status and no saved halt; it does not start one.
- `P2_ACCEPTANCE_WINDOW_CONFIGURATION_CHANGED` / `WINDOW_ACCOUNT_CHANGED`:
  investigate changed settings/account. Do not delete or overwrite the window.
- `P2_ACCEPTANCE_SOURCE_CHANGING`: three bounded reads could not capture stable
  files; retry the report later, without restarting trading.
- `INSUFFICIENT_OBSERVATIONS`: more evidence/review is required, not a trading error.
- `FAIL`: inspect reported integrity issues; do not treat it as strategy failure.

## Tests and limits

Focused tests:

```powershell
python -m unittest discover -s tests -p "test_p2_acceptance_window.py"
python -m unittest discover -s tests -p "test_p2_demo_acceptance.py"
python -m unittest discover -s tests -p "test_p2_health_timeline.py"
```

Actually passed **56/56** focused tests (4.261 seconds), including idempotent begin,
restart preservation, unchanged legacy/execution files, delayed receipt inclusion,
new versus old pairs, retained legacy exposure/faults, settings/account/release
changes, tamper detection, clock regression and bounded read-race retries.
One initial fixture test failed because its receipt was one second before the
window; the fixture was corrected to represent a post-start receipt and rerun.

No tests prove broker fills, profitability, uninterrupted uptime, interpretation
of every message or full-day observation. The new window cannot resolve historical
faults or automatically certify management/restart behaviour. Full retained source
may expire before ten active trading days; the report must then state the evidence
gap rather than silently claim complete coverage. Day-10 review can be PASS, FAIL
or INSUFFICIENT_OBSERVATIONS; it is not an automatic extension or release.

## Plan

This implements the previously recorded **Phase 2.1–2.2 observation-window
separation**. Supported-workflow implementation **2.3a–f remains complete**.
Next is actual current-window collection/reconciliation and the agreed 10-day
review, not another mandatory trading-engine feature before starting the demo.

Phase 3 dataset quality and bounded Phase 4 ML follow-up remain separate.
Phases 5–6 require a qualified model. Phase 7 hosting/API work follows the demo
review; Phase 8 multi-user isolation/accounting and Phase 9 real-money approval
remain pending. P1 work and its recorded next step are preserved.

## Final verification

- 119/119 fixed workflow checks passed on the final source.
- Full retained October12–16 replay:780 messages,128/128 reviewed expectations
  passed,652 unlabelled,0 halt rows,4 fake entries/2 fake management calls.
- Source-bound suites were refreshed for the changed P2 fingerprint; no real
  execution occurred and these are not profitability tests.
- Actual repeat registration at14:59Dhaka preserved the original14:57:33 start
  and all three legacy report files byte-for-byte. New report:1 sampled date,
  0 new attempts,0 complete closed pairs,no integrity issues,INSUFFICIENT_OBSERVATIONS.
- Current controller status was healthy/waiting for inline validation at that
  saved-file check. No watcher was started; user can run --current --watch.
- `git diff --check` passed. Existing P1 changes remain outside this commit.
