# November 10 — pending replacement, explicit targets and transient MT5 recovery

## Completed code in existing phases

**8.6c.3c / 8.8c — full message sequences**

- Recognize `Change buy/sell limit to this` followed by a complete, valid LIMIT contract. This is a distinct replacement instruction, not a standalone entry.
- Bind an explicit reply to its exact owned pending pair. Without a reply, require exactly one eligible same-side pair in that provider/channel. Wrong, revised, missing, deleted or ambiguous references do not select another pair.
- Validate replacement prices, expiry, account identity, lot sizing, SL, risk, margin and capacity before cancellation. Preview the post-cancel group count/risk without releasing the persisted reservation or assuming additional free margin. Cancel both original orders, confirm their exact terminal evidence, then repeat normal entry admission for the new pair. Preserve the original request history and record the replacement relationship.
- Lost cancellation replies use existing broker readback. A fill during cancellation prevents replacement and is not closed merely to complete the replacement. Unknown cancellation outcomes remain blocked; no blind REMOVE or entry resend.
- Follow-up TP1 close, runner SL-to-entry, TP2 close and cancellation resolve the replacement's own message. Duplicate delivery and session restart preserve existing tickets.
- A new LIMIT contract following a market OPEN is no longer incorrectly treated as that OPEN's later protective details.
- `Close now <entry price> at entry` resolves the advertised entry to one exact owned idea, then waits for the actual fill price or better under the existing publication deadline. Duplicate advertised prices remain ambiguous even after one idea closes. A contradictory reply cannot override the price reference.
- `Keep the <price> and <price> running with SL at entry` protects the named ideas. It does not touch other accounts, manual positions or unrelated trades.
- Reviewed priced EXTRA wording and its known introductory sentence use provisional protection, existing entry-distance checks and later-detail linking. Explicit entry prices are no longer discarded by the provisional envelope.
- `Move SL to <price> & open new gold buys/sells here at <price>` confirms the preceding SL amendment before admitting the new pair. A rejected/unresolved amendment prevents the dependent entry. SL retry can continue under the existing deadline; it does not automatically replay a dependent entry after that entry decision has ended.

**8.6e–f — recovery repair found during this turn**

The two Exness workers' saved diagnostics showed `AccountInfoUnavailable` during automatic runner protection at November 10 approximately 02:31–02:32 Dhaka. The exception occurred while reading identity/evidence, but the monitoring catch treated it as a permanent execution failure and wrote a stop file. Group reconciliation could also swallow this transient exception and continue into management using earlier account facts.

Both paths now use the existing bounded MT5 retry mechanism. After a complete successful reconciliation, the controller can accept the next fresh signal without a restart. Existing positions are preserved. A native uncertain-send stop remains a stop; this repair does not clear it or replay messages received during an outage.

## Tests and evidence

- **386 broad native/controller regression tests passed** (278.526 seconds).
- **95 focused follow-up tests passed** (75.469 seconds), covering pending replacement, explicit/compound targets, reservation invariants, both simulated demo/live identity modes, and the new transient monitoring recovery. These overlap the broad suite; they are not 481 unique scenarios.
- **64 product gateway/authorization/supervisor/recovery tests passed** against the isolated PostgreSQL test database (13.624 seconds). The initial attempt could not connect because that test cluster was stopped after the PC restart; only the existing test cluster on port 55438 was started.
- A pre-existing lost-close-reply test incorrectly demanded a halt despite confirmed closed-deal readback. Reproduced against committed code before correcting the expectation. It now asserts no permanent halt, both confirmed closes and no repeated send.
- Frozen retained sources: **2,264 revisions checked; five additional messages/seven revisions recognized**. This is language coverage, not proof that historical missed trades executed or would have profited. Private source texts and hashes remain in `data/product_platform/acceptance/pending_target_language_20261110.json`.
- Read-only operational check at **13:10 Dhaka / 07:10 UTC**: IC Markets Listening for signals; owner and customer Exness Needs attention with saved reconciliation-required state. All three brokers confirmed **zero open positions and zero pending orders**. Risk-policy hashes and account lot overrides/revisions match the preceding verified snapshot.

