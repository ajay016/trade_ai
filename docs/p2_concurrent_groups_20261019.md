# Independent concurrent trade groups — 19 October 2026

**NOT READY FOR THE OWNER'S FULL INTENDED DEMO WORKFLOW. Keep the controller stopped.**

This is a working execution slice of Phase 2.3e, integrating existing 2.3b–d
management. It is not another reporting-only change. Under an injected validated
concurrency policy, the real controller/native adapter can now keep independent
signal groups open concurrently and direct management to the appropriate group.
Actual MT5 orders were NOT used; all execution tests used fake broker effects.

## Implemented behavior

- A second independent market signal can open its two allocations while the first
  group remains open. An opposite independent signal does not invoke replacement.
- Two independent LIMIT groups can coexist without canceling the first group.
  Each group's expiry, fill evidence, allocation identities and reservations remain
  separate. Both groups can fill and reconcile as independently owned positions.
- Explicit replies can close TP1/TP2 or change SL/TP for an older or newer group.
  Early TP1 closure protects that group's runner without altering the other group.
  Explicit buy-basket instructions can close both buy groups; ambiguous unscoped
  instructions do not guess which group to manage.
- Capacity is reserved across the account. The existing monetary risk cap remains
  the gross budget across groups, not a fresh budget for every signal. Existing
  margin limits remain. Native evidence must verify all exposure before per-group
  geometry checks can ignore other groups; reservation checks still include them.
- Normal group-count/risk rejection occurs before new send intents and does not
  halt management of existing groups. Closed groups release their slots; historical
  identities remain. Uncertain fills, foreign exposure and partial groups block
  additional exposure. Lost acknowledgements are never resent after restart.

## Activation boundary and outstanding work

The default remains one group. No existing settings, approval, journal or halt was
changed. A new loader supports account/settings-bound signed
`INDEPENDENT_GROUPS_V1` policy with a declared group count and the unchanged gross
risk cap; it revalidates before native sends. No adoption/migration command is
provided yet: existing group-journal bindings cannot be silently rewritten.
Do not hand-edit or manufacture `concurrency_approval.json` or delete journals.

The tested two-group cap is an invented fixture policy, not a changed owner setting.
Plain `p2_demo_run run` has NOT been enabled for concurrency on the owner's account.
Existing single-group journals remain compatible when that new policy is absent.

Explicit HEDGE/ADD instructions still need parent-group lineage and execution
integration; they are not automatically converted into independent entries.
Full saved-week overlapping execution acceptance is still outstanding. Undefined
around-entry tolerance, incomplete contracts and ambiguous references remain
blocked. No ML, hosting, multi-user or live-money capability was added.

## Files/functions changed

- `demo/engine.py::execute`: chooses concurrent independent admission instead of
  replacing/canceling another group; prechecks capacity/risk before durable send
  intent, and validates remaining active states and policy.
- `demo/native_groups.py::project/preview/store`: native account-wide ownership
  verification, per-group geometry projection, no-write admission preview and
  policy-bound group limits. Final native admission still reserves both legs.
- `demo/group_reservations.py`: independent groups under an explicit binding;
  preview without persisting a reservation, and gross risk/margin enforcement.
- `demo/native_broker.py::check/authorized`: final concurrent ownership checks and
  policy revalidation on the existing sole native send path.
- `demo/concurrency.py::configure`: signed-policy loader; absent policy preserves
  default operation. It does not create or approve a policy.
- `services/p2_demo_run.py`: loads an existing valid policy during connection.
- `demo/recovery_inspection.py`: loads the copied policy during isolated checks.
- `demo/controller.py`: status exposes `max_active_groups` and `concurrency_policy`.
- `tests/test_p2_concurrent_groups.py`: 18 fake-native/controller tests.

Paths above beginning `demo/` are relative to `src/trading_app/p2/`;
`services/` is relative to `src/trading_app/`.

## Tests actually run and conclusion

345 affected tests passed in 66.581 seconds: engine, controller, native broker,
group reservations, pending execution, management, workflow binding/execution,
entry exits, corrections, continuous operation, recovery and replacement. Fake
brokers ran outside the Windows sandbox with a 150-second bound.
After three additional concurrency tests, the complete new suite passed
**18 tests in 12.533 seconds**. These overlap the broad run; do not add the totals.
Local broad-run log: `data/p2/concurrent_groups_tests_20261019.log`.

The tests exposed and fixed an integration issue: after reserving both legs, the
final ownership check must include the prepared second leg even before it appears
in the engine's submitted-leg list. Otherwise a valid first send would be rejected
as unknown exposure. The preview now avoids normal capacity rejection becoming a
persisted execution fault. Broker calculations, rather than a constant-loss fake,
are exercised in the gross-risk rejection test.

Conclusion: independent concurrent execution and targeted management work in these
fake-broker sequences. This does not establish actual concurrent broker execution,
whole-channel comprehension, profitability or the complete requested workflow.
No whole-repository test pass or new historical P/L calculation is claimed.

## Commands

Open the repository in VS Code and select `venv\Scripts\python.exe`.
No install or .env edits; ICMarkets and commented Exness example blocks unchanged.

```powershell
.\venv\Scripts\Activate.ps1

# ALREADY RUN: optional repeat, fake brokers only; expect 18 tests OK.
python -m unittest discover -s tests -p "test_p2_concurrent_groups.py"

# Optional saved status: does not connect or start trading.
python -m trading_app.services.p2_demo_run status
```

No trading start, resume, halt clearing, connection to MT5/Telegram or policy
adoption was performed. You do not need to rerun tests now. Complete operator
commands remain in [p2_demo_operator_guide.md](p2_demo_operator_guide.md); they do
not activate this unfinished full workflow. Test-only Windows scratch directories
can use the existing ignored `data/p2/test_temp` as TEMP/TMP in that terminal.

## Phase status and next implementation

| Phase/subphase | Done / left |
|---|---|
| 1.1–1.2 | Existing pending lifecycle implemented; concurrent pending groups now fake-tested. |
| 2.3a | Existing reviewed interpretation; hedge/add-on interpretation-to-entry integration remains. |
| 2.3b–d | Existing management now tested across two independent groups; hedge/add-on linkage remains. |
| **2.3e** | **This turn: independent concurrent market/pending groups implemented behind a signed-policy boundary. Hedge/add-on lineage and safe adoption/migration remain.** |
| 2.3f | Existing single-pair acceptance does not complete intended overlapping-week acceptance; still outstanding. |
| 2.1–2.2 | Observed operational acceptance follows readiness and explicit restart authorization. |
| 3.1–3.2; 4.1–4.2 | Prior data groundwork/bounded ML experiment unchanged; no new fits or deployable edge. |
| 5.1–5.2; 6.1–6.2 | ML shadow/recommendation and optional ML demo pending evidence/approval. |
| 7.1–7.2; 8.1–8.3; 9.1–9.2 | Hosting, multi-user and real-money stages remain pending. |

**Next implementation: finish 2.3e explicit hedge/add-on parent linkage and entry
execution, with safe signed-policy adoption/migration for existing journals.** Then
2.3f full intended-workflow acceptance. Only after those pass and the approved
settings permit concurrency can we announce READY FOR YOUR INTENDED DEMO WORKFLOW.
No new numerical risk/size limit was chosen; any necessary policy approval must be
presented as a concrete change. P1 and all unrelated dirty work are preserved.
