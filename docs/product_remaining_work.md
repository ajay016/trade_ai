# Product checklist — current

Current implementation: [Phase 8.5e execution outcomes](product_execution_outcomes_20261109.md). Earlier findings and repair records remain in [the audit](product_full_audit_20261109.md) and [November 9 repair record](product_local_repairs_20261109.md). This checklist uses the original phase numbers; the repairs have not been canceled or made into new product phases.

## Local PC — completed implementation

| Existing phase | Completed component |
|---|---|
| 8.1 / 8.2 | Email-required maintenance user creation, MFA backup codes, lost-device recovery, session revocation and replacement enrollment. |
| 8.2 / 8.4f | Personal accounts separated from explicit customer/fleet views; admin-managed broker names; account holders enter their own server/login/password. |
| 8.4f | Global expiring draft identity reservations and verified identity protection. |
| 8.6d–f | Evidence-based account status and bounded background recovery that rechecks current intent before launch. Running processes must load changes at a planned restart; no restart was performed during reporting work. |
| 8.5e / 8.6g | Demo/Real reporting parity, fleet status pagination, searchable account selectors and accounting/cashflow filters. |
| 8.5e | TP1/TP2 allocation outcomes and signal summaries, verified costs/volumes, incomplete-evidence explanations, customer isolation, numbered pagination and CSV exports. |

## Local PC — left

| Existing phase | Implementation left | Evidence/testing left |
|---|---|---|
| 8.5e | Planned outcome-report code is implemented; saved capture/ledger checks for three accounts passed. | Eight allocations remain incomplete (six unverified histories; two missing four deals). A 2,648-file scan found none of those four tickets; one file was unreadable/changing. Obtain matching broker history; 43 unknown-origin trade rows remain unclassified. |
| 8.6c.3c / 8.6e–f / 8.8c | Shared account execution and recovery code exists. Fix defects found by acceptance. | Controlled fresh multi-account entries, overlapping trades, management, closes, uncertain sends and actual recovery. Requires a session where trading may be interrupted. |
| 8.6g | Measurement tooling exists; capacity changes depend on measured results. | Sustained terminal CPU/RAM and dispatch-latency testing. No 100–300-account capacity claim from a few demo terminals. |
| 2.1–2.2 | Audit tooling exists. | Finish retained Telegram message/trading-day acceptance. Product tests do not prove every channel message traded correctly. |

Next local work: **8.5e private historical reconciliation**, followed by the existing **8.6c.3c / 8.6e–f / 8.8c** controlled broker acceptance. No new phase is being introduced. Do not describe remaining acceptance as completed implementation testing.

## Live server — left

**8.7c–f / 8.8d–e:** chosen Windows host provisioning, service identity, TLS/private networking, backups/restore, alerts, logoff/reboot and deployed recovery/load acceptance. Requires the selected host/domain. Local host/worker code exists; deployed acceptance is not complete.

## Payment + email — left

**8.4d/g / 8.3g:** Whop + crypto production integration/acceptance and billing scheduling after hosting/domain. Production sender and delivery acceptance remain separate from local SMTP configuration.

No new environment variables for this reporting implementation. Existing IC Markets/Exness examples are preserved. Risk settings and running trading processes are unchanged. ML remains with the other chat; MetaApi and native Android are deferred.
