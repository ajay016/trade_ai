# December 2 signal and owner-control changes

## Account worker

Product demo and real workers use paired dispatch for market and limit entries. Both allocations pass risk, quote, identity and grant checks before a single dispatch decision releases both native calls. Both send intents are durable first. There is no environment switch. The owner-demo research executor retains its sequential behavior.

A pre-dispatch refusal leaves both allocations unsent. A verified broker rejection after dispatch can leave one position or pending order. An ambiguous response requires independent broker evidence and never triggers a resubmission. The native ledger records each leg's call start, return, result and ticket. Check those timings and broker history on a fresh signal. Application-side concurrency cannot guarantee matching MT5 fill times.

Product workers validate protection at the point of amendment and skip the duplicate pair of preliminary dry runs. Every amendment retains its original deadline and broker checks. The signal history receives a result for each target when provisional details are processed. Confirmed TP1 and expired TP2 appear separately. Existing historical records retain the evidence originally collected.

The deterministic parser recognizes “Close here”, “Close now at entry wait for my next trade”, direction-specific closes, and a replied-to “Remove sell-limit.” A reply selects its referenced group. An unqualified close uses the current channel entry group and its remaining open allocations. An explicit side close without a reply covers matching owned groups. “At entry” preserves the existing price condition. Cancellation requires a valid pending-entry reference and matching side.

## Owner panel

Open **Trading operations → Trade controls**. Each action requires a reason and confirmation. **Close all open trades** acts on positions. **Cancel pending limit orders** acts on buy-limit and sell-limit tickets. Both apply to eligible exposure present when requested. Each worker freezes its targets on first observation, excludes later entries and reconciles old attempts after restart. A limit that fills during cancellation stays open. Running account workers continue processing channel messages. Stopped accounts wait for an approved worker.

The panel shows confirmed effects and account counts, including partial completion, no matching exposure, already gone, waiting and failed or timed out. Account details load on demand in pages of 20. A recorded request starts a 30-minute send window. Uncertain attempts retain their evidence for reconciliation. The CLI requires an explicit target. Older combined commands retain their recorded scope during recovery.

## Change impact

| Behavior | Implementation and verification |
| --- | --- |
| Concurrent market entry and recovery | `demo/engine.py`, `account_adapter.py`, `native_broker.py`, `signals/evidence_audit.py`, supervisor environment and `test_p2_account_adapter` |
| Protection and panel evidence | `demo/provisional.py`, `account_messages.py`, `portal/activity_copy.py` and `test_p2_management_unsent_stream` |
| Channel language and targeting | `signals/reviewed_language.py`, `signals/updates.py`, existing workflow binding and `test_p2_reviewed_eight_days` |
| Position and pending-limit controls | `operations/close_all.py`, `runtime_controls.py`, `product_close_all.py`, `demo/account_close_all.py`, `account_runtime.py`, `account_emergency.py`, owner navigation, portal view, template and static assets |
| Acceptance | `test_p2_account_close_all`, `operations.test_close_all`, `operations.test_close_only`, `worker_gateway.test_close_all` and the owner close-controls Chromium test |

## Local acceptance evidence

| Recorded incident | What the fix addresses |
| --- | --- |
| 22493, “Remove sell-limit.” | A reply to a matching sell-limit entry can cancel that pending entry. A buy-limit or an already filled position falls outside this instruction. |
| 22496, “Close now at entry wait for my next trade” | The parser keeps the current group's remaining legs and the entry-or-better price condition. The final phrase is commentary. |
| 22499 and its details in 22500 | Opening the pair and updating its protection are separate operations. For the original details, only TP1 had confirmed protection. The worker now reports each leg and avoids repeating the expensive protection preview before its final check. |
| 22501, add-on entry | Ajay Demo 3 recorded a pair. The two real workers recorded nonpositive equity. The demo worker's positive equity and fills do not explain the real workers' equity readings. |

