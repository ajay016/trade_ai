November 10, 15:44 Dhaka: [ordinal targeting and actual pending replacement](product_ordinal_replacement_20261110.md). All three workers are Listening for signals with tested code loaded. Exness and IC Markets pending replacement, old-reference isolation and final cancellation passed; no filled trades or realized P&L in this test. Risk/lot settings and ML unchanged. No new environment variables.

## Current November 10 recovery acceptance

November 10, 15:08 Dhaka: [actual broker results and recovered workers](product_recovery_pending_acceptance_20261110.md). Both Exness halts were reconciled; all three workers are Listening for signals with tested code loaded. Both brokers passed pending placement/cancellation, independent worker recovery and subsequent market-pair TP1/TP2 closes. Break-even was not demonstrated in that run. All accounts were flat; risk/lot rules unchanged. No new environment variables. Earlier dated runtime observations below are historical.

## Current November 7 — shared Demo/Real pipeline

The product now supports both registered modes through one execution path, with automatic scoped worker-key rollover. [Current implementation, test results and remaining acceptance](product_shared_execution_20261107.md) supersede older demo-only/missing-rollover descriptions below. Risk settings and ML are unchanged; no real-money trade or regular controller restart was performed.

# Local completion plan — November 5, 2026

Owner authorized continuation through local subphases, including controlled demo
tests. Preserve existing risk policies, accounts, reports, ledgers and ML work.
Do not infer live-money authorization from commercial-product requirements.
Owner reports MFA completed and both demo terminals open; verify current state
before broker tests. Credentials must never enter source, docs, logs or Git.

## Local PC

| Subphase | Work and acceptance | Status |
|---|---|---|
| 8.2 UI-1 | Custom design tokens and shared sidebar/navigation on EVERY authenticated panel page; desktop/tablet/phone browser checks | Implemented; operational navigation browser test passed at 390/768/1440px. Initial email-page inheritance omission fixed and retested |
| 8.2 UI-2 | Server-side table search, allowlisted stable sorting, bounded page size, numbered first/previous/next/last pagination with edge/current page windows | Implemented for accounts, customers, reports and incident paging; six database tests passed with 2,550 trades |
| 8.2 UI-3 | Custom-styled database-backed Select2 searches, multiselect, small fixed selects, date/date-range controls, forms, buttons, states and reduced-motion support | Implemented shared components; browser selection/calendar/multiselect passed; further screen rollout below |
| 8.2 UI-4–6 | Apply to account/customer/report/payment/incident lists and operational pages; large-data, role-isolation and browser acceptance | Implemented; 564-test full run found one ambiguous browser locator, fixed with distinct pager labels; all 47 affected UI/table tests then passed |
| 8.4e.2 | Adopt existing reporting terminals into enrollment without duplicate accounts, copying profiles or changing broker/risk identity | Implemented; 41 enrollment/preparation tests passed; both installed demo accounts adopted and returned DEMO_LOGIN_VERIFIED, zero orders |
| 8.4 catalogue | Owner-managed broker/server catalogue; searchable choices; explicit Demo/Real registration and readiness states for both roles | Implemented; three catalogue unit tests plus browser owner/customer flow passed; local catalogue seeded from existing accounts |
| 8.6 hosting UI | Readable machine names, status/capacity/assignments; equivalent CLI for owner actions; no server-per-customer assumption | Implemented hosting setup/name screen+CLI, 28 host/fleet tests and browser flow passed; existing limits retained |
| 8.4f / 8.6c.3b | Secure per-account enrollment, precise configuration and local activation prerequisites | Both dedicated credentials created and both exact-policy manifests passed actual read-only broker preparation. Approval, trusted gateway/collector and activation remain |
| 8.5e | Reconciliation and broker-to-bot attribution acceptance; unresolved evidence remains visibly unresolved | Partial |
| 8.6c.3c / 8.6e–f | Controlled multi-account demo sequences and close/recovery/failure acceptance | Local code/simulation exists; real acceptance left |
| 8.6g / 8.8c | Measured terminal load/latency and integrated local acceptance | Partial |
| 2.1–2.2 | Telegram message/trading-day evidence audit | Separate operational acceptance |

