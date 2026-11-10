# November 10 — first-group targeting and pending replacement acceptance

## Existing local phases advanced

**8.6c.3c — ordinal message targeting implemented.** `CLOSE THE FIRST GOLD BUYS/SELLS AROUND ENTRY` (also `AT ENTRY`) now has a distinct interpretation. It means the original signal group, not allocation TP1, the latest signal, or the oldest surviving ticket.

The resolver combines causal channel entry order with verified native fill/close chronology. Groups that overlapped remain part of the same sequence even after the first closes. A new sequence begins only after the earlier same-side sequence is proven finished. Later details are aliases of their original OPEN. A skipped first call, deleted/revised reference, unknown chronology or contradictory reply cannot silently promote a different group. Manual positions are not candidates. Missing historical evidence blocks this instruction with a recorded reason; it does not justify guessing.

The target freezes before execution. Existing actual-fill-price-or-better checks, the five-minute publication deadline and native preflight/retry rules are reused. Existing per-account risk settings and lot schedules are unchanged. Demo and real identity modes use the same implementation; no real-money orders were used for testing.

**8.8c / 8.6e–f — separate pending-replacement acceptance implemented.** The opt-in runner publishes a resting pair, replaces it through the normal product receipt/account-worker/native authorization path, verifies the old tickets canceled and two distinct new tickets resting, checks that a reply to the old signal cannot cancel the replacement, then cancels the new pair by its own reference. There is no planned market entry in this scenario. Unexpected fills fail acceptance and exact test-message cleanup is attempted; the runner never hides residual exposure.

## Tests

- **249 native/controller regression tests passed** in 182.018 seconds: ordinal targeting, compound conditional exits, workflow binding, OPEN/EXTRA/detail linking, dependencies, existing trading-fix parity, management retry and pending sequences.
- **7 acceptance-runner/predicate tests passed**: pending ownership, replacement identity, wrong-reference mutation, unexpected fills and break-even evidence predicates. These tests send no broker orders.
- The ordinal fixtures now preserve immutable broker-deal timestamps. The general fixture's previous read-time timestamps were unsuitable for proving historical overlap boundaries; production behavior was not relaxed to match them.
- Retained channel language check: **2,620 unique revisions examined; one ordinal instruction recognized**. Its later explicit reply identified the earlier buy group, while two newer buy groups were kept running. This confirms the wording's intended distinction, not historical execution success.
- No UI layout changed; no new browser-navigation test is claimed.

Private evidence: `data/product_platform/acceptance/ordinal_regression_20261110.log`, `ordinal_language_20261110.json`, and `pending_replacement_actual_20261110.log`. Private channel/account identifiers remain local and uncommitted.

## Actual broker result

Final runtime check at **15:44 Dhaka / 09:44 UTC**: owner Exness, owner IC Markets and customer Exness all **Listening for signals**, shared host SERVING, publisher alive with no reported issue. The final broker exposure check was flat on all three accounts. Evidence is saved in `recovery_20261108/ordinal_handoff_20261110.json` and `ordinal_positions_final_20261110.json` beneath the local acceptance folder.

Run `acceptance_demo_20261110_093925_555858` passed through fresh isolated terminal profiles and the isolated product database. Both original owner workers were stopped for this bounded test; the customer worker continued ordinary processing. The original workers were reconciled and restored afterward, and the customer worker was reloaded to use the tested ordinal implementation.

| Result | Exness | IC Markets |
|---|---|---|
| Lots per allocation selected by existing rule | 0.03 | 0.01 |
| Original pending pair | Two verified orders | Two verified orders |
| Replacement | Original two canceled, two distinct new orders verified | Original two canceled, two distinct new orders verified |
| CANCEL replying to old signal | Replacement untouched | Replacement untouched |
| CANCEL replying to replacement | Both new orders canceled | Both new orders canceled |
| Final exposure | Zero positions, zero pending | Zero positions, zero pending |
| Filled trades / realized test P&L | None / $0 | None / $0 |

IC Markets selected a different lot amount from the previous test because its current equity falls in a different existing sizing tier; the lot rules themselves were not changed. Before/after risk-policy hashes and account lot overrides/revisions match. Both configurations passed `ACCOUNT_RECONCILED_START_SEPARATELY` before restoration. This test does not prove natural pending fills or break-even; it proves replacement, cancellation and reply targeting.

## Panel and commands

Normal operation remains [Accounts](http://127.0.0.1:8000/accounts/) and each account's **Signal history**, with owner controls under [Controllers](http://127.0.0.1:8000/controllers/). An accepted message does not itself prove a broker action; inspect its target/outcome and broker report.

No-order regression command, from the repository in VS Code or PowerShell (`PYTHONPATH` makes source and test fixtures importable):

```powershell
cd 'E:\Work and Projects\NSU\freelancing_projects\trading_app\trade_ai'
$env:PYTHONPATH='src;tests'
.\venv\Scripts\python.exe -m unittest test_p2_ordinal_targets test_p2_workflow_binding test_p2_product_pending_sequences test_demo_pending_replacement_acceptance
```

Expected output: `OK`. This uses simulated brokers and isolated temporary files.

The following operator test **sends demo pending orders** and requires the selected owner accounts flat and their ordinary workers stopped. It uses an isolated PostgreSQL database and fresh terminal profiles; it is not a startup command:

```powershell
.\web\.venv\Scripts\python.exe web/scripts/demo_pair_acceptance.py --run-demo --base-terminal 'E:\Software\MetaTrader5 Apps\MT5 Base\terminal64.exe' --pending-replacement
```

Do not combine this option with `--pending-sequence`, `--full-sequence`, `--test-recovery` or `--setup-only`. Actual acceptance requires verified original cancellation, distinct replacement tickets, correct old/new reply isolation and final zero broker exposure. Full normal startup/status/control commands remain in [product_project_start_commands.md](product_project_start_commands.md).

## Remaining original phases

**Local PC:** after these targeted changes, the listed ordinal implementation gap is covered for the reviewed wording with verifiable source history. Natural pending fills, favorable-price break-even in the full current broker sequence, longer disconnect/uncertain-result recovery (**8.6e–f / 8.8c**), historical incomplete/unknown trade evidence and message-day audit (**8.5e / 2.1–2.2**), and sustained representative capacity/dispatch measurements (**8.6g**) remain. Acceptance can reveal additional bugs; it is not a promise that untested message wording is supported. Historical missing evidence cannot be manufactured by new code.

**Live server — 8.7c–f / 8.8d–e:** selected Windows host/domain, service identity, TLS/private networking, backups/restore, alerts, reboot/logoff and deployed load/recovery testing.

**Payment + email — 8.4d/g / 8.3g:** Whop/crypto production integration and acceptance, billing scheduling and production email delivery after host/domain selection.

Next local work: natural pending-fill/management and favorable-price break-even acceptance, then longer connection-loss recovery. Fix any observed integration failures within the same existing phases. No new `.env` variables or migrations; existing Exness and IC Markets examples remain unchanged. Risk rules and ML are unchanged. MetaApi and native Android remain deferred.
