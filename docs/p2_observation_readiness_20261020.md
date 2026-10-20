# Phase 2.1–2.2: report first-signal waiting accurately

The owner-started controller was observed with a fresh October 20 heartbeat,
`signal-risk-5`, Telegram connected, quote quality OK, no error, and zero open
positions/pending orders in its saved status. This was a saved-status inspection,
not a separate MT5 inquiry. No trading was started, stopped, or modified here.

## Problem and implementation

The operational acceptance reporter still required `orders_enabled: true` for
every healthy observation. Since the first-signal fix, the controller can wait
with this field false, validate the next eligible receipt, and execute that same
receipt. The old reporter incorrectly labelled this current waiting state unhealthy.

- `p2/demo/acceptance.py::inline_validation_ready` identifies only the known
  version-5 waiting path, requiring fresh heartbeat/reconciliation/Telegram,
  approval, reconciled reservations, good quotes, no error and no stop request.
  `healthy_sample` counts that observed waiting time without claiming an order.
- `p2/demo/health_timeline.py::observe` publishes
  `READY_FOR_SIGNAL_VALIDATION`, distinct from enabled-order `READY`.
- `services/p2_demo_acceptance.py` displays both readiness and the unchanged
  `orders_enabled` value. A status from a different settings digest cannot count
  as a healthy observation for this configuration.
- Acceptance and health tests cover old versions, stale/malformed timestamps,
  connection loss, stop/risk blockers, transition to enabled orders, mismatched
  settings and byte-for-byte preservation of execution files.

No controller/execution change, .env change, sizing change or risk change.
Both existing ICMarkets/Exness configuration blocks remain intact.

## Actual saved evidence

Before the fix the report incorrectly listed
`CONTROLLER_NOT_CURRENTLY_VERIFIED_HEALTHY`. After the fix, at
2026-10-20 07:23:12 UTC / 13:23:12 Dhaka:

- `controller_healthy_now: true`
- `controller_inline_validation_ready: true`
- `controller_orders_enabled: false`
- one sampled market date, **not one completed test day**
- overall acceptance remains `FAIL`, with `DECISION_SETTINGS_MISMATCH`

The report's phase start is still September 30. Its five completed pairs and
$28.41 phase / -$27.31 legacy results are older saved-ledger aggregates, **not
today's trades or results of the October 19 release**. Old missing decisions,
partial pairs and source-retention gaps remain visible. This change neither
resets that evidence nor converts it into acceptance of the new workflow.

## Commands

In VS Code select the existing `venv\Scripts\python.exe`, then:

```powershell
.\venv\Scripts\Activate.ps1
python -m trading_app.services.p2_demo_run status
python -m trading_app.services.p2_demo_acceptance
Start-Process ".\data\p2\reports\acceptance_dynamic\index.html"
```

These saved-file commands send no orders. Status and a one-shot report refresh
were already run in this implementation; no need to repeat unless you want newer
evidence. To collect continuing observation samples, run in a separate terminal:

```powershell
python -m trading_app.services.p2_demo_acceptance --watch
```

This refreshes once a minute. Ctrl+C stops the reporter only. It does not start,
stop, restart or manage trading. An open HTML page alone does not run the reporter.
The watcher was **not** left running by this implementation.

Keep the already-running trading controller. Do not start a second controller,
rerun configuration or call resume while it runs. For a later start/stop/recovery,
use [p2_demo_operator_guide.md](p2_demo_operator_guide.md).

Optional focused test reruns:

```powershell
python -m unittest discover -s tests -p "test_p2_demo_acceptance.py"
python -m unittest discover -s tests -p "test_p2_health_timeline.py"
```

Expected: tests report OK. A stale heartbeat is not proof of current operation;
unknown/older controller versions do not receive inline-readiness credit.
An overall acceptance FAIL is distinct from current controller readiness: inspect
the issues and observation-window dates before interpreting it as a current fault.

## Plan position and limits

This is Phase **2.1–2.2 monitoring/reporting**, following completed supported-workflow
implementation **2.3a–f**. It does not finish operational acceptance.
Next: observe actual signals and reconcile their decisions, fills and management
actions during the agreed 10 active trading days. Before certifying that new
trial, separate its release/settings window from the legacy September window;
preserve and review earlier faults instead of deleting them.

Phase 3 dataset quality work and any bounded Phase 4 follow-up remain separate;
the earlier ML run found no deployable edge. Phases 5–6 depend on a qualified
model. Phase 7 hosting/API evaluation follows the demo review, Phase 8 is
multi-user isolation/accounting, and Phase 9 is a separate real-money decision.
No ML, broker switch, deployment or real-money release occurred here.

## Tests actually run

- 41/41 focused acceptance/health tests passed in 1.318 seconds.
- 119/119 fixed fake-broker workflow checks passed.
- Retained October12–16 sequence: 780 messages; 128/128 reviewed expectations
  passed, 652 unlabelled, zero halt rows, four fake entries/two fake management calls.
- Refreshed and inspected the actual acceptance JSON and HTML. Current status
  heartbeat advanced between checks. No orders sent by these commands.
- `git diff --check` passed for the changed implementation and tests.

The fixed/week suites were rerun because their release evidence is bound to the
P2 source fingerprint. No need to repeat them before normal operation. They use
fake broker responses and invented quotes, not actual trading outcomes.