Design: unique product appearance, no Bootstrap/default component palette. Custom
tables and Select2/date/multiselect/button/form styling must use one design system.
Preserve query state across pages; tenant scope must precede filtering/counting.
No client download of thousands of rows for local pagination. Navigation, loading,
empty/error states and important Connect account actions must be obvious.
Example pagination: « ‹ 1 2 3 … 10 [11] 12 … 100 101 102 › ».

Test each subphase, fix failures, update status/commands before moving onward.
Never equate implemented code, simulated tests and actual broker acceptance.
If external evidence blocks one task, continue independent implementation.

## Live server

8.7c–f Windows deployment, private transport/TLS, service identity, monitoring,
backups and recovery; 8.8d–e actual reboot/logoff/load acceptance. Requires selected
hosting/domain. Local infrastructure should follow the same worker topology.
Website account setup is the normal workflow; CLI is an operator alternative.

## Payment + email

8.4d/8.4g Whop and crypto production integration after domain/hosting;
8.3g production billing scheduling/terms; 8.1d/8.8b actual delivery/recovery checks.
No real payment or unattended external email is implied by local UI tests.

ML belongs to the other chat. MetaApi and native Android remain deferred.

November 5 UI checkpoint: 34 browser/home regression tests ran; 31 passed initially. Three stale-navigation/duplicate-header failures were corrected. Targeted reruns passed (9 table/widget/navigation tests, plus the corrected registration/enrollment journeys in the previous run). Custom Select2 AJAX selection and calendar clicks passed in Chromium. Remaining operational/payment list conversions and whole-product acceptance are still pending. No broker orders or risk changes.

8.4e.2 actual checkpoint: both running demo terminals adopted in place, supplied credentials enrolled through hidden prompts into Windows DPAPI storage, both connection checks accepted with DEMO_LOGIN_VERIFIED and orders_sent=0. No risk policies or terminal files changed. Trading activation/acceptance is not implied.

Latest checks: owner MFA CONFIRMED. Both broker enrollments DEMO_LOGIN_VERIFIED. 45 combined UI/table/catalogue tests passed, followed by 3 adoption/multiselect/report browser tests and one hosting browser test. Resource sample: 2 MT5 terminals; approximately 134/139 MiB RSS; not sustained load or execution-latency acceptance. Entry checks still report SUBSCRIPTION_REQUIRED, EXECUTION_LEASE_REQUIRED and OWNER_ENTRIES_STOPPED. No execution configurations were created or enabled.


## November 5 second UI checkpoint

- SQL paging now covers worker fleet, payment quotes/claims/routes, invoice/package
  lists, message delivery/interpreter history, submission intents, preparations,
  configuration history, collection status and saved broker snapshots. Independent
  tables preserve their own page parameters. Large selectors use scoped searches.
- Removed misleading fixed overview connection status; saved capture coverage is
  reported separately from live process/broker readiness. Snapshot queries are
  bounded instead of issuing one query per account.
- New owner Account setup centre (`/controllers/setup/`) and matching read-only
  `product_setup_status` command. A recorded step is never an execution grant.
- Desktop/mobile screenshots inspected. Mobile setup rows stack into cards;
  closed navigation is inert, so invisible links cannot receive keyboard focus.
- Focused checks: 58 payment/report/browser tests, 65 worker/paging/broker-import
  tests, then 6 setup/collection/configuration browser tests passed. Suites overlap.
- Actual product inventory: two assigned/verified demo accounts; neither has a
  subscription, staged configuration, execution approval or message route. Native
  grants and live dispatch disabled; new entries stopped. No broker orders sent.
