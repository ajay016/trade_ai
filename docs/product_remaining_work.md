# Product checklist — current

November 10, 22:24 Dhaka — existing 8.6e–f / 8.8c: [broker disconnect and SL-to-entry acceptance](product_broker_disconnect_entry_stop_20261110.md). Repaired persistent terminal/account-info recovery; exact identity still required, unknown execution effects still blocked. Actual Exness and IC Markets terminal disconnect/automatic reconnect passed without duplicate orders or peer interruption. Resting-order worker recovery passed. Follow-up SELL pair proved TP1 close, SL exactly at entry (IC 4027.10; Exness 4026.898), then TP2 close. 222 automated tests passed. All three original workers restored to Listening for signals; publisher alive; risk hashes and lot overrides/revisions unchanged. Demo functional-test net -26.59 USD. No new environment variables or migrations. ML untouched. Longer actual internet/broker-server outage and uncertain native-response acceptance, partial manual reductions, historical audits and sustained capacity remain. Earlier runtime observations below are historical.


**Earlier recovery continuation:** November 10 continuation: [extended outage repair and test results](product_extended_recovery_20261110.md). The three-minute isolated gateway test reproduced a restart-budget defect, then passed on both Exness and IC Markets after repair. Known gateway outages now wait 60 seconds between read-only recovery attempts without consuming the crash budget; uncertain broker effects still block. No test orders were sent. Risk/lot rules and ML unchanged; no new environment variables.

**Earlier November 10 continuation:** [manual trading, cashflow and natural-fill recovery](product_cashflow_natural_acceptance_20261110.md). Verified deposits/withdrawals now reconcile during product execution without resetting losses. Full manual bot closes and subsequent signals pass simulated demo/real-identity sequence tests. Actual natural pending fills, exact closes and 30-second isolated-gateway recovery passed on Exness and IC Markets. Favorable-price SL-to-entry was not demonstrated. All three original workers were Listening at 16:26:42 Dhaka; risk/lot settings unchanged. No new product phases.

**Earlier continuation:** [ordinal targeting and actual pending replacement](product_ordinal_replacement_20261110.md). Reviewed first-group targeting is implemented; 249 controller/native regressions and seven acceptance predicate tests passed. Actual Exness and IC Markets pending replacement, old-reference isolation and final cancellation passed with zero fills/P&L. Original risk and lot rules are unchanged. This supersedes the ordinal/pending-replacement items in the earlier dated notes below.

**Earlier November 10 continuation:** [workers recovered, actual pending-order acceptance and compound close repair](product_recovery_pending_acceptance_20261110.md). At 15:08 Dhaka, all three workers were Listening for signals with the tested code loaded. Both Exness saved halts were reconciled. Actual two-broker pending placement/cancellation, independent worker crash recovery and the next market pair's TP1/TP2 closes passed. All three accounts were flat; risk/lot rules were unchanged. Break-even was not demonstrated in this actual run because no favorable quote was obtained.

Current implementation: [loaded recovery fix and corrected broker reports](product_reload_reporting_20261110.md), following [pending cancellation recovery and full product sequence tests](product_pending_acceptance_20261110.md), following [shared trading-fix integration and actual demo acceptance](product_integration_fixes_20261110.md), following [Phase 8.6g timed resource observation](product_resource_observation_20261110.md) and [Phase 8.5e execution outcomes](product_execution_outcomes_20261109.md). Earlier findings and repair records remain in [the audit](product_full_audit_20261109.md) and [November 9 repair record](product_local_repairs_20261109.md). This checklist uses the original phase numbers; the repairs have not been canceled or made into new product phases.

## Local PC — completed implementation

- **8.6c.3c / 8.8c:** reviewed first-group BUY/SELL targeting with immutable source/overlap selection, closed/skipped reference barriers and exact reply checks. Actual two-broker pending replacement and cancellation passed; all three workers reported Listening with these fixes loaded at15:44Dhaka.

- **8.6c.3c / 8.8c:** exact pending-pair replacement with confirmed cancellation, fill-race protection and restart idempotency; price-specific close/break-even targets; priced EXTRA and dependent SL-before-entry sequences. Broad suite386 passed; focused follow-up95 passed (overlapping suites); product suite64 passed. Five additional retained message wordings recognized across2,264 revisions.
- **8.6e–f:** account-read outages during runner protection/group synchronization now enter bounded retry instead of creating a permanent stop. Existing uncertain-send stops remain protected. Tested in simulated demo and real identity modes; operational Exness saved halts were reconciled and workers restored.
- **8.6c.3c / 8.8c:** compound side SL plus entry-band close, reviewed break-even typo, approved native expiry-clock conversion, definitive invalid-expiry rejection handling and cancellation of the surviving pending allocation are implemented and tested. Actual Exness and IC Markets tests selected their unchanged 0.03/0.02 lot rules respectively; demo market-test losses were $64.54/$50.04. This is execution evidence, not profitability evidence.