* A blocked TP1 acknowledgement allowed TP2 to enter the simulated MT5 sender on the same account. Repeating the signal produced two total submissions.
* A denied second grant left both legs unsent, including after engine reconciliation. An explicit rejection of TP1 preserved the independently confirmed TP2 fill. A lost acknowledgement and a new broker adapter instance produced no extra submission.
* Eight isolated synthetic accounts ran concurrently. All 16 fixture fills were confirmed in 0.68 seconds overall. Median execution time per pair was 0.41 seconds and the slowest was 0.57 seconds. These timings cover the simulated broker and local journals only.
* The signal-history regression checks both confirmed protections and the distinct TP1-confirmed/TP2-expired outcome. Closing a group with a single runner targets the remaining position. Closing the sell side with multiple groups reaches every matching open allocation.
* The browser submitted each owner action and retained the same document. The acceptance run exercised 390, 768 and 1440 pixel widths. Worker tests covered disconnected accounts, confirmed closure counts, a limit filling during cancellation, preserved stop orders, and positions opened after the request.

## Final regression results

* All 2,535 P2 worker tests passed across four shards (580, 525, 770 and 660). The tests exercised the application with simulated broker calls.
* The web suite covered 1,276 distinct tests. After fixing and rerunning the visual inventory, 1,275 passed and the opt-in disposable Windows MT5 terminal cleanup test was skipped. The visual test and owner-action test passed together on the final form markup. The suite results combine the release shards and this corrective rerun.
* The populated-page Chromium inventory recorded 151 role/page combinations at each of 390, 768 and 1440 pixels, with zero reported issues. The test index is in `data/product_platform/browser/full-ui-audit/index.html`.
* The disposable PostgreSQL test service on port 45038 was shut down. No production worker was restarted and no test sent an order to a connected broker. Independent dispatch on a connected demo terminal, fleet load testing and subsequent live rollout remain open.

## Independent entry permissions · December 2

Open **Trading operations → Trade controls** at `/controllers/close-all/`. **New entries** shows the effective platform permission. Confirm **Stop all new entries** or **Resume new entries** in that section. Its response appears above the button. Each change records the owner in the admin change log. The saved revision prevents an old tab from reversing a newer decision. An existing entry stop survives installation and worker restarts.

A stop denies new entry grants for market and pending orders. Resting orders may still fill at the broker. A previously authorized in-flight send can complete. Workers keep their leases and retain permission to manage existing positions. The separate positions and limits commands preserve the platform permission. Simulated commands also preserve it. Earlier combined command records remain readable for recovery.

The gateway sends an explicit owner-stop response on a verified denial. The worker records the unsent legs and the reason without quote retries. The old signal history remains intact. For message 22523 the server audit recorded five explicit denials for Ajay Demo 3 before the worker reported a timeout. The same audit recorded nine denials on 22538 and seven on 22541.

The owner requested that this PC stay stopped. At 20:48 Dhaka time all three account workers reported running with valid runtime leases, and the entry stop was still set. A managed reload request returned a failure message. Independent process inspection then verified a newly started gateway and replacement worker processes. Browser operations and simulated orders were exercised only on disposable fixtures.

### Reproduce the focused checks

From the `trade_ai` directory in PowerShell, with the disposable test database running, set `TRADEHUM_TEST_CLUSTER_PORT` to its port (45038 for this run). The web suite uses isolated databases. The worker suite uses fake MT5 and local journals.

```powershell
$env:TRADEHUM_TEST_CLUSTER_PORT='45038'
.\web\.venv\Scripts\python.exe web/scripts/test_product.py operations.tests operations.test_entry_control operations.test_close_all operations.test_close_only operations.test_account_supervisor operations.test_recovery_evidence operations.test_native_authorization operations.test_entry_access operations.test_host_reload worker_gateway.test_close_all worker_gateway.test_native_grants portal.test_activity_copy portal.test_browser.TemplateBrowserTests.test_owner_close_all_screen_scope_confirmation_and_responsive_results portal.test_browser.TemplateBrowserTests.test_real_account_activation_uses_same_customer_controls_without_orders --parallel 1
$env:PYTHONPATH='src;tests'
.\venv\Scripts\python.exe -m unittest test_p2_account_adapter test_p2_account_authorization_client test_p2_account_close_all test_p2_quote_retry test_p2_pending_native test_p2_management_unsent_stream
```

Both commands report `OK` on success. No database migration or new environment setting is required for the feature.

