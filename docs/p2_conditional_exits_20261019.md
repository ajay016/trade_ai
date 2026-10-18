# Exact-range exits and traceable SL corrections — 19 October 2026

This is the next corrective slice of Phase 2.3a–d, not a new research phase.
No real MT5/Telegram connection, orders, controller start/stop, saved-halt reset,
risk/sizing/approval changes or model fits were performed. P1 was not changed.
No .env edits, installation or new dependencies are required; both broker
configuration examples remain intact.

## Implemented behavior

An explicit instruction such as `Close somewhere between 3004-3005` can now bind
to existing owned allocations. The engine uses bid to close BUYs and ask to close
SELLs. If outside the specified band, the event is recorded as `WAITING_PRICE`
with per-target `P2_MANAGEMENT_WAITING_EXIT_RANGE` outcomes. The normal healthy
controller status cycle polls these unsent conditions. It checks the quote again
after native preflight, before persisting the send intent. Broker fills can still
slip: this is a quote trigger, not a guaranteed fill-price limit order.

Waiting does not extend an instruction's existing validity. The deadline remains
the earlier of source publication plus `max_signal_age_seconds`, and actual
receipt plus `max_processing_age_seconds`. No new timeout or risk value was
chosen. Long-lived conditional orders are not implemented by this slice.

Targets are frozen at receipt. An edited/removed command or original signal,
expired deadline, controller restart, or later resolved management instruction
for those allocations cancels the unsent wait. Previously attempted/confirmed
actions use the existing broker journal and are never blindly resent. A halt or
unconfirmed position still blocks execution. Native freshness, ownership,
stop/freeze, approval and risk checks remain in force.

Vague `close around entry` instructions remain blocked: no arbitrary tolerance
was derived from the entry-distance setting. Numeric ranges with reversed bounds
are rejected. This change does not enable hedge/add-on or concurrent entries.

For rejected initial signals, a directly replied SL amendment can now produce a
`CORRECTED_CONTRACT_REVIEW_ONLY` proposal. Only the original explicit SL field is
replaced, then the complete strict signal parser is rerun. Invalid TPs, unknown
wording or remaining invalid geometry still fail. The proposal preserves both
source revisions, original publication time and actual availability time.
It does not create an entry, overwrite the initial message, or extend its age.
Unlinked/basket corrections are not guessed onto rejected entries. Later edits
invalidate derived proposals; source removal scrubs their parsed contract.

## Files and functions

- `p2/demo/exit_conditions.py::bounds/check_quote`: validate exact bands and
  executable-side fresh quotes without inventing a tolerance.
- `p2/demo/workflow_binding.py::bind`: allow explicit numeric range conditions
  through ownership binding; keep ambiguous price/allocation conditions blocked.
- `p2/demo/workflow_execution.py::execute_plan/poll_conditions`: persist and
  revisit only unsent ranges in the original session/deadline; freeze targets,
  supersede old waits and cancel changed source references.
- `p2/demo/management_execution.py::prepare`: apply range checks before and after
  native preflight. Existing NativeBroker is still the only order sender.
- `p2/demo/controller.py::status`: poll conditional exits only while healthy,
  approved and active; operator stop remains effective.
- `p2/signals/corrections.py::propose_stop_correction`: exact-reply, full-envelope
  correction proposal with source provenance and no execution eligibility.
- `p2/signals/workflow.py::apply`: retain rejected contracts for causal proposals,
  invalidate/scrub derivatives, expose `channel-workflow-3` grammar version.
- `services/p2_workflow_replay.py`: show correction proposals alongside sequence
  links and count them separately from valid initial ideas.
- `tests/test_p2_exit_conditions.py`: 21 new invented-message/fake-broker tests.

## Results actually observed

**317 affected tests passed in 41.707 seconds**, including 21 new tests. Covered:
wait then close, immediate in-range close, bid/ask side, price moving outside
during order_check, duplicate delivery, original deadline expiry, restart,
edited command/original signal, superseding HOLD, historical input, vague entry
conditions, heartbeat integration, exact correction replies, invalid remaining
geometry, original-source edits/deletions and reverse historical retrieval order.
The broader suites cover workflow, management, native broker/groups, demo
controller/continuous/acceptance, recovery and unchanged loss-gate behavior.
They used fake brokers; no live/demo broker operation was tested this turn.

