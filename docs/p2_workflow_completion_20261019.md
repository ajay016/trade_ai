# P2 concurrent channel workflow — 19 October 2026

**Phases 2.3e–2.3f implementation and offline checks are complete for the supported
workflow. Account activation is still pending owner approval of two concurrent
groups. Trading has NOT been started; the original saved halt remains.**

Do not confuse this with operational acceptance or a guarantee that every channel
message is understood. The prior single-pair milestone is superseded. Once the
policy below is adopted and current recovery passes, the next step is observed
demo operation (2.1–2.2), not another preliminary implementation phase.

## What now works

- Independent market or LIMIT signals may have separate concurrent trade groups.
  An opposite independent signal does not automatically close the earlier group.
- A reviewed explicit hedge/add-on context followed within five minutes by a
  complete fresh signal can open a separate, linked child. Reply references take
  precedence. Without a reply, there must be exactly one eligible owned parent.
  A hedge uses the opposite side; an add-on uses the same side. The parent stays
  open. Incomplete announcements do not invent an entry, SL, targets or size.
- Reply-linked TP1/TP2 closes, SL/TP changes, numeric conditional exits and HOLD
  remain directed at their intended allocations, including older groups. Explicit
  side/basket instructions can target multiple eligible owned allocations.
- A confirmed TP1 close can protect that group's runner at its own entry. A broker
  stop/freeze restriction can defer that modification without repeating the close
  or removing the existing stop. Better existing stops are retained.
- Both child allocations and their lineage are reserved durably before submission.
  Existing monetary risk is counted across the account, including opposite sides;
  a hedge is never credited as zero risk. Capacity/risk rejection does not stop
  management of existing groups. Unknown fills remain reserved and never resend.
- Activation now has a read-only proposal and a separate explicit adoption command.
  It checks the exact account/settings, flat broker reconciliation and current
  acceptance results. Original journals are preserved. Reconciled reservations
  go into a new generation, then the signed policy is published last. Interrupted
  publication cannot enable a partially migrated ledger. Repeated adoption is
  idempotent and cannot overwrite active reservations.

The opt-in policy follows explicit complete provider contracts; it does not use
the isolated earlier scenario experiment's losing-hedge/winning-add-on P/L gate.
Legacy reservation tests retain that older rule. No learned prediction selects
these entries. One linked child per original is allowed; recursive or repeated
children are blocked. Ordinary independent signals still use available capacity.

## Proposed account configuration — not applied by this implementation

| Setting | Proposed / preserved value |
|---|---|
| Maximum simultaneous signal groups, including pending groups | **2**, requires explicit adoption |
| Allocations per group | 2: TP1 and TP2 |
| Lot size per allocation | Existing **0.01** |
| Maximum simultaneously open allocations | 4, therefore at most 0.04 lot if all four fill |
| Total gross reserved risk | Existing **USD50 across all groups**, not USD50 per group |
| Linked hedge/add-on entries | Explicit complete contract, unique owned original parent, one child per original |
| Publication-age bound | Existing 300 seconds |
| Processing-age bound | Existing 10 seconds from actual local receipt; not a 10-second Telegram publication limit |
| Pending orders / channel management | Existing signed policies already present |

Other settings, approvals, sizing, risk limits, stop-cap policy, runtime data and
P1 work are unchanged. `.env.example` needs no new keys; both broker blocks remain.
`DOUBLE LOTSIZE` does not bypass approved sizing. Raising the group count does not
raise the USD50 aggregate cap: a second signal may still be rejected for risk.

## Tests and real inspection actually run

1. **408 affected regression tests passed** in 80.847 seconds. Engine/controller,
   native evidence, reservations, pending execution, management, parsing/linkage,
   continuous operation, recovery and activation were covered using fake brokers.
2. Final linked-entry suite: **14 tests passed** in 11.406 seconds. This includes
   parent + hedge, older TP1 close, isolated SL protection, TP2 amendment, restart,
   duplicate, both groups closing, and capacity reuse; ambiguous/recursive/stale
   references and lost acknowledgements are covered.