- These remaining activation steps are local work, not a request for another
  permission and not proof that all local phases are complete. Real multi-account
  broker acceptance still follows configuration and transport/session setup.


## Account setup checkpoint — actual broker reads

- 8.4f: added owner-only Create/reuse account transport credential on configuration
  screen plus `product_account_credential` CLI. Exact single-account scope, no
  channel scope, encrypted server-side secret; repeat clicks reuse it. 21 focused
  configuration checks and 9 credential/setup/browser checks passed (overlap).
- The actual product encryption key was missing. Initialized only
  WEB_WORKER_ENCRYPTION_KEY in ignored web/.env after verifying no previous key,
  credentials or active product workers. Existing trading .env and all risk
  settings were untouched. Both credentials created, no secret displayed.
- The product adapter now explicitly represents multiple linked children within
  a bounded max_active_groups policy. The existing signed owner policy has three
  groups; copied policies retain that limit. Default one-child behavior stays.
  Never setting a nullable capacity override prevents accidental unlimited groups.
- Fixed registered `IC Markets` spelling to select the `ICMarkets` native profile
  while keeping the registered identity fingerprint. Wrong brokers remain rejected.
- Actual manifests for both demo accounts were staged and returned
  ACCOUNT_PREPARED_NO_ORDERS. Numeric risk/volume/age/spread policy fields were
  compared with the signed source and unchanged. Only broker binding/profile,
  account scope and private workspace differ. Source proof/manifests are private
  in data/product_platform/local_setup (excluded from Git).
- No execution approval, subscription, message route or trading start was created.
  Planned gateway https://localhost:8443 is not yet connected/trusted. Prepared
  status is a broker-read result, not readiness to run unattended.
- 91 account/runtime/session/group tests passed. The added full controller test
  covers OPEN + two EXTRA, rejecting a fourth group, later details, TP1, breakeven,
  TP2 and a following signal. Broker effects were simulated. IC Markets alias
  regression passed after correcting the expected wrong-broker exception type.
- SMTP recheck remains SMTP_CONNECTION_FAILED, zero emails sent.


## Local HTTPS transport checkpoint

8.6c.3b transport setup now supports an explicitly configured private CA. Account
workers still require certificate and hostname validation; there is no insecure
fallback and no machine-wide trust installation. The local gateway binds only
127.0.0.1:8443, ignores proxy headers and leaves all execution switches unchanged.
The leaf private key is encrypted with the existing product encryption key. The
CA signing key is not retained. Certificates expire after 30 days; renewal is
currently a stopped-service operator task, not automatic rotation.

Owner Hosting now shows certificate configuration and a create button, with
matching product_gateway_tls init/status/serve commands. A configured certificate
is not a running gateway. Actual local handshake tests rejected an untrusted
certificate and accepted the explicit CA, then returned GATEWAY_DISABLED as
expected. The temporary gateway test process was stopped afterward; no account
worker or legacy demo controller was started, stopped or restarted.

Fresh setup inventory: both existing demo accounts have 4/7 recorded steps:
terminal assignment, verified connection, dedicated credential and staged config.
Subscription, execution approval and message route are not yet configured.
The separate product Telegram session still requires its own interactive login;
the existing demo session is not copied or taken over. These remain actual local
activation/acceptance work. Risk fields and ML are unchanged.


### Separate product Telegram login

An explicit login-only command now exists; it uses only the private product session,
hidden local prompts and the collector lock. It disconnects on success/failure and
does not start collection or trading:

```powershell
.\venv\Scripts\python.exe -m trading_app.services.p2_product_collector login
```

Enter your phone number, the Telegram login code and your Telegram two-step
password if requested, in that terminal only. Success is
PRODUCT_COLLECTOR_LOGIN_READY_NOT_STARTED. The Message inbox screen shows these
steps. This interactive login has NOT been performed by the agent; no Telegram
code was requested. Eight mocked collector/login/outbox tests passed. Actual
login is the remaining operator input; do not copy the old controller session.


