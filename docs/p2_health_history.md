# P2 detailed controller health history

Implemented 24 September 2026 within Phase 2 observation/acceptance.

## Purpose and result

The acceptance reporter previously retained healthy samples only. It now also
saves paused, halted, stopped, stale/missing status and clock-warning observations.
This provides evidence for later fault investigations without a new manual report
implementation each day. It does not change which signals trade or place orders.

The existing page is `data/p2/reports/acceptance/index.html`. Its new Controller
health history table uses Dhaka time. `READY` means the sampled controller was
eligible to evaluate signals; individual risk/exposure/entry checks still apply.
`WAITING_FOR_MT5` is the running controller's account-response pause.
`HALTED` is a fresh reported failure. `STALE_STATUS` means the saved heartbeat is
over 30 seconds old; it cannot tell whether the process stopped or stopped reporting.
`NOT_READY` includes a reason such as quote not ready or reconciliation not recent.

Detailed sampling starts when the UPDATED reporter runs. Older healthy-only
samples remain in the original acceptance counts. This new timeline does not
reconstruct old faults. `UNOBSERVED` means no detailed health samples for that
interval; the demo may have been running while the reporter was closed.
Adjacent samples also cannot prove uninterrupted uptime. A health state near a
signal does not establish causation: use the signal's saved decision and ledger.

Real report generated/inspected on 24 September: 2 sampled dates, 0 Phase 2
attempts or complete pairs, Phase 2 net 0 USD, earlier -20.47 USD separate,
no detected ledger-integrity issues. Verdict remains INSUFFICIENT_OBSERVATIONS.
First detailed observation at 09:28:58 UTC was READY. No new trading outcome.

## Commands

Open this repository in VS Code, select `venv\Scripts\python.exe`, and open a
separate PowerShell terminal for reporting. Stop an older REPORT watcher first,
if present. Do not stop the demo merely to update this report.

```powershell
.\venv\Scripts\Activate.ps1
# Report was already generated; open it now.
Start-Process ".\data\p2\reports\acceptance\index.html"
# Keep this report terminal open for future observations, once per minute.
python -m trading_app.services.p2_demo_acceptance --watch
```

Ctrl+C in this terminal stops reporting only. Browser reloads cannot collect
data when the watcher is stopped. No automatic OS startup or background watcher
was installed or left running by the assistant. No .env edits are needed;
ICMarkets and commented Exness blocks remain unchanged.

Optional commands already run by the assistant:

```powershell
# Stop an active report watcher before a one-time refresh.
python -m trading_app.services.p2_demo_acceptance
python -m unittest discover -s tests -p "test_p2_health_timeline.py" -q
python -m unittest discover -s tests -p "test_p2_demo_acceptance.py" -q
```

Eight new health tests passed (final run 0.343 seconds); 28 existing acceptance
tests passed (1.014 seconds). Coverage includes same-minute transitions,
deduplication, new sessions, missing samples, stale/future timestamps, sanitized
errors, bounded storage, old-file upgrade and HTML escaping. The build integration
test verifies execution files are unchanged. No full execution-suite rerun was
needed because execution code was untouched. No real broker outage was induced.

For trading commands, use [p2_demo_operator_guide.md](p2_demo_operator_guide.md).
Status inspected at 09:24:37 UTC still showed the 08:27:56 UTC controller session;
the previous MT5 repair's one-time restart remains outstanding for that process.
Today's reporter update itself requires no demo restart. Do not launch a second
controller. No start/stop/resume or broker connection was performed by the assistant.

## Files, limits and next step

`p2/demo/health_timeline.py` classifies and groups observations. Only whitelisted
times/states/reasons are saved, without account numbers, message bodies or channel
IDs. `services/p2_demo_acceptance.py` stores them additively under
`health_observations` in ignored `observations.json` and renders them into the
existing JSON/page. One sample per minute is retained unless state/reason/session
changes sooner. A 50,000-observation bound fails visibly instead of silently
discarding evidence. The page shows the latest 100 groups/gaps; report.json keeps
the full detailed timeline. Tests live in `tests/test_p2_health_timeline.py`.

If a watcher lock is held, use the existing watcher or stop it before restarting;
do not delete lock/state files. If a refresh fails, the old page may be stale:
check its generation time and the report terminal. Clock regression or reaching
the storage bound requires investigation; trading is unaffected by reporter errors.

Next stays Phase 2: collect actual demo evidence and review at 10 observed market
dates, targeting 10 complete two-allocation pairs. Publish PASS, FAIL or INSUFFICIENT;
no automatic extension. Then produce the operational/P1 findings handoff.
ML v2 remains NOT_READY; no training loop is reopened. Hosted single demo after
acceptance, multi-user demo, and separately approved real-money release remain
later roadmap phases. VIP onboarding is separate and does not reset the software.