3. Final activation suite: **9 tests passed** in 2.204 seconds, including preserved
   original ledgers, no halt clearing, interrupted publication, idempotency, wrong
   digest, open/unknown exposure and missing/stale acceptance.
4. Fixed acceptance matrix: **86/86 passed**. Two checks explicitly verify
   unsupported conditions remain blocked. Network and native Telegram/MT5 imports
   are forbidden in that worker. Report:
   `data/p2/reports/workflow_acceptance/index.html`.
5. The entire saved October12–16 sequence: **780 messages**, **128/128 reviewed
   expectations passed**, **652 unlabelled**. Every message has a saved fake
   execution disposition. No controller halt or duplicate side effect occurred.
   Report: `data/p2/reports/workflow_week_acceptance/index.html`.
6. Real bounded read-only MT5 preparation passed at **12:55:29 UTC /18:55:29 Dhaka**:
   balance/equity **USD438.55**, zero positions, zero pending orders, 20 tracked
   attempts. Four historical partial pairs were retired **in temporary copies**.
   Original journals were verified unchanged; original halt retained; zero orders.
   The sandboxed attempt timed out; the outside-sandbox read-only retry succeeded.
7. Current acceptance/source fingerprints and existing pending/management policies
   were checked. No concurrency policy has yet been saved. `git diff --check`
   passed for the implementation files.

These suites overlap; do not add their counts. No whole-repository/P1 pass is
claimed. Broad log: `data/p2/workflow_completion_tests_20261019.log`.

### What the full-week check does and does not prove

It uses actual retained message wording/order but **invented immediate receipts
and entry-midpoint quotes**, carried between entries, through a fake broker.
It does not reconstruct intramessage market paths or fabricate original receipts.
It produced four fake entry calls (two pairs) and two fake management calls;
54 entry decisions hit the unchanged gross-risk cap, and 103 management decisions
were partial/blocked. Those are plumbing-test dispositions, **not historical
eligibility, win rate, missed-profit or strategy results**. Other matrix sequences
separately exercise successful hedge/add-on and overlapping management lifecycles.
All 652 unlabelled messages have recorded decisions but no human accuracy verdict.

Conclusion: the supported concurrent workflow passes these engineering checks.
This is useful because it replaces the former single-pair restriction with tested
group ownership and execution. Actual broker behavior, language coverage beyond
reviewed phrases and operational reliability still require the demo observation.

## Limits that remain

- No guarantee of understanding every wording or selecting a target from ambiguous
  prose. Unknown clauses, missing allocations, invalid/cross-channel references,
  incomplete contracts and recursive entries remain visible rejections.
- No guessed tolerance for “around entry”; waiting conditions expire at the
  existing instruction deadline and are not resumed after restart.
- Linked corrected-entry contracts still require separate review; ordinary fresh
  exact-reply stop corrections retain existing support.
- Revisions/backfill never become fresh orders. There is no automatic retry after
  an uncertain external side effect. Current `resume` requires flat reconciliation.
- No ML prediction, real-money execution, hosting, multi-user deployment or new
  profitability conclusion was introduced. Tests are not strategy evidence.

## Important files/functions

Paths beginning `demo/` or `signals/` are under `src/trading_app/p2/`.