| Existing phase | Completed component |
|---|---|
| 8.1 / 8.2 | Email-required maintenance user creation, MFA backup codes, lost-device recovery, session revocation and replacement enrollment. |
| 8.2 / 8.4f | Personal accounts separated from explicit customer/fleet views; admin-managed broker names; account holders enter their own server/login/password. |
| 8.4f | Global expiring draft identity reservations and verified identity protection. |
| 8.6d–f | Evidence-based account status and bounded background recovery that rechecks current intent before launch. An explicitly approved service reload loaded the tested fixes; all three accounts reported Listening for signals at the final November 10 check. |
| 8.5e / 8.6g | Demo/Real reporting parity, fleet status pagination, searchable account selectors and accounting/cashflow filters. |
| 8.5e | TP1/TP2 allocation outcomes and signal summaries, verified costs/volumes, incomplete-evidence explanations, customer isolation, numbered pagination and CSV exports. |
| 8.6g | Timed owner CPU/RAM observation, coverage/gaps, safe probe retry, duplicate/concurrency protection, Start/Stop without navigation and equivalent CLI. |
| 8.6c.3c / 8.6e–f / 8.8c | Existing nine-day fix families retained through account workers; manual coexistence, rejected-EXTRA targeting, verified-flat close dependencies and gateway burst budgets repaired. Actual two-broker 11-message sequence and independent worker recovery passed; customer positions preserved during approved final reload. |
| 8.6e–f / 8.8c | Lost pending-cancel response reconciles exact broker evidence without duplicate REMOVE; uncertain results remain blocked. Product pending/session-restart regression and opt-in bounded broker acceptance runner implemented. Native fix loaded sequentially into all three workers; original six positions/protection preserved across reload. |
| 8.6d | Readiness correctly matches numeric publisher stream IDs; freshness and route mismatch checks retained. |

## Local PC — left

| Existing phase | Implementation left | Evidence/testing left |
|---|---|---|
| 8.5e | Native open-proof, approved broker-clock conversion and immutable correction evidence, broker adjustment imports repaired; all known allocation histories resolved. | Fifteen legacy signal pairs lack a resolved second target. Unknown-origin rows remain77 Exness,42 IC,0 customer; no ownership guessing. |
| 8.6c.3c / 8.6e–f / 8.8c | Reviewed ordinal wording is now implemented using verified overlap history and causal source order, alongside pending replacement and compound targeting. No further specific implementation gap is currently listed for these reviewed sequences; missing/ambiguous source evidence stays non-executable. | Actual pending placement/replacement/cancel, old-reference isolation and independent process recovery passed. Natural pending fills passed previously; the new 180-second isolated-gateway outage exposed and then verified the repair of restart-budget exhaustion on both brokers. Actual SL-to-entry and fresh-terminal disconnect/cold-reconnect passed on both brokers. Longer real broker-server/internet outages and deliberately lost native-order-response acceptance remain; failures may require repairs. Partial manual reductions remain a reconciliation case. |
| 8.6g | Timed measurement tooling is implemented and tested. Capacity changes depend on measured results. | Five-minute four-terminal observation passed 20/20 samples; three managed terminal identities stayed stable and a fourth unregistered terminal changed once. Peak total RSS ~475 MiB; sampled machine CPU peak 12.881%. Sustained busy-market multi-terminal CPU/RAM and dispatch-latency testing remains. No 100–300-account capacity claim from a few demo terminals. |
| 2.1–2.2 | Audit tooling exists. | Finish retained Telegram message/trading-day acceptance. Product tests do not prove every channel message traded correctly. |

Next local work: extended broker-server/internet outage and uncertain-result acceptance (distinct from completed actual terminal-disconnect and 180-second gateway tests). SL-to-entry, fresh-terminal setup and automatic reconnect now have actual broker evidence. Natural fills and 30-second isolated-gateway recovery now have actual broker evidence. Partial manual volume reductions still require reconciliation; only full manual allocation closes are covered automatically here. 8.6g sustained busy-market measurements require a representative window. Historical evidence/report audit remains incomplete. No new phases are added.


## Live server — left

**8.7c–f / 8.8d–e:** chosen Windows host provisioning, service identity, TLS/private networking, backups/restore, alerts, logoff/reboot and deployed recovery/load acceptance. Requires the selected host/domain. Local host/worker code exists; deployed acceptance is not complete.

## Payment + email — left

**8.4d/g / 8.3g:** Whop + crypto production integration/acceptance and billing scheduling after hosting/domain. Production sender and delivery acceptance remain separate from local SMTP configuration.

No new environment variables for this continuation. Existing IC Markets/Exness examples are preserved. Risk settings and account lot rules match the pre-test snapshot. Authorized demo test orders were sent, closed and reconciled; all three regular workers were restored with tested code. ML remains with the other chat; MetaApi and native Android are deferred.