The final focused runs passed 140 web/gateway/browser tests and 131 worker tests. The owner controls were checked at 390, 768 and 1440 pixels. At 20:52:43 Dhaka time, Ajay Demo 3, Ajay Real 1 and Koushik Real 1 each had a running process and a current runtime lease. The live entry block was still active.

## Inline feedback for the owner

All three forms at `/controllers/close-all/` use the same notice directly above their action button. A clock indicates a pending request, a lime check indicates confirmation, and a red notice indicates failure or a partial result. Dismiss returns keyboard focus to the action. A rejected permission change also updates the displayed permission from the server response.

With the disposable PostgreSQL cluster running on port 45038, run these commands from `trade_ai`:

```powershell
$env:TRADEHUM_TEST_CLUSTER_PORT='45038'
.\web\.venv\Scripts\python.exe web/scripts/test_product.py portal.test_browser.TemplateBrowserTests.test_owner_close_all_screen_scope_confirmation_and_responsive_results operations.test_entry_control --parallel 1
```

Five tests passed. Chromium exercised resume, stop, stale permission rejection, dismissal, and both closure requests at desktop and mobile widths. The test supplies completed and partial broker outcomes to the browser status poll. Screenshots are in `data/product_platform/browser/trade_feedback_{resumed,error}.png`.

## Three-target gold signals

For an XAUUSD signal with exactly three numbered prices, use TP1 for the first allocation. For the second, use TP3 if the absolute TP1–TP2 gap is below 5.00 price units (50 channel pips), otherwise use TP2. Two-target signals use the two supplied prices at any gap. For example, 3645, 3646 and 3665 select 3645 and 3665. With 3645, 3650 and 3665 the pair is 3645 and 3650.

The parser retains all provider target numbers and validates their order. The worker applies the selection when preparing a new entry or applying freshly received full details to an earlier short call. The broker receives the selected prices for allocations 1 and 2. Original journal messages and saved broker requests retain their recorded prices. Explicit subsequent management instructions continue to address the two allocations.

From `trade_ai`, run the following with the project interpreter. This exercises synthetic broker requests for buy and sell, market and limit, the threshold boundaries, and short-call protection updates.

```powershell
$env:PYTHONPATH='src;tests'
.\venv\Scripts\python.exe -m unittest test_p2_demo test_p2_parser test_p2_vip_provider test_p2_provisional test_p2_entry_linking test_p2_pending_sequences test_p2_product_pending_sequences test_p2_quote_retry test_p2_pending_native test_p2_account_adapter test_p2_entry_exits
```

Running account workers load this Python change on restart. On the owner’s Windows hosting page, **Reload trading services** briefly interrupts listeners. Check the account status after the reload.

## Stop change followed by extra entries

The original of message 22555 arrived at 21:46:44 Dhaka time on December 2. All three account journals retain the rejection made by the earlier worker. Reading the original receipts with grammar `channel-workflow-16` produces two instructions, a stop at 3670 for the original sell group and an extra sell group. This read-only comparison does not deliver messages.

The grammar matches complete clauses, including a standalone ampersand, an inline ampersand, “and”, or a line break. The protection and add-on must refer to the same owned group. An explicit reply takes precedence. Without a reply, the existing causal context rules must identify the parent. Broker evidence must confirm protection for each targeted open position before fresh entry checks. Signal history identifies the original positions individually alongside the extra orders. If protection succeeds and a new entry exceeds the account risk limit, the recorded stop changes remain in force.

From `trade_ai`, run the worker cases with the fixture MT5 adapter and the Signal history presentation tests with Django:

```powershell
$env:PYTHONPATH='src;tests'
.\venv\Scripts\python.exe -m unittest test_p2_workflow test_p2_price_target_sequences test_p2_entry_linking test_p2_provisional test_p2_account_messages test_p2_entry_exits test_p2_demo test_p2_parser test_p2_account_adapter test_p2_reviewed_eight_days test_p2_management_unsent_stream
.\web\.venv\Scripts\python.exe web/scripts/test_product.py portal.test_activity_copy --parallel 1
```

An `OK` result verifies the automated paths. The installed worker reports its loaded grammar in `controller.json`. The owner can load the new grammar at **Windows terminal limits → Reload trading services** and check **Listening for signals** afterward. This reload briefly interrupts account listeners. The historical message is not a live acceptance test.