## Final integrated verification — November 5

- Complete isolated PostgreSQL + Chromium product suite: **573 tests passed** in
  337.072 seconds. Includes sidebar/owner/customer navigation, phone/tablet/desktop,
  server paging, account setup, encrypted credentials, TLS/HMAC and failure paths.
- Account adapter/controller/session/runtime/transport suite: **65 tests passed**
  in 40.433 seconds. Includes consecutive OPEN/EXTRA and targeted management.
- Product collector login/publisher/outbox suite: **8 tests passed** in 0.151 seconds.
- Django system check passed; migration check reports no changes.
- Actual Exness and IC Markets preparation: ACCOUNT_PREPARED_NO_ORDERS.
- Actual local HTTPS: untrusted CA rejected; trusted connection returned
  GATEWAY_DISABLED. Test gateway stopped afterward. No broker orders sent.

Earlier failed checks in this turn were fixed and rerun: ambiguous pagination
browser locator, Python3.13 certificate Authority Key Identifier requirement,
and a misspelled test selector. This final suite is the current code evidence.
Suites overlap; do not add their counts as unique coverage. Passing tests do not
prove all possible broker outcomes or replace the real multi-account acceptance.


## Whole-panel replacement - November 5 (8.2 R1-R4)

Completed locally: new graphite/violet identity, shared compact navigation, six-account overview preview, bounded desktop forms, matching Select2/date controls, table serials and 10-row defaults. Maintenance admin also has the product shell. See [product_ui_redesign_v2.md](product_ui_redesign_v2.md) for scope, screenshots and validation.

The 576-test full run passed 573 tests; the three failures were stale interface expectations. Updated those expectations and reran all 18 affected/related tests successfully. Desktop/tablet/phone screenshots inspected. No schema changes detected. Trading, risk and ML unchanged. Actual multi-account acceptance, hosting and external payment/email dependencies remain as listed in product_remaining_work.md.


## Owner reference redesign - November 5 (8.2 R5-R7)

The owner supplied their eSIM panel as the design reference. The eSIM repository
was inspected read-only. SignalDesk now uses its inset shell, rounded row-card
tables, muted header bands, filter surfaces, separate pagination cards, restrained
spacing and custom controls. Glacier blue is the default; the original graphite/
lime combination is preserved under Appearance > Reference lime. Theme selection
is browser-only and never changes trading settings. Current tests and screenshots
are recorded in product_ui_reference_redesign.md. Earlier UI colours are historical.


## 8.2 R8 - shared section repair and palette
Removed the global table-containing-panel reset. Report cards now have distinct summary, positions and history sections. Replaced Glacier with Ivory jade and retained Reference lime. Six targeted tests and all 72 broader regression tests passed; current regression evidence and screenshots are in product_ui_reference_redesign.md. No trading, risk, ML or broker-state changes.


## 8.2 R9–R10 — filters and populated-page review (November 6)
The current Ivory jade palette is unchanged. Full-width report filters and
Select2 were repaired, followed by a populated inventory covering workspace,
operational, maintenance and authentication screens at 1440/768/390px. UI fixes
and validation are recorded in [product_ui_audit_20261106.md](product_ui_audit_20261106.md).
This updates local UI acceptance only; broker/deployment acceptance remains separate.


### November 6 update — owner Telegram connection (8.6c.3b)

The owner can complete Telegram sign-in at **Operations → Telegram connection**
(/controllers/telegram/), including phone, login code, optional two-step password,
retry and status. The owner guide describes the screen. Real Telegram sign-in
still requires the owner's private input in the browser. Product account activation
and controlled broker tests follow separately.


Phase 8.2: Remaining panel layouts and scoped browser coverage are documented in [product_panel_layouts.md](product_panel_layouts.md).
