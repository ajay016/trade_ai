# Product checklist — current

Current implementation: [loaded recovery fix and corrected broker reports](product_reload_reporting_20261110.md), following [pending cancellation recovery and full product sequence tests](product_pending_acceptance_20261110.md), following [shared trading-fix integration and actual demo acceptance](product_integration_fixes_20261110.md), following [Phase 8.6g timed resource observation](product_resource_observation_20261110.md) and [Phase 8.5e execution outcomes](product_execution_outcomes_20261109.md). Earlier findings and repair records remain in [the audit](product_full_audit_20261109.md) and [November 9 repair record](product_local_repairs_20261109.md). This checklist uses the original phase numbers; the repairs have not been canceled or made into new product phases.

## Local PC — completed implementation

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
| 8.6c.3c / 8.6e–f / 8.8c | Shared account execution/recovery code and this session’s integration fixes are implemented and tested. | Actual pending-order lifecycle and successful broker-valid move-to-entry amendment remain. The pending/recovery runner is implemented; all three accounts remain occupied, so isolated order tests require flat identities. Reload completed preserving positions. A later actual Exness overlapping entry, TP1 close and successful automatic break-even are verified. IC/customer retained margin rejection and did not retarget older trades. Longer disconnect/uncertain-outcome acceptance remains; injected tests pass. |
| 8.6g | Timed measurement tooling is implemented and tested. Capacity changes depend on measured results. | Five-minute four-terminal observation passed 20/20 samples; three managed terminal identities stayed stable and a fourth unregistered terminal changed once. Peak total RSS ~475 MiB; sampled machine CPU peak 12.881%. Sustained busy-market multi-terminal CPU/RAM and dispatch-latency testing remains. No 100–300-account capacity claim from a few demo terminals. |
| 2.1–2.2 | Audit tooling exists. | Finish retained Telegram message/trading-day acceptance. Product tests do not prove every channel message traded correctly. |

Next local implementation: finish guarded pending-contract replacement and the explicit compound/targeting gaps in the existing Telegram scope. Actual pending-order/fill/longer-recovery acceptance follows when selected identities are flat. 8.6g sustained busy-market measurements require a longer representative window. This is not a new phase list and not a blanket claim that all remaining work is testing.


## Live server — left

**8.7c–f / 8.8d–e:** chosen Windows host provisioning, service identity, TLS/private networking, backups/restore, alerts, logoff/reboot and deployed recovery/load acceptance. Requires the selected host/domain. Local host/worker code exists; deployed acceptance is not complete.

## Payment + email — left

**8.4d/g / 8.3g:** Whop + crypto production integration/acceptance and billing scheduling after hosting/domain. Production sender and delivery acceptance remain separate from local SMTP configuration.

No new environment variables for this pending-recovery continuation, reporting or resource observation. Existing IC Markets/Exness examples are preserved. Risk settings are unchanged. Trading services were explicitly approved for reload and restored; existing customer positions were preserved. ML remains with the other chat; MetaApi and native Android are deferred.
