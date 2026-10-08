# P2 message rejection repair — 8 October 2026

The running controller received complete VIP signals but rejected four because
the disclaimer lacked a final period. Two other fresh signals arrived first as
EDIT updates and were skipped. This was a software defect, not evidence that
the signals failed risk checks or that the trading strategy failed.

## What changed

- `src/trading_app/p2/signals/parser.py`: version1.4.2 accepts exactly the known
  disclaimer with or without its final period, also before known double-size
  suffixes. It still validates complete trade fields and rejects unknown clauses.
- `src/trading_app/p2/demo/delivery.py`: `live_snapshot` validates delivery
  chronology; `delivery_blocker` admits only the first saved EDIT snapshot of a
  newly published message during the current session. No prior version may exist.
  It preserves the original kind, publication, edit and receipt timestamps.
- `coordinator.py`, `engine.py`, `controller.py` in that same directory: share the
  delivery rule for rehearsal and execution. Original publication age, actual
  receipt age, source conflicts, risk, account checks and durable message-key
  idempotence remain. The first rehearsal still cannot send an order.
- `workflow_execution.py` and `workflow_binding.py`: supported management
  instructions can follow the same first-edit route, using context available at
  the edit time. This includes a supported TP1 close followed by runner protection.
  Later edits of previously received instructions are not automatically executed.
- `controller.py::record_decision/status`: persisted decisions retain exact parse
  reasons; status includes per-run message outcome counts, last message decision
  and controller/parser versions. Counts include rejected messages, not just
  signals that reached the risk evaluator.
- `src/trading_app/services/p2_account_report.py::render`: shows those counters,
  latest decision and version, with HTML escaping.

No LLM was added. This repairs the confirmed failures; it does not claim arbitrary
language understanding. No API, dependency, .env, risk or sizing changes are needed.
Both broker configuration examples are unchanged. P1 is untouched.

## What was verified

261 focused offline tests passed across parser, demo engine/controller/rehearsal,
fake native/pending execution, management execution, workflow binding/execution,
account report, controlled scenarios and acceptance sequences/matrix. Added
coverage includes footer punctuation and suffixes, unknown clauses, first-edit
rehearsal and entry, stale/pre-session/backfill edits, duplicate edits, TP1 close
and runner protection, changed management revisions and visible escaped errors.

Initial test failures were an obsolete blanket-edit rejection expectation and a
stale fake quote in the new management test. Both were corrected. A broad P2
discovery invocation was interrupted before results; no whole-project/full-P2
pass is claimed. One intermediate suite invocation named a nonexistent pending
test module; the final run used `test_p2_pending_native` and passed.

Six actual retained October8 live initial signal snapshots (four NEW, two EDIT)
were replayed through parsing and delivery checks using their original receipt
chronology. All six passed those checks. Private result:
`data/p2/reports/parser_fix_replay_20261008.json`.

This was not an execution replay: risk acceptance, fill prices and hypothetical
profits were not established. Missed historical signals are not sent as orders.
No real broker connection, start, stop, recovery, close or submission was performed
during this fix. Earlier read-only history inspection is documented separately.

## Activate it yourself

Open the project in VS Code with `venv\Scripts\python.exe` selected. In the existing
trading terminal press **Ctrl+C once**, then wait for the PowerShell prompt.
Stopping the controller leaves MT5 positions and pending orders in place.

In Terminal A, with the approved Exness demo connected and Algo Trading on:

```powershell
.\venv\Scripts\Activate.ps1
python -m trading_app.services.p2_demo_run run --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"
```

Run only one controller. Omit `--seconds` for continuous operation. Do not repeat
policy adoption or delete halt/ledger files. In a second activated terminal:

```powershell
python -m trading_app.services.p2_demo_run status
```

Expected updated-code fields: `controller_version: message-delivery-2` and
`parser_version: gold-explicit-1.4.2`. Check heartbeat age and `last_error` too.
Existing limits can still reject trades; the new `reasons` and
`last_message_decision` fields explain outcomes. Counters refer to this run.
If a saved halt blocks startup, follow the read-only reconciliation procedure in
`docs/p2_demo_operator_guide.md`. A successful resume does not itself start trading.

Report, if a separate refresh is needed:

```powershell
python -m trading_app.services.p2_account_report
Start-Process ".\data\p2\reports\account\index.html"
```

The running controller also refreshes the saved report. Refresh the browser to
view its latest generated contents. The page is a snapshot, not proof of health.

Optional focused regression checks (fake broker, no real orders):

```powershell
python -m unittest discover -s tests -p "test_p2_parser.py"
python -m unittest discover -s tests -p "test_p2_demo_controller.py"
python -m unittest discover -s tests -p "test_p2_management_execution.py"
python -m unittest discover -s tests -p "test_p2_account_report.py"
```

Expected: `OK`. These verify software behavior, not profitability. The final
261-test run also included `test_p2_demo`, `test_p2_demo_shadow`,
`test_p2_workflow_execution`, `test_p2_workflow_binding`, `test_p2_native_broker`,
`test_p2_pending_native`, `test_p2_controlled_scenarios`,
`test_p2_acceptance_sequences` and `test_p2_acceptance_matrix`.

## Plan placement and next step

This repairs Phase2.3a/b/c message interpretation and guarded execution integration,
and Phase2.1/2.2 operational reporting. Code and offline tests are complete for this
repair. Operational acceptance still needs observed fresh-message decisions and
broker-confirmed results after restart. No LLM/ML phase was completed by this fix;
the existing prospective dataset and bounded ML plan remains unchanged.
