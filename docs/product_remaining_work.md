# Product checklist

Current repair status: [November 9 local continuation](product_local_repairs_20261109.md). This is the current list; all dated snapshots below are historical.

## Completed local implementation

- L1a / 8.2, 8.4f: personal accounts separated from explicit customer/fleet workspaces.
- L1b.1 / 8.1: maintenance user creation requires email.
- L1b.2 / 8.1, 8.2: MFA backup-code generation, lost-device recovery, session revocation and replacement enrollment.
- L1c / 8.4f: admin-managed broker names; each account holder enters their own exact server/login/password.
- L2a / 8.4f: global expiring draft identity reservations and verified identity protection.
- L2b / 8.5e: Demo/Real collection and attribution parity with exact identity/mode validation.
- L3a / 8.6d–f: evidence-based per-account runtime status, unknown/stale states and useful next actions.
- L3b / 8.6f: bounded background account recovery; completion rechecks current intent and launch gates. Isolated regression results are recorded in the continuation document.
- L4a / 8.5e, 8.6g: independent account-state pagination and searchable fleet selectors, including account 301.
- L4b partial / 8.5e, 8.2: trade/cashflow filters, coverage in exports and usable maintenance billing lists. Accounting rows are explicitly not called completed trades.

## Local PC — left

| Repair / existing phase | Remaining implementation | Separate acceptance |
|---|---|---|
| L4b / 8.5e | Evidence-backed completed position/allocation and channel-signal outcome views; retain unknown attribution where evidence is absent. | Reconcile available private historical evidence and verify collection coverage/age. |
| L5 / 8.6c.3c, 8.6e–f, 8.8c | Fix only defects discovered by the controlled broker sequence. | Fresh multi-account entries, management, closes, uncertain sends and recovery with actual broker evidence. Not performed while trading must remain uninterrupted. |
| L6 / 8.6g, 2.1–2.2 | Capacity changes only if measurements require them. | Sustained terminal/dispatch load and retained Telegram trading-day/message audit. Passing product tests does not finish this audit. |

Immediate next implementation: L4b outcome evidence/reporting, before calling the report layer complete. Local automated repairs do not establish real-account or deployed acceptance.

## Live server — left

8.7c–f / 8.8d–e: blank Windows host provisioning, service identity, TLS/private networking, backups/restore, alerts, logoff/reboot and deployed recovery/capacity acceptance. Requires the selected host/domain.

## Payment + email — left

8.4d/g / 8.3g: Whop + crypto production acceptance and billing scheduling after hosting/domain. Production sender and delivery acceptance remain separate from local SMTP configuration. No new environment variables are required by this repair batch.

ML stays with the other chat. MetaApi and native Android remain deferred. Risk policies and running trading processes are unchanged.

## Historical checkpoints

**Historical baseline — November 9 audit:** [findings and phased repair plan](product_full_audit_20261109.md). Local implementation is **not fully complete**: personal/customer account separation, admin email creation, Demo/Real reporting, global provisional identity handling, accurate status contracts, fleet pagination and MFA recovery need repair/completion. The audit restored isolated PostgreSQL 55438; all 649 existing product tests and four additional audit tests passed. Some audit tests reproduce defects rather than certify desired behaviour. No fixes or operational changes were made. Follow repair batches L1–L6 under the existing phases, separated into Local PC / Live server / Payment + email. Earlier snapshots below are historical, not the current next-step list. Risk settings and ML are unchanged.

**November 8 latest:** [clean-base acceptance](product_clean_base_acceptance_20261108.md). Owner Exness, owner IC Markets and customer Exness were added through the panel with separate terminals, verified and activated. All three were listening at the final check; zero sends and unchanged risk/lot policies. Global duplicate rejection, customer isolation and trial capacity were checked in the actual browser. Final suites passed 11 native + 63 product + 4 status/browser tests. **Next local implementation (8.6f):** fix whole-process-tree cold-terminal recovery and execution-host lifetime separation; two accounts needed explicit terminal recovery after the development web process tree exited. Fresh-market fill/management acceptance remains 8.6c.3c/8.8c. Earlier snapshots below are historical.

**Current:** [shared Demo/Real execution, automatic key rollover and remaining acceptance](product_shared_execution_20261107.md). Earlier dated snapshots below describe their own test windows.

## Current local status — November 7

