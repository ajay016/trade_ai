# P2 demo acceptance page and owner commands

## Per-signal timeline added — 24 September 2026

The same page now explains each retained Phase 2 signal, receipt delay, saved
execution/rejection decision and broker allocation evidence. See
[p2_signal_decision_timeline.md](p2_signal_decision_timeline.md) for results and
commands. No demo restart; restart only an already-running older REPORT watcher
to load changed rendering. Report already regenerated; 28 acceptance tests passed.

23 September 2026. Phase 2 tooling, not completed demo acceptance.
Existing venv is active; use python from the repository's VS Code terminal.
No .env changes, dependencies, account switch or demo restart are needed.
ICMarkets and commented Exness example blocks remain untouched.

## What was built

A separate read-only program samples saved demo status and generates a private
HTML/JSON acceptance report. It does not connect to MT5/Telegram, send orders,
control the demo, change risk policy or consume AI inference usage.

It reports observed market dates, sampled connected minutes, complete two-allocation
trades, active/partial/retired pairs, retained initial signals and recorded decisions.
It validates exact engine/native mappings, duplicate broker tickets, terminal
history confirmation, unknown costs and broker cost totals. Pre-phase trading
results remain separate from Phase 2 results. The phase starts at the existing
signed PENDING_V1 adoption timestamp, not a newly invented report-start date.

The optional watcher refreshes once per minute. Healthy samples require a recent
controller AND reconciliation heartbeat, valid quotes and entries enabled. Missing
hours are not inferred; minutes count only adjacent samples at most 90 seconds apart
in the same session. A sampled date is NOT proof of a full market day's operation.
Sampled equity drawdown misses intraminute moves and is not true maximum drawdown.
Sampling begins when this reporter runs; prior unsampled uptime is unknown.

Complete pair means both allocations CLOSED with verified history and a settled
engine record. One profitable leg, one open leg, cancelled/expired pair or historical
simulator result cannot become a complete demo pair. No profitability threshold is
used to hide operational failure. Missing charges are unknown, not assumed zero.

FAIL flags observed ledger-integrity problems. INSUFFICIENT_OBSERVATIONS means
required evidence is missing, not that the strategy fails. READY_FOR_ACCEPTANCE_REVIEW
means numeric preliminary requirements are met; it does NOT issue PASS or approve
trading. Phase 2.2 still reviews uptime gaps, explanations for missed signals,
actual pending cancellation/expiry and restart/stop evidence before final verdict.
At the fixed target, publish PASS/FAIL/INSUFFICIENT; do not extend automatically.

Historical messages are counted separately, not as live monitoring or proof of a
missed eligible trade. If the beginning of the phase falls outside configured
retention, the report flags source coverage loss instead of recreating expired data.
Redacted/blocked source messages disappear from current counts on next successful
refresh. Heartbeat/account observations contain no message bodies or channel IDs.
The HTML has a generation timestamp; an old page is not current process evidence.
The reports do not import saved Telegram selections into P1/ML training.

## Commands to run NOW

**Leave your existing demo trading terminal running.** Open another VS Code
PowerShell terminal with the existing venv selected/activated. The report was
already generated in this implementation, so open it and then run its watcher:

```powershell
Start-Process ".\data\p2\reports\acceptance\index.html"
python -m trading_app.services.p2_demo_acceptance --watch
```

Keep this REPORT terminal open for continuous observations. The browser reloads
the local page every 60 seconds; it cannot update data if the watcher is stopped.
Ctrl+C in this terminal stops REPORTING ONLY; demo trading continues separately.
No background watcher was left running by the implementation chat.

If you only want a one-time snapshot, this command was already run and is optional:

```powershell
python -m trading_app.services.p2_demo_acceptance
```

A watcher singleton prevents concurrent report commands; stop the watcher first
if you want to run a manual refresh. This lock is separate from the demo locks.
The output prints the verdict, current counts, missing evidence and page path.
The full report lives in data/p2/reports/acceptance/report.json. Safe errors with
file/line diagnostics go to ignored data/p2/logs/.

## Existing trading commands (unchanged)

Only if the DEMO controller is stopped, start it ONCE:

```powershell
python -m trading_app.services.p2_demo_run run --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"
```

Saved PENDING_V1 already enables LIMIT support; no extra activation command now.
Leave the demo terminal open, with PC awake, internet and MT5 connected. The
continuous command has no scheduled one-hour stop. It runs until stopped/faulted.
In another terminal, use these only when needed:

```powershell
# Read-only status: current heartbeat, mode, quote quality and error.
python -m trading_app.services.p2_demo_run status

# Stop trading controller; alternatively Ctrl+C in its DEMO terminal.
python -m trading_app.services.p2_demo_run stop

# Only after a halt requiring recovery, read-only reconciliation, not startup.
python -m trading_app.services.p2_demo_run resume --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"
```

Stopping Python does not cancel broker-held pending orders or close positions.
They retain their broker expiry/SL/TP. Do not delete ledgers/approval files.
Do not run a second controller or standalone Telegram recorder beside the demo.

Other existing reports are optional, separate from the acceptance watcher:

```powershell
python -m trading_app.services.p2_account_report
Start-Process ".\data\p2\reports\account\index.html"

# Daily hypothetical signal-path analysis with read-only price downloads:
python -m trading_app.services.p2_day_report --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"
# Open http://127.0.0.1: 8766/
```

Daily historical simulation is NOT the same as executed account P&L or acceptance.
No VIP channel was configured; its ID, authorized access and actual message format
must be checked when you decide to switch. Current free-channel configuration stays.

## Results actually obtained

21 focused tests passed in 0.833 seconds. They cover pairing, legacy separation,
missing decisions/costs, duplicate/unmapped tickets, retention and redaction,
HTML escaping, sample de-duplication, no invented overnight uptime, phase binding,
bounded concurrent-read retries, real temporary-file build and watcher Ctrl+C.
Execution source files were byte-identical before/after the build integration test.
The full execution suite was not rerun because no execution code was changed.

Real command ran, and saved JSON/HTML were inspected. Result:
INSUFFICIENT_OBSERVATIONS; 1 sampled market date; 0 Phase 2 native attempts and complete
pairs; Phase 2 realized net 0 USD; prior -20.47 USD shown separately; no detected mapping
or cost inconsistency. Two retained live initials both had recorded rejection
reasons (entry distance/stale quote), already diagnosed on 22 September. No new
trade result or profitability claim. A later running-controller sample had stale
quotes and was correctly excluded from healthy observation; no process was stopped.
HTML inspection found no account/order identifiers or raw message bodies.

Next: keep Phase 2 observation running and review actual new pairs/faults; then
final acceptance and P1 findings at the finite target. ML readiness/protocol is
Phase 3 and may later overlap observation, followed by bounded evaluation/shadow/
optional demo(4–6), hosting(7), two-user demo(8) and approved live release(9).
P1 next stays its updated path/geometry/wait supervision work, not the old protocol
lock. Shared handoff records both tracks without reopening sealed outcomes.

Tests already run; optional reproduction:

```powershell
python -m unittest discover -s tests -p "test_p2_demo_acceptance.py" -q
```

Common messages: SOURCE_CHANGING means a concurrent execution write prevented a
consistent snapshot; bounded retry/next refresh is appropriate, not stopping demo.
PHASE_CHANGED_REVIEW_REQUIRED protects the observation record from silently resetting
when policy adoption/settings change. UNKNOWN costs/missing decisions require
investigation; do not treat them as zero or a proven strategy loss. An old generated
timestamp means refresh/watch is not keeping up; the page alone cannot certify uptime.
