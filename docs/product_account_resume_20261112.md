# Resume trading from the account card — November 12, 2026

Existing phases **8.2 / 8.6e–f / 8.8c**. This simplifies existing recovery, not a new phase. Risk settings and ML are unchanged; no new environment variables or database migrations.

## Normal screen flow

1. Sign in and open **Accounts**. Owners inspect a customer's accounts through **Customers → View accounts**.
2. For a disabled account, use **Activate trading**.
3. For an activated account needing attention, use the highlighted **Resume trading** button directly on its card or account detail/connection page.
4. Watch the same card: the request does not reload the page. Status refreshes every 15 seconds. Recovery progress appears, then **Listening for signals**, or a readable blocker if reconciliation cannot establish a safe account state.
5. **Disable automation** stops automated processing; it does not close positions or cancel pending orders. **Delete account** remains a separate operation.

The Resume button is disabled while the account is listening or automatic recovery is already in progress. It does not force uncertain orders through, change subscriptions or bypass identity checks. It requests the existing account's worker to release its lease, then requires reconciliation before a replacement worker starts. A repeated request UUID cannot create another control event. A subsequent Disable cancels recovery.

**Customer access:** `/controllers/accounts/<id>/configuration/` is superuser-only and returns HTTP 403 to customers, including for their own accounts. Its Equivalent server commands are not sent to the customer browser. Customer account cards/details expose the normal controls, not configuration manifests or server commands.

## Tests and actual loading

**66 tests passed:** supervisor recovery sequencing, worker-exit wait, unresolved-effect blocking, stop cancellation, request idempotency, customer ownership/subscription checks, recovery feedback and browser journeys. Browser test clicks Resume on a customer card, verifies no page reload, observes the completed state and verifies HTTP 403 on the configuration page. The existing activation/disable/lot-rule/customer-card journey also passed in isolated fixtures; operational lot rules were not edited.

The owner initially requested leaving the running services alone, then explicitly approved the reload. At **00:20:40 Dhaka on November 12**, the new host advertised resume support and all three demo workers were Listening. The actual initial post-reload checks reported `ACCOUNT_TRADING_TERMINAL_UNAVAILABLE`; fresh no-order terminal checks then passed on all three. The exact initial cause was not established by that generic code. Invoking the same Resume service used by the button recovered all three successfully. This is not a claim that every transient terminal failure is diagnosed or automatically resolved.

Independent read-only before/after evidence confirmed **six positions unchanged** (tickets, symbols, side, volume, entry, SL and TP), no pending orders, unchanged risk hashes/lot rules, and unchanged entry-attempt counts. No test entries, closes or SL/TP modifications were requested during this reload.

Private evidence: `data/product_platform/acceptance/card_resume_tests.log`, `card_resume_positions_reload_before.json`, `card_resume_positions_after.json`, and `recovery_20261108/card_resume_*.json`. Native broker evidence stays local.

## Optional server equivalents

Normal users need no commands. Operators may use the same authorized service from the repository folder:

```powershell
.\web\.venv\Scripts\python.exe web/manage.py product_account_automation resume --user USERNAME --account ACCOUNT_UUID --request-id REQUEST_UUID
```

Use a UUID for the request and reuse it after an uncertain response. A resume request can restart the activated account and allow new eligible trades. It does not claim readiness merely because the request succeeded. Inspect the account card afterward. An old host that has not loaded this feature returns an update-needed message instead of treating resume as an ordinary start.

Regression command (isolated test PostgreSQL and mocked broker workers):

```powershell
.\web\.venv\Scripts\python.exe web/scripts/test_product.py operations.test_account_supervisor operations.test_runtime_controls operations.test_managed_host_recovery portal.test_recovery_feedback portal.test_browser.TemplateBrowserTests.test_customer_resumes_from_card_without_configuration_or_reload portal.test_browser.TemplateBrowserTests.test_customer_account_cards_lot_rules_and_delete
```

## Remaining scope

- **Local PC:** other signal-history/incident diagnostic wording remains under 8.2. Investigate any recurring generic terminal-preparation failure under 8.6e–f using exact evidence; the new button handles recovery requests but cannot promise every broker failure will pass. Continued normal signal acceptance and older evidence/capacity limits remain as documented.
- **Live server:** deployment and production recovery/security/load acceptance remain deferred.
- **Payment + email:** production integrations remain deferred until hosting/domain setup.