No actual broker test orders were sent in this turn. No trading process was stopped, restarted or resumed. No operational halt or ledger was deleted or edited. New code is tested on disk; **it has not been loaded into the existing workers, and the saved Exness halts remain**. This is not a current all-accounts-ready claim.

## Panel operation and optional commands

Normal operation: sign in at `/login/`, use **Accounts** for each account's activity and **Signal history** for accepted/rejected instructions. Owner worker controls and exact reasons are under **Operations / Controllers → account trading worker**. For a saved halt, use **Review account configuration → Reconcile / resume check — no orders** while that account's worker is stopped. Only after a passed check use **Start** separately. Restart alone does not clear a halt. Stopping a worker does not close positions.

Optional equivalents (substitute the selected account/configuration UUIDs; do not copy another account's scope):

```powershell
cd 'E:\Work and Projects\NSU\freelancing_projects\trading_app\trade_ai'
.\web\.venv\Scripts\python.exe web/manage.py product_account_runtime status --owner platformowner --account ACCOUNT_UUID
.\web\.venv\Scripts\python.exe web/manage.py product_account_configuration list --owner platformowner --account ACCOUNT_UUID
.\web\.venv\Scripts\python.exe web/manage.py product_account_configuration reconcile --owner platformowner --account ACCOUNT_UUID --configuration CONFIGURATION_UUID
.\web\.venv\Scripts\python.exe web/manage.py product_account_runtime start --owner platformowner --account ACCOUNT_UUID --request-id NEW_UUID --reason "Start after verified recovery"
```

Tests below send **no broker orders**. `PYTHONPATH` makes the source/test fixtures importable in that terminal. Run product database suites sequentially.

```powershell
$env:PYTHONPATH='src;tests'
.\venv\Scripts\python.exe -m unittest test_p2_pending_replacement test_p2_price_target_sequences test_p2_monitor_transient_recovery test_p2_group_reservations test_p2_workflow_execution
.\web\.venv\Scripts\python.exe web/scripts/test_product.py operations.test_native_authorization operations.test_live_signals operations.test_account_supervisor operations.test_managed_host_recovery operations.test_demo_pending_acceptance --keepdb
```

Expected result is `OK`. Existing application startup and all controls remain in [start commands](product_project_start_commands.md) and [operator commands](product_platform_commands.md).

## Left, without adding new phases

**Local PC**

- **8.6c.3c:** remaining ordinal/compound targeting, notably “first gold buys” and combined side-wide SL plus conditional entry-zone close. Ambiguous fragments, conditional entries without a unique antecedent and invalid price geometry must remain explicitly unresolved; do not invent direction, targets or risk rules.
- **8.6e–f / 8.8c:** load tested code through a controlled service recovery; verify the two saved Exness halts with broker evidence; run actual pending placement/fill/replacement/cancel and longer disconnect/recovery sequences. The market is open and accounts were flat at the check, but one worker is still running. Do not describe this as merely waiting for the market to open.
- **8.5e / 2.1–2.2:** historical report/evidence reconciliation and full retained trading-day acceptance. The previously documented 15 incomplete legacy pairs and unknown-origin records are not made complete by new grammar.
- **8.6g:** sustained representative CPU/RAM and dispatch-latency measurements. A few terminals do not establish 100–300-account capacity.

**Live server — 8.7c–f / 8.8d–e:** selected Windows host/domain, provisioning, service identity, security, backup/restore, alerts, reboot/logoff and deployed load/recovery acceptance.

**Payment + email — 8.4d/g / 8.3g:** Whop/crypto production integration, billing scheduling and production email delivery after hosting/domain selection.

No new `.env` variables or migrations. Existing IC Markets/Exness examples are unchanged. Risk settings and ML are unchanged. MetaApi and native Android remain deferred.
