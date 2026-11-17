# Entry-stop recovery repair — November 17, 2026

Existing phases 8.6e–f / 8.8c. Owner approved closing the affected position when a valid move-to-entry instruction cannot protect it because the executable price has reached or crossed entry adversely. This is an explicit exit-rule change; equity/lot rules remain unchanged.

## Work order

1. Persist native preflight rejection details; retry known-unsent temporary failures within the original deadline.
2. For newly accepted move-to-entry instructions, choose SL amendment while favorable or a position-specific market close when crossed. Recheck quote, ownership and permissions before sending. Never resend uncertain execution.
3. Test BUY/SELL, per-allocation fills, expiry, changed quotes, rejection, lost responses and duplicate delivery using fake brokers through the shared demo/real execution code.
4. Update handoff/commands and load tested code using the managed service reload, preserving existing positions and skipping historical instructions.

No real-money test orders, missed-signal replay, ML changes, or risk-setting changes. Live-market execution is distinct from simulated acceptance.

## Implemented behavior

- New channel move-to-entry instructions carry a durable policy marker. Previously saved instructions are not upgraded into market-close authority.
- BUY uses fresh Bid; SELL uses fresh Ask. Equality or adverse crossing of the actual allocation fill chooses a market close of that exact position. A favorable price chooses the original SL-to-entry amendment, retaining TP.
- Recheck the quote after native preflight and again after durable intent storage. Rebuild a known-unsent decision if the market crosses back; preserve ticket, account, volume and expiry checks.
- An already protected position is left broker-managed. A freeze/minimum-distance restriction before crossing waits; a generic rejection alone never authorizes closure.
- Native preflight retcode/comment (or missing-response/error-class evidence) is retained. Temporary explicit failures receive paced retries under the original deadline. Missing or uncertain **send** results are reconciled, never blindly repeated.
- A freshly confirmed TP1 close may apply the same runner fallback. Historical TP1 closures cannot authorize a new market close after restart. An explicit pending favorable-price exit takes precedence over the automatic fallback.
- Read-only previews remain read-only. Customer Signal history labels confirmed fallback closes plainly and explains rejected checks without exposing native diagnostic text.
- No new environment variables or migrations. Lot thresholds, equity/SL budget settings and conditional lot preferences are unchanged. The crossed-entry exit is the new rule explicitly approved in this conversation.

## Verification and commands

Use the existing virtual environments from the project root. Native regression tests inject MT5 interfaces and use temporary account workspaces; no broker terminal is connected by these tests. Windows asyncio tests require local loopback socket access.

```powershell
.\venv\Scripts\python.exe -m unittest discover -s tests -p "test_p2_management*.py" -q
.\venv\Scripts\python.exe -m unittest discover -s tests -p test_p2_entry_stop_recovery.py -q
.\venv\Scripts\python.exe -m unittest discover -s tests -p test_p2_entry_exits.py -q
.\venv\Scripts\python.exe -m unittest discover -s tests -p test_p2_workflow_execution.py -q
.\venv\Scripts\python.exe -m unittest discover -s tests -p test_p2_account_controller.py -q
.\venv\Scripts\python.exe -m unittest discover -s tests -p test_p2_partial_manual.py -q
.\venv\Scripts\python.exe -m unittest discover -s tests -p test_p2_account_messages.py -q
.\web\.venv\Scripts\python.exe web/scripts/test_product.py portal.test_activity_copy --keepdb
```

The new targeted suite covers both product demo and real-mode adapters using fake brokers, BUY/SELL executable sides, per-allocation fills, exact-entry equality, price changes during preflight/durable storage, known rejections, lost replies, duplicate receipts, expiry, source supersession, old instructions, runner behavior and preview non-mutation. The broader suites cover existing signal sequences, ownership, partial reductions and recovery.

## Operator navigation

After loading this repair, use **Accounts → Signal history**. A confirmed fallback is labelled **Trade closed at market because price crossed the requested entry stop**. It does not promise an entry-price fill or zero loss. Historical rows are not rewritten to claim this behavior occurred before deployment.

Owners load worker changes through **Operations → Reload trading services**, then check each activated account returns to **Listening for signals**. No Windows reboot is required. Equivalent operator command:

```powershell
.\web\.venv\Scripts\python.exe web/manage.py product_managed_host --host HOST_UUID --owner platformowner --reload-services --confirm-interruption
```

The reload itself sends no close/amendment/test order. Existing positions retain their broker-side protection. New eligible channel messages remain subject to normal account permissions. The old 3859.578 trade is not automatically closed by replaying its expired message.

**Local PC — 8.6e–f / 8.8c:** implementation and isolated regression; live loading and final status are recorded below. **Live server:** deployment acceptance remains separate. **Payment + email:** unchanged. No new phase was introduced.

## Test results

225 distinct selected tests passed after corrections: 214 management/entry-stop/entry-exit/workflow/product-controller/partial-reduction cases, six account-message cases and five portal-copy/template cases. The broad run initially reported213/214 because an existing fault-injection mock did not accept the new explicit preview-versus-send keyword; the mock was updated and all19 account-controller cases passed on rerun. The final entry-stop plus account-message run passed29/29. This does not claim a single uninterrupted225-case execution.

Initial async stream attempts stalled in the Windows sandbox while Python constructed its loopback socket, before test execution. A saved traceback identified `socket._fallback_socketpair`; the isolated suite was rerun with loopback access. Trading workers were not stopped for these tests. No test used real-money orders.

The service reload was requested at approximately15:01 UTC. The first check found both accounts waiting for the old worker leases to expire, which is not yet proof of readiness. Policy comparison passed: settings/manifest digests, lot overrides/revision, conditional-lot toggle and approval values unchanged. Final readiness follows below.

## Loaded and verified — 21:03 Bangladesh time / 15:03 UTC

Both Ajay Real1 and Ajay Dmo3 have new RUNNING worker processes, fresh heartbeats, active leases and **Listening for signals** status. Native entry-attempt/fill counts stayed6/6 real and42/42 demo across the reload. These include ordinary channel trades placed before the reload, not test orders from this task.

Direct post-reload MT5 reads matched the pre-reload positions and protection exactly: two real positions, three demo positions, no pending orders. The original real SELL at3859.578 remains open with SL3890 and TP3840. Its old instruction was not replayed or retroactively converted to a market close. No position was closed or modified by the deployment procedure.

Private evidence: `data/product_platform/acceptance/entry_stop_recovery_20261117/` (policy baseline, broker before/after and final worker status). The implementation is loaded for new eligible instructions; an actual future market-triggered fallback is not yet observed and is not claimed as tested real-money execution. No additional setup or environment value is required.