For the next implementation and release gates, follow the [roadmap after the live-trading audit](p2_product_platform_plan.md#november-7--roadmap-after-the-live-trading-audit). Customer-entered servers, verified account mode and shared execution are now implemented. Continue market-open broker acceptance and measured capacity. Preserve the approved trading rules throughout.

**Earlier checkpoint (not a fresh account-status reading):** [account workflow and acceptance results](product_account_self_service.md). **Local PC:** 8.4f and 8.6c.3b self-service demo activation works from the panel. 8.6c.3c / 8.8c passed a two-account real-demo open and close on newly provisioned terminals. Original accounts are disabled and flat. Remaining operational work is the trading-day audit, unresolved historical attribution and sustained host capacity/failure testing. **Live server:** deploy and verify 8.7–8.8 on actual Windows hosting. **Payment + email:** Whop/crypto settlement and production delivery remain separate.

## Earlier checkpoints

Current continuation and full UI requirements: [product_local_completion.md](product_local_completion.md).
Owner has reported MFA completed and authorized controlled demo tests. Earlier
NOT_ENROLLED / zero-terminal observations below are historical, not fresh status.

This is the current concise checklist. Older dated checkpoints remain historical.
**The multi-customer product is not yet ready for unattended customer trading.**
The existing owner demo controller is separate and was not restarted or modified
by a product command during this continuation.

## Current November 6 decision and verified local state

- **8.4f:** Active root-owned MT5 accounts are automatically eligible on billing grounds, with no plan, paid invoice, expiry or subscription slot requirement. Registration and dispatch use the account owner's role, not the operator viewing the screen. Customers and staff-only users retain the normal billing gates. Broker identity, account capacity on the Windows host, approvals, risk checks and disabled-account restrictions still apply.
- **8.6 original Exness console:** Operations → Exness Telegram demo controller now provides Start, Stop, Restart, read-only recovery, advancing heartbeat, private retained messages, incident diagnostics and day coverage. Local process and browser acceptance passed. Actual read-only recovery passed. No real trading Start or Restart was performed.
- **8.6c.3b:** Both installed terminals passed identity and exact-policy preparation. Both owner accounts now have reviewed live signal routes, approvals and private exported manifests. The product Telegram session is connected. Native authorization and live dispatch remain switched off; new entries remain blocked. Recorded setup is separate from a running gateway/supervisor or observed fill.
- **8.5e / 8.6g / 2.1–2.2:** The 31-day Exness capture contained 294 deal rows. Twelve trading rows still lack a verified ledger link. IC Markets returned one deal row. Both had zero open positions at capture. Two terminals were measured at idle, without a production load/capacity claim. Eight previously audited dates plus October 30 give nine distinct dates with evidence, not nine clean passes.
- **Remaining:** A controlled order-enabled two-account session, real fill/close/restart/uncertain-result acceptance, sustained loaded-terminal measurement, ten-day trading audit, and live-host/domain/payment/email acceptance. No public plan is required to test the owner's accounts. Use the newer checkpoint above instead of the historical connection/subscription statements below.

**Latest two-account check:** Exness product recovery passed. IC Markets product recovery identified its terminal Algo Trading switch as off. Both checks sent zero orders. Publisher validation passed twice for two routes and reused the same credential. [Acceptance evidence and limits](product_demo_console_acceptance.md).

## Local PC

### Implemented and tested in this continuation

| Phase/subphase | Completed component | What this means |
|---|---|---|
| 8.2 R5–R10 | Owner-reference layout, inset sidebar/header, card-row tables, theme presets, repaired mixed-content section cards, readable report values, custom controls and responsive maintenance/customer/owner screens | Current implementation and verification are recorded in product_ui_reference_redesign.md and product_ui_audit_20261106.md; replaces the previous visual iteration |
| 8.1c / 8.4e.2 | Owner MFA confirmed; Exness and IC Markets terminals adopted and protected credentials verified | Both DEMO_LOGIN_VERIFIED; zero orders or duplicate accounts |
| 8.6e, local execution path | Owner Close all UI/CLI, signed per-effect grants, durable native close/cancel and broker-history confirmation | Covers manual + bot demo exposure; real acceptance remains |
| 8.6f, local recovery/closure components | Read-only unknown-close proof, independent closure-only worker for stopped accounts, bounded same-host recovery after supervisor loss | Command-specific leases prevent normal trading; unresolved evidence blocks replacement; no PID adoption or unknown-send retry |
| 8.6g, resource-measurement component | Owner CPU/RAM/handle measurement screen, bounded OS-only sampler and equivalent CLI | November5 sample: two MT5 processes; no sustained capacity or trading-latency claim |
| 8.6c.3b / 8.4f | Exact account policy review, read-only prepare, approval/export/revoke screen and CLI | No defaults, no automatic policy migration; full manifest changes block launch |
| 8.6d.2 | Read-only reconciliation / resume check and durable result | Verifies saved execution evidence, preserves open trades, retires an orphan record only after OS-lock and broker checks; leaves stopped |
| 8.5e, bot attribution portion | Customer-specific ledger-to-broker deal links and report filters | Matching identity/tickets/position/side/volume prove a bot link; unmatched rows stay unknown |

Existing local components remain: Django/PostgreSQL/custom User, responsive
customer/owner pages, subscription/trial/calendar accounting, capacity placement,
read-only account observers, scoped HMAC transport, account-native adapter,
serial message execution, isolated process supervision and owner lifecycle requests.
Local tests are not real broker acceptance or production acceptance.

### Left

UI redesign and local acceptance details are tracked in [product_local_completion.md](product_local_completion.md). Product setup records can now be inspected at `/controllers/setup/`; they do not imply execution readiness.

| Phase/subphase | Remaining work | Dependency / status |
|---|---|---|
| 8.6 owner controller controls — first local implementation | Operate the original Exness Telegram demo controller from the owner panel: start, confirm an advancing heartbeat, inspect the last signal and halt cause, request stop and confirm exit, run read-only recovery, then start again separately | Owner screen and lifecycle handling implemented. Browser and isolated process tests pass, including duplicate prevention, graceful restart and failed recovery. Actual trading-session lifecycle acceptance remains; the real original controller was left stopped. |
| 8.6c.3b / 8.4f actual activation | Separate Telegram collector login, approval and entitlement setup | Both credentials and manifests now exist; both actual broker preparations and local HTTPS handshake passed. No approvals/routes/subscriptions yet; execution remains inactive |
| 8.6e / 8.6f acceptance | Real broker acceptance of closure-only workers, unknown-send reconciliation and same-host recovery | Local components implemented; product activation, controlled broker tests and actual Windows reboot/service tests remain. Unknown outcomes without broker proof stay blocked. See product_emergency_recovery.md |
| 8.5e remaining | Real customer attribution acceptance and additional evidence for unknown/manual rows | No manual origin is inferred from an unmatched bot ledger |
| 8.6c.3c / 8.8c | Real multi-account demo sequences, management, partial fills, failures and lifecycle acceptance | Controlled demo tests are authorized; collector login and account activation remain prerequisites |
| 8.6g remaining | Sustained loaded-terminal measurements and signal-to-submit latency per Windows node | November5 sample found 2 running MT5 terminals (~134/139 MiB RSS). Sustained measurements still require configured account workers and test signals; this sample is not capacity proof |
| 2.1–2.2 | Telegram operational trading-day/message audit | Separate acceptance evidence; product tests do not add trading days |

## Live server

### Completed locally

Host/slot registry, capacity-aware placement, account isolation, foreground
supervisor, signed-request interface, local backup/restore and readiness tests.
Windows MT5 hosting remains selected; customers are assigned to available node
capacity rather than requiring one purchased server per customer.

### Left

- **8.7c–f:** Windows VPS provisioning/service identity, private network/TLS,
  secret protection, release deployment, monitoring/alerts, backups and recovery.
- **8.8d–e:** real server acceptance including Windows reboot/logoff, isolation,
  account load, failure recovery and external end-to-end operations.
- Finalize hosting/domain. No server has been provisioned by this continuation.

## Payment + email

### Completed locally

Subscription/trial/grace/capacity accounting, manual crypto-payment workflow,
email configuration/diagnostics and owner/customer screens.

### Left

- **8.4d / 8.4g:** Whop approval/integration, real payment callbacks and crypto
  receiving/payment verification acceptance after domain/hosting are finalized.
- **8.3g:** production billing scheduling and final commercial payment terms.
- **8.1d / 8.8b:** actual email delivery/recovery acceptance; SMTP configuration
  alone is not proof that messages are delivered. November5 recheck returned
  SMTP_CONNECTION_FAILED, with zero emails sent.

## Separate / deferred

ML belongs to the other chat and is untouched. MetaApi remains deferred. A future
native Android app is separate from the responsive Django website.

Commands: [product_account_configuration.md](product_account_configuration.md),
[product_account_runtime.md](product_account_runtime.md),
[product_platform_commands.md](product_platform_commands.md).

Current November5 actual setup: both demo terminals assigned and verified; owner
MFA confirmed. Both have dedicated encrypted credentials and exact-policy manifests that passed
read-only broker preparation. Neither has a product subscription, execution
approval or enabled message route. Product native/live flags remain
false and entries are stopped. The setup centre exposes these facts explicitly.
These are local activation tasks still left; tests cannot replace actual broker
acceptance. No risk policy or ML change was made.

Earlier November4 integrated results (513 product / 120 account / 32 focused,
overlapping suites) remain historical. November5 current tests and actual
connection evidence are recorded in product_local_completion.md. The earlier
NOT_ENROLLED/zero-terminal observations no longer describe current setup.

Local HTTPS was initialized and tested without enabling orders; its test process was stopped. Certificate renewal/service supervision and interactive collector login remain.

Latest integrated verification: 573 product tests, 65 account-runtime tests and 8 collector tests passed (overlapping suites). Django checks passed, no missing migrations. No actual orders were sent.


### November 6 update — owner Telegram connection (8.6c.3b)

The owner can complete Telegram sign-in at **Operations → Telegram connection**
(/controllers/telegram/), including phone, login code, optional two-step password,
retry and status. The owner guide describes the screen. Real Telegram sign-in
still requires the owner's private input in the browser. Product account activation
and controlled broker tests follow separately.


Local UI continuation: see [product_panel_layouts.md](product_panel_layouts.md) for the page-by-page redesign and responsive card measurements.

## November 7 customer onboarding and worker evidence — current checklist

**Local PC — completed in code.** 8.4f / 8.6c.3b supports entering a broker server alongside the catalogue, provisional registrations across customers, exclusive binding after login proof, separate read-only Real verification, broker capabilities and owner-reviewed broker-wide policies. 8.6c.3c / 8.6e–f isolates unavailable routes, tolerates a healthy observer's scheduled refresh and supports explicit approval renewal under the existing account key. Publisher subscriptions refresh separately from account workers. 8.5e shows per-account decisions, rejection reasons, recorded TP allocations and management outcomes. Older receipts without a recorded decision remain distinguishable.

**Local PC — left.** 8.6c.3c / 8.6e–f / 8.8c need actual newly entered broker acceptance, interrupted delivery/recovery with positions open and verified multi-account management. Real order grants, worker execution, reporting/recovery and emergency closure have no approved real-money release. Rotation across the account transport key expiry is a separate operation. 8.5e still needs account-scoped signal evidence. A fresh check found 50 unattributed trade accounting rows, all matched to actual broker history. Thirty-eight tickets also occur in isolated acceptance ledgers with different product account IDs; none qualified for import. The earlier 12-row count described an earlier capture. 2.1–2.2 needs a tenth observed date and review of unresolved outcomes. Rebuilding the eight frozen days reproduced their verdicts. October 30 had 146 messages, 51 actionable, 50 with live receipts, 21 filled allocations, and 19 instructions explicitly recorded as SESSION_NOT_ACCEPTING_ORDERS. Their receipt is proven. The audit now distinguishes that block from an unexplained missing outcome. 8.6g requires sustained *loaded* terminal capacity and latency measurements. Full local acceptance is open.

**Live server — left.** 8.6g / 8.7–8.8 needs a blank Windows host, a trusted terminal source and server directory, unattended setup and reboot/logoff recovery, production TLS, backups, monitoring and measured capacity. No third broker or blank-host acceptance is claimed.

**Payment + email — left.** 8.1 / 8.3 / 8.4 production delivery and renewal, Whop and crypto settlement require the final domain, hosting, provider approval and delivery tests. ML belongs to the separate workstream.

Next planned test is 8.6c.3c / 8.6e–f, connecting a newly entered server through the deployed host and checking overlapping signal, protection, expiry and recovery sequences on two accounts. Broker execution requires a separate test window. Remaining verification also includes key rotation and attribution.


**Validation on November 7.** The full 608-test Django/PostgreSQL suite passed in 721.379 seconds. The final 91 targeted tests passed, including a populated, filtered signal history at 390, 768 and 1440 pixels. The 129-test controller regression suite passed. Later focused suites passed for the account adapter (20), publisher (6), runtime (15), message delivery (5) and evidence audit (6). Counts overlap. Django checks and migration drift checks passed. Four migrations were applied to the local product database. The local website recognized the new signal history URL and redirected an anonymous visitor to sign-in.

Read-only checks on the already-running MT5 terminals confirmed USD hedging demo accounts with XAUUSDm at Exness and XAUUSD at IC Markets. Each had zero open positions and zero pending orders. No trading session was started or restarted, no orders were sent, and no account risk rules were edited. The detailed October 30 signal report and deal comparison stay in ignored local acceptance storage.

## Shared MT5 base acceptance — November 7 (current)

**Local PC, completed.** 8.4f / 8.6c.3b now supports one registered MT5 installation for multiple brokers. New accounts get isolated portable folders. A supported English-language terminal searches its own broker directory for the exact server. 8.8c Chromium acceptance used a fresh database, an admin's Exness account and a customer's IC Markets account, and the same signed-out base. Both verified and both passed read-only terminal-permission setup/reconciliation while flat. An execution-disabled host refused each Activate request. Three-account isolation and a 300-account consecutive-signal simulation are separate from real broker fills. The shared base and the two current, exact-server policies were pinned on the local host with identical settings digests; no account was activated.

**Local PC, still open.** 8.6c.3c / 8.6e–f still require a session with execution enabled to prove fresh overlapping orders, account-local failure and recovery while positions are open on these installations. Existing prepared-terminal demo acceptance remains valid for its original scope. A new broker requires MT5 directory resolution, a compatible verified gold contract/clock, and an exact policy or an explicitly published compatible shared default. Real login verification is available; real-money order dispatch remains gated. 8.5e still has historical deal rows without account-bound signal provenance. 2.1–2.2 has nine dates with evidence; the tenth day and exception review remain outstanding. 8.6g sustained *loaded* capacity and latency remain open.

**Live server.** 8.6g / 8.7–8.8 need blank-host deployment, Windows service identity, reboot/logoff, build upgrades, monitoring, backups, remote-host placement and measured load. Only this Windows PC and this English MT5 build were tested.

**Payment + email.** 8.1 / 8.3 / 8.4 production email, billing renewals and Whop/crypto settlement remain pending the domain, hosting and provider acceptance.


8.6g measurement: 25 samples were taken per idle terminal over two minutes in the isolated installation. Peak working set was 137.64 MiB for Exness and 167.23 MiB for IC Markets. CPU time over the sample was 3.59 and 0.08 seconds respectively. The Operations resource screen now reports receipt-to-first-entry-attempt timing for new account deliveries. It excludes missing or inconsistent clocks and does not claim a broker fill, live throughput or a safe customer limit.

Final release checks: **619/619 product tests passed**, 132 controller regressions passed, and the additional three-account isolation/timing regression passed. The separate clean browser run verified no inherited login database and matching executable hashes before both logins. The retained Telegram journal still ends on October 30, with nine audited activity dates.


## November 7 continuation — fresh terminals and worker recovery

Current results and remaining gates: [local acceptance](product_local_acceptance_20261107.md).
8.6e–f now has actual flat-account crash/recovery evidence on both newly created
Exness and IC Markets terminals, plus customer Disable/Activate while the peer
kept running. The order-enabled acceptance run stopped at STALE_QUOTE on both
brokers (about 14 hours old); it sent no orders. This is not a missing owner
permission. The original controller stayed stopped; complete settings matched
both original policies. The full local release is still open until fresh-quote
order/management/failure acceptance, loaded capacity, attribution and the trading-day
audit are complete. Real-money execution remains gated. ML was not touched.

Expanded controller sequences found and fixed a lost management reply causing an
unnecessary halt despite an observable broker effect. Exact effect/history is
now checked before halting; unconfirmed sends remain blocked and are never
blindly repeated. The owner timing page excludes malformed historical timestamps.


Final November 7 continuation verification: 620 product/browser tests passed,
130 account-worker/controller tests passed, 107 management tests passed, and seven
preflight tests passed. Counts for focused suites overlap these totals. Django
checks passed, no migration drift. Actual isolated broker test evidence is in
`data/product_platform/acceptance/acceptance_demo_20261107_120628_95064a/result.json`.
Both workers recovered independently and customer Disable/Activate preserved the
peer; both stale quotes blocked order acceptance. Original desired-running controls
and final MT5 process counts were zero; both copied settings objects exactly
matched original policies. No orders, risk edits, ML changes or `.env` changes.