| File/function | Purpose |
|---|---|
| `signals/workflow.py::entry_marker/entry_mode` | Bounded, unconsumed hedge/add-on context; never fills missing contract fields. |
| `demo/linked_entries.py::resolve` | Matches live context to an exact-reply or uniquely owned original parent. |
| `demo/controller.py::execute_entry/status` | Passes validated lineage to entry execution; exposes linked policy status. |
| `demo/engine.py::execute` | Persists lineage in the signal and both allocation requests before sends. |
| `demo/native_groups.py::lineage/preview/admit` | Verifies child role/parent and reserves aggregate risk through the sole native path. |
| `demo/group_reservations.py::reserve` | One explicit child per original, direction checks, no recursive expansion or hedge risk discount. |
| `demo/concurrency.py::configure` | Revalidates signed policy and selects the migrated reservation generation. |
| `demo/workflow_activation.py::prepare/adopt/acceptance_ready` | Read-only proposal, exact approval, preserved journals, publish-last migration and current test gate. |
| `demo/corrected_entries.py` | Prevents a corrected add-on from bypassing linked-entry review. |
| `src/trading_app/services/p2_demo_workflow.py` | Bounded prepare/adopt/status CLI; no trading start or order capability. |
| `demo/acceptance_matrix.py` | Fixed 86-case acceptance contract and explicit remaining limitations. |
| `src/trading_app/services/p2_workflow_week_acceptance.py` | All retained-week messages through isolated fake execution, per-message decisions and duplicate checks. |
| `tests/test_p2_linked_entries.py` | 14 native-shaped linked-entry/lifecycle scenarios. |
| `tests/test_p2_workflow_activation.py` | 9 activation/migration/evidence tests. |
| `tests/test_p2_acceptance_matrix.py` | Updated versioned report contract checks. |

## Commands and next step

Use [p2_demo_operator_guide.md](p2_demo_operator_guide.md) for the complete concise
start/status/stop/restart instructions. Open the repo in VS Code, select
`venv\Scripts\python.exe`, and activate the existing environment. No install or
`.env` changes are required. Tests, proposal generation and broker inspection
above have already run; the owner need not repeat them now.

Optional test reruns (no actual orders):

```powershell
.\venv\Scripts\Activate.ps1
python -m unittest discover -s tests -p "test_p2_linked_entries.py"
python -m unittest discover -s tests -p "test_p2_workflow_activation.py"
python -m trading_app.services.p2_workflow_acceptance
python -m trading_app.services.p2_workflow_week_acceptance --input data/p2/reports/week_messages_20261012_16.json --expectations data/p2/reports/week_workflow_expectations_entry_exit_20261019.json
```

Expect 14 tests OK, 9 tests OK, `OFFLINE_ACCEPTANCE_PASSED` and
`WEEK_SEQUENCE_CHECK_PASSED`. The last command needs the retained private input;
once retention expires it fails instead of silently using an old pass. When
running in the constrained test sandbox, TEMP/TMP used the existing ignored
`data/p2/test_temp`; ordinary VS Code does not need that workaround.

## Phase/subphase status

| Phase | Current status |
|---|---|
| 1.1–1.2 | Pending-order policy/lifecycle already implemented; concurrent pending regression checks pass. |
| 2.3a | Reviewed interpretation implemented; unknown language remains rejected. |
| 2.3b–2.3d | Owned trade/allocation binding, guarded management, TP1/runner lifecycle implemented and tested across groups. |
| **2.3e** | **Concurrent and explicit linked entry implementation complete; activation awaits the owner's group-count approval.** |
| **2.3f** | **Supported-workflow offline acceptance complete: 86 fixed checks plus full 780-message sequence check. Not operational acceptance.** |
| **2.1–2.2** | **Next: adopt approved policy, reconcile, owner starts one continuous demo controller; observe/report real actions and outcomes.** |
| 3.1–3.2 | Existing causal dataset/readiness groundwork; remaining exit-decision dataset quality and frozen experiment contract. |
| 4.1–4.2 | Prior bounded ML experiment had no deployable edge; new model promotion is not approved by this work. |
| 5.1–5.2, 6.1–6.2 | Evidence-dependent recommendation/shadow and optional approved ML demo remain. |
| 7.1–7.2 | Hosting/MT5-worker deployment remains; can follow phase2 acceptance without waiting for ML. |
| 8.1–8.3 | Multi-user/account isolation, private accounting and controlled execution remain. |
| 9.1–9.2 | Real-money readiness/release remains separately gated and unapproved. |

This implementation and the next operational step are both in the recorded plan.
P1's latest state and next step are preserved in the shared handoff; no P1 work,
sealed-outcome inspection or training was performed here.