Replayed all **780 saved October 12–16 posts**. Existing reviewed expectations
still pass **128/128**. One exact-reply correction proposal was inspected: post
16993 corrects the rejected initial signal 16991 to SL 4163. Its original source
time stays October 16 15:28:01 Dhaka; it is not a fresh tradable signal. The
proposal's availability reflects the October 18 retrieval, not a fabricated
October 16 local receipt. It remains review-only and contributes no extra valid
initial idea or claimed trade. The replay still has 70 initial valid ideas.

These are implementation/known-case checks, not unseen-language accuracy,
profitability evidence, or confirmation that every channel instruction can run.
Full-week ambiguous references and invalid initial contracts remain visible.

## Exact commands

Open the repository in VS Code and select `venv\Scripts\python.exe`. In a
PowerShell terminal at the repository root, the following commands are offline
and were ALREADY RUN; repeating is optional:

```powershell
.\venv\Scripts\python.exe -m unittest discover -s tests -p "test_p2_exit_conditions.py"
.\venv\Scripts\python.exe -m trading_app.services.p2_workflow_replay --input data/p2/reports/week_messages_20261012_16.json --expectations data/p2/reports/week_workflow_expectations_20261018.json
```

To open the generated report yourself (optional):

```powershell
Start-Process ".\data\p2\reports\workflow_replay\index.html"
```

Expect 21 new tests passing; replay messages=780, passed=128, failed=0,
correction_proposals.CORRECTED_CONTRACT_REVIEW_ONLY=1, orders_sent=0.
Source and labels are private ignored local artifacts; missing/expired/hash-changed
input fails rather than silently using an old success. Tests do not require them.
The 317-test aggregate ran outside the sandbox to avoid the previously verified
Windows asynchronous-test sandbox issue. No full-repository suite pass is claimed.

Read-only saved status (optional, NOT run here):

```powershell
.\venv\Scripts\python.exe -m trading_app.services.p2_demo_run status
```

For start, stop and recovery commands see `docs/p2_demo_operator_guide.md`.
Do not treat installing this code as reconciliation of the saved partial fill or
missing stop. No automatic start/restart was scheduled or performed. An inactive
chat does not monitor or poll these conditions.

## Plan status and next implementation

| Phase/subphase | Status after this slice |
|---|---|
| 1.1–1.2 pending orders | Previously implemented; unchanged |
| 2.3a–b interpretation/linkage | Expanded; exact correction proposals implemented; corrected entry execution and ambiguous references remain |
| 2.3c–d management/runner | Exact-range conditional execution added and fake-tested; long-lived/vague conditions and actual protection recovery remain |
| 2.3e–f group limits/acceptance | Existing single-pair policy and offline checks remain; simultaneous hedge/add-on execution disabled |
| 2.1–2.2 monitoring/reporting | Tools implemented; actual dynamic-demo operational acceptance remains |
| 3.1–3.2 chronology/data | Previously implemented acquisition/assembly; no data-coverage or research status refresh this turn |
| 4.1–4.2 ML comparison | Prior bounded experiment completed without a deployable edge; unchanged |
| 5.1–5.2 ML recommendations/shadow | Not activated |
| 6.1–6.2 ML demo | Pending evidence/approval |
| 7.1–7.2 Linux/MT5 hosting | Pending operational acceptance |
| 8.1–8.3 multi-user isolation/accounting/tests | Pending |
| 9.1–9.2 live release/deployment | Not approved/started |

Next remains within Phase 2.3: connect uniquely corrected contracts to the normal
entry checks and durable ownership path without resetting age or duplicating
entries, and finish conditional-exit tolerance/lifetime semantics. Separately reconcile
the actual saved partial-fill/protection discrepancy before operational restart.
Then perform full-sequence execution acceptance; ML cannot replace those checks.
