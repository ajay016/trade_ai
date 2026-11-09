# Product checklist — current

Current implementation: [pending cancellation recovery and full product sequence tests](product_pending_acceptance_20261110.md), following [shared trading-fix integration and actual demo acceptance](product_integration_fixes_20261110.md), following [Phase 8.6g timed resource observation](product_resource_observation_20261110.md) and [Phase 8.5e execution outcomes](product_execution_outcomes_20261109.md). Earlier findings and repair records remain in [the audit](product_full_audit_20261109.md) and [November 9 repair record](product_local_repairs_20261109.md). This checklist uses the original phase numbers; the repairs have not been canceled or made into new product phases.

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
| 8.6e–f / 8.8c | Lost pending-cancel response reconciles exact broker evidence without duplicate REMOVE; uncertain results remain blocked. Product pending/session-restart regression and opt-in bounded broker acceptance runner implemented. New native fix awaits coordinated worker reload. |
| 8.6d | Readiness correctly matches numeric publisher stream IDs; freshness and route mismatch checks retained. |

## Local PC — left

| Existing phase | Implementation left | Evidence/testing left |
|---|---|---|
| 8.5e | Planned outcome-report code is implemented; saved capture/ledger checks for three accounts passed. | Eight allocations remain incomplete (six unverified histories; two missing four deals). A 2,648-file scan found none of those four tickets; one file was unreadable/changing. Obtain matching broker history; 43 unknown-origin trade rows remain unclassified. |
| 8.6c.3c / 8.6e–f / 8.8c | Shared account execution/recovery code and this session’s integration fixes are implemented and tested. | Actual pending-order lifecycle and successful broker-valid move-to-entry amendment remain. The new pending/recovery runner is implemented; all three accounts had open positions, so no new isolated orders or worker restart were performed. Explicit SL/TP changes, closes, next entry and independent worker recovery passed. Exness break-even was stop-distance blocked; IC EXTRA was correctly margin-blocked. Longer disconnect/uncertain-outcome acceptance remains; injected tests pass. |
| 8.6g | Timed measurement tooling is implemented and tested. Capacity changes depend on measured results. | Five-minute four-terminal observation passed 20/20 samples; three managed terminal identities stayed stable and a fourth unregistered terminal changed once. Peak total RSS ~475 MiB; sampled machine CPU peak 12.881%. Sustained busy-market multi-terminal CPU/RAM and dispatch-latency testing remains. No 100–300-account capacity claim from a few demo terminals. |
| 2.1–2.2 | Audit tooling exists. | Finish retained Telegram message/trading-day acceptance. Product tests do not prove every channel message traded correctly. |

Next local work: **8.6c.3c / 8.6e–f / 8.8c** remaining pending-order, broker-valid break-even and longer recovery acceptance, plus **8.5e** reconciliation when matching history is available. Final live status after the approved reload: all three workers Listening for signals, publisher healthy, customer positions unchanged. **8.6g** sustained busy-market measurements follow on the intended execution host. These are the original phases, not new implementation phases.

## Live server — left

**8.7c–f / 8.8d–e:** chosen Windows host provisioning, service identity, TLS/private networking, backups/restore, alerts, logoff/reboot and deployed recovery/load acceptance. Requires the selected host/domain. Local host/worker code exists; deployed acceptance is not complete.

## Payment + email — left

**8.4d/g / 8.3g:** Whop + crypto production integration/acceptance and billing scheduling after hosting/domain. Production sender and delivery acceptance remain separate from local SMTP configuration.

No new environment variables for this pending-recovery continuation, reporting or resource observation. Existing IC Markets/Exness examples are preserved. Risk settings are unchanged. Trading services were explicitly approved for reload and restored; existing customer positions were preserved. ML remains with the other chat; MetaApi and native Android are deferred.
