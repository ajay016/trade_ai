# Product audit and repair plan — 9 November 2026

**Audit only. No application fixes were implemented. Local implementation is not fully complete.**

This review followed the requested order: engineering review, QA review of owner/customer/public/maintenance pages and reports, then an engineering repair plan. Existing colours, risk policies, lot overrides and ML were not changed. No operational account, subscription, terminal or controller was created, stopped, resumed, restarted or reconfigured. No orders were sent by this audit.

This dated report supersedes earlier statements that only market-open testing remains. It does not supersede the approved trading rules or authorize implementing the repairs.

## 1. Verification and boundaries

| Check | Result | What it establishes |
|---|---|---|
| Isolated PostgreSQL on port 55438 | Restored successfully after interrupted shutdown recovery | Product tests can run independently of operational PostgreSQL on 5432. No operational schema migrations were run. |
| Product regression suite | **649 tests passed**, 654.570 seconds | Existing authentication, billing, reporting, worker/gateway, lifecycle and browser contracts pass their existing tests. Some contracts are outdated; passing them does not resolve the findings below. |
| Existing populated UI inventory, included in those 649 tests | **228 renders: 76 role/page cases at 1440, 768 and 390px**, zero recorded layout assertion issues | Covers owner/customer/public routes and registered maintenance lists/detail forms, populated tables, long labels, invoices, receipts, incidents, filters, named controls and card alignment. |
| Additional page inventory | **1 test passed**, 56.406 seconds; 162 render checks | Adds empty states and account lot/delete/signal and legacy-controller screens. Includes two JSON endpoint cases; those are not HTML page checks. Customer probes against owner routes and another customer's accounts returned 403/404. |
| Additional populated/settled-layout audit | **1 test passed**, 31.199 seconds; 33 renders | Worker detail and populated account/report/payment pages render at all three widths. The mobile drawer is fully hidden after its transition. |
| Real-account reporting reproduction | **1 test passed**, 0.160 seconds | Reproduces a defect: synthetic real accounts are omitted by fleet reporting and direct collection rejects them before any broker access. |
| Maintenance Add user reproduction | **1 test passed**, 1.398 seconds | Reproduces a defect: the admin add form saves a user with an empty email even though sign-in requires email. |
| Selected offline native/controller regressions | **136 tests: 133 passed, 3 failed**, 212.866 seconds | Fake-broker account runtime, Demo/Real modes, consecutive stream, entry linking, stale/expired management and quote retry checks. The three failures are detailed in A10; the suite is not recorded as green. |
| Follow-up investigation of those three failures | **3 audit tests passed**, 4.968 seconds | Confirms broker-applied/lost-response cases resolve from evidence without duplicate effects or wrong-target changes. Existing tests were not edited. |

The four extra audit tests are not part of the 649 count. Render counts overlap and must not be presented as distinct pages or tests. The first inventory's missing-worker 404 was a deliberately incomplete fixture; the subsequent populated worker page returned 200. The aggregate activity endpoint's 400 without account IDs is an invalid request, not a broken page. Early screenshots captured a moving mobile drawer; a settled-state rerun disproved persistent overlap. These are excluded from the defects.

Tests use disposable databases (`test_product_templates` and `test_product_audit_20261109`) and synthetic users. Browser broker actions in the regression suite are mocked. Operational reads used an explicit PostgreSQL READ ONLY transaction. Screenshots and detailed private evidence remain under `data/product_platform/audit_20261109/` and `data/product_platform/browser/full-ui-audit/`, both generated local artifacts.

The live public homepage, login and registration pages were also inspected through the in-app browser. Authenticated workflow review used isolated test sessions, not borrowed production cookies or an MFA bypass in the operational service.

**Not performed:** real-money trades, new demo orders, live failure injection, changing production users/MFA, sending payment or email messages, Windows reboot/logoff, a sustained hundreds-of-terminal load test, or a fresh channel-message-by-message trading-day audit. No claim is made that every possible execution failure or every interaction state has been tested.

## 2. Confirmed findings

### A01 — High: real accounts do not have the same reporting pipeline

- `web/reporting/fleet_collection.py:40` selects only demo accounts.
- `web/reporting/collection.py:36` rejects a non-demo worker for report collection.
- `web/reporting/attribution.py:48`, `:52` and `:67` restrict product attribution to demo identity and a `product_demo:` ledger scope.
- The isolated reproduction confirmed that a real-account fixture produces `NO_REPORTS_DUE`, with no collector call; calling collection directly raises validation before MT5 access.

**Impact:** the shared execution pipeline does not imply complete Demo/Real product parity. A real account can have trading code but lack automatic balances/deal reporting and bot attribution. This is implementation work, not merely waiting for the market to open.

**Repair:** use the verified account mode throughout reporting, preserve exact identity and ledger binding, and support the corresponding live ledger format. Do not simply remove the checks. Test identical synthetic Demo/Real captures, wrong-mode/identity/ticket evidence and cross-account ticket collisions. No real-money trades are needed for these code tests.

### A02 — High: personal account pages and platform administration share the wrong default scope

- `web/trading/models.py:58` returns every account for a superuser.
- Personal overview/accounts/report paths reuse that scope (`web/accounts/views.py`, `web/portal/views.py:737`, `web/reporting/views.py:15`).
- The owner browser fixture showed Alice's account, Bob's account and the owner's account together, under a flow that includes **Your accounts**. Cards lack a clear customer-owner discriminator.
- `web/portal/templates/portal/customers_table.html` has subscription/extension actions but no customer-account drill-down. `web/portal/urls.py` has no customer-detail/accounts route.

**Impact:** the admin cannot cleanly separate personal trading from managing customers. Similar account labels increase wrong-account operational risk. This is not evidence of customer-to-customer disclosure: the tested customer isolation probes passed.

**Repair:** make personal pages default to `owner=request.user`; add an explicitly labelled administrative customer workspace with account counts, account links, reports and authorized operations. Preserve legitimate platform-wide admin access through explicit scope selection. Carry that scope through filters, exports, totals, pagination, option searches and action confirmations. Include two admins and multiple customers in tests.

### A03 — High: the maintenance Add user form can create an unusable email-login identity

- `web/accounts/admin.py:18` subclasses Django's UserAdmin and customizes change fieldsets but not add fieldsets.
- `web/accounts/models.py` requires a unique email; `web/accounts/backends.py:7` authenticates by email.
- The actual generated add form has no email field. The isolated audit submitted it successfully and saved `email=''`.

**Impact:** a newly admin-created user cannot use the normal email sign-in as intended. Another empty-email creation can collide with uniqueness. This is unrelated to whether the project uses a custom model: it does use the custom `accounts.User`.

**Repair:** align maintenance creation with the product identity service, require and normalize email, handle duplicate errors in the form and define verification/invitation state. Test add → sign in → MFA/verification, duplicate casing, disabled users and repeated submissions. Preserve existing user IDs and credentials.

### A04 — Medium: global uniqueness is enforced at verification, but not across unverified drafts

- `web/trading/services.py:57` checks a globally verified fingerprint, but the pending-fingerprint check is restricted to the same owner.
- `web/trading/tests.py:72` deliberately permits two customers to create drafts with the same pending fingerprint.
- Verified identities do have a database uniqueness constraint. `web/operations/enrollment.py:166` also handles broker-label aliases when checking a verified server/login. Do not remove these protections.

**Impact:** the requested rule that the same brokerage account must not be added by two users is not fully met at registration. This review did not demonstrate two verified workers trading the same identity.

**Repair:** design a global provisional identity claim with verification, expiry and recoverable conflict handling. An unverified malicious draft must not permanently reserve someone else's account. Test simultaneous registrations, normalization, broker aliases, expiry/retry and eventual unique verified binding.

### A05 — Medium: screens and APIs contradict the implemented worker state

- `web/accounts/views.py:45`, `:145`, `:162` and reporting responses return hardcoded `execution_connected=False`; root status also returns `controls_enabled=False`.
- `web/operations/readiness.py` permanently describes the broker bridge as pending and includes native-app acceptance as a release blocker, although native apps are deferred separately.
- `web/portal/templates/portal/home.html:2` says broker execution is not connected regardless of the system's configuration.
- `account_operations.html:17` and `:41` say trading integration is pending, despite separate implemented account-runtime controls.
- `account_steps.html:62` shows entry readiness only for `DEMO_LOGIN_VERIFIED`, excluding a verified real account.

**Impact:** users cannot reliably distinguish a running process, a healthy broker connection, listening for signals, execution authorization and production acceptance. A false constant is not an adequate status model. Some endpoints are intentionally read-only; their response must describe that endpoint's capability without incorrectly describing the whole system.

**Repair:** define one evidence-based account status contract; show observed time, account/owner, requested versus observed state, precise blocker and appropriate next action. Separate observer controls, trading controls, historic legacy-controller controls and production readiness. Keep unknown/stale states honest. Test each state and both account modes in UI and API.

### A06 — Medium: fleet status and some administrative choices silently stop at small limits

- `web/reporting/views.py:146` builds account status cards from only the first 100 accounts. Event pagination does not paginate that separate state collection.
- `web/portal/views.py:281` and `:282` use only the first 25 demo accounts/streams for the replay screen. Preparation choices also have 25-record slices around `:559`.

**Impact:** a fleet of 100–300 accounts cannot be fully inspected or operated through these particular lists. This does not prove that the trade dispatcher itself has a 100-account limit.

**Repair:** provide authorized server-side option search and separate pagination/counts for fleet status, with explicit filters and total coverage. Test 301 accounts, duplicate labels, owners, query counts and the last page; do not load every account into one dropdown.

### A07 — Medium: reports still have attribution and presentation gaps

- The read-only operational snapshot contained 38 trade accounting rows with unknown origin: 18 for the IC Markets account and 20 for the owner's Exness account. The additional two unknown rows were cashflows, not trades. The customer Exness account had a deposit row and no stored trade rows.
- These are retained accounting records, not 38 completed trades, not today's trade count and not proof of missed Telegram instructions.
- The newest capture windows returned `COVERED_ACCOUNTING_MATCHED`, but those small windows do not certify the entire history or its bot origin.
- The overview equity section is a permanent unavailable placeholder (`workspace.html:3`), not an implemented reconciled equity chart.
- One account's saved snapshot was older than the UI's 120-second threshold while its process was fresh. This is a correctly distinguished stale snapshot, not proof of a controller crash; collection cadence and coverage still need operational acceptance.

**Repair:** match only evidence-supported account/ticket/position records; keep genuinely unprovable rows unknown. Add report views separating cashflows, broker deals, completed position/allocation outcomes and channel-signal outcomes. Either implement a proven equity history or label its absence explicitly. Preserve currency separation and include coverage/age in exported reports.

### A08 — Medium: customer MFA recovery is not a complete panel workflow

- Enrollment and verification exist for both roles.
- The profile page is informational; it has no lost-authenticator recovery or reset workflow.
- The exposed `root_mfa` command calls the owner-only enrollment function. No customer recovery-code flow or audited customer reset screen was found in the reviewed routes.

**Impact:** a customer who loses the enrolled authenticator does not have the requested complete software-operated recovery path. A password reset alone must not bypass MFA.

**Repair:** implement a deliberate recovery policy with protected recovery codes or verified, audited assistance, session revocation and re-enrollment. Test lost-device, replay, throttling, cross-user attempts and revoked sessions. Do not weaken existing MFA to make this convenient.

### A09 — Low/medium: presentation and documentation still expose old development assumptions

- The customer account detail shares an **Owner workspace** eyebrow.
- Subscription access timestamps can appear as raw ISO strings rather than the consistent formatted times used elsewhere.
- Maintenance accounting lists display raw object IDs and often lack useful customer/date/status columns or search. Populated pages fit the viewport, but fitting the viewport is not the same as being operationally useful.
- Some operations return normal POST/redirect pages while account/Telegram controls use asynchronous progress. The distinction is not consistently communicated.
- The current checklist still called 8.6f cold recovery the next implementation after later work had already implemented it; newer known gaps were absent. Several files prepend and append competing “current” sections.

**Repair:** retain the accepted colours and layout language, fix role labels and date formatting, improve maintenance findability, and standardize progress/error receipts. Publish one current completion matrix that separates implementation, isolated tests, broker acceptance and deployed acceptance. Link historical snapshots rather than presenting them as current instructions.

### A10 — Medium: three old controller regressions still require a halt after broker-confirmed effects

The separate 136-test native suite failed these existing tests:

1. `test_p2_controller_stream.ControllerStreamTests.test_uncertain_management_close_pauses_execution_without_duplicate_close`
2. `test_p2_controller_stream.ControllerStreamTests.test_uncertain_sl_modification_pauses_execution_without_resending`
3. `test_p2_entry_linking.EntryLinkingTests.test_lost_details_ack_does_not_retarget_or_retry_after_restart`

The fixture at `tests/test_p2_management_execution.py:31` changes the fake broker position/history first, then raises a lost-response exception. `native_broker.py:756` refreshes broker evidence and returns when the effect is CONFIRMED. Consequently, the first two tests observed four entry sends rather than two: the subsequent eligible signal was processed. The third failed its immediate global-halt assertion before reaching its restart assertions.

Additional audit-only tests reran those exact sequences and verified:

- TP1 close: one management send, confirmed closure, subsequent pair opened, three remaining positions, no halt.
- SL update: two management sends for two different allocation tickets, both confirmed, subsequent pair opened, no halt.
- Later details: two management sends before reconstruction and still two afterward; original-parent protection unchanged; both effects confirmed.

**Conclusion:** these three failures demonstrate stale expected behaviour in the existing tests for *broker-applied and then evidenced* actions, not a reproduced duplicate-order bug. They must remain visible as failing regressions until corrected. Their names incorrectly equate a missing response with permanently missing broker evidence.

**Repair:** split lost acknowledgement with positive broker evidence from a truly unknown effect. Keep explicit negative tests for unavailable/contradictory evidence, no blind resend, exact allocation targeting and restart persistence. Do not restore whole-controller halting just to satisfy the outdated assertions. This belongs to 8.6c.3c / 8.6e–f / 8.8c.

### A11 — Follow-up: confusing unlisted-broker onboarding; end-to-end support unverified

The owner's November 9 screenshots show a listed-server dropdown and a Listed server / Enter my server switch. Choosing custom entry leaves the listed dropdown visible while revealing broker and exact-server fields in an uneven grid. Password entry is deferred to a separate connection page. Source inspection confirms a custom-input branch exists; it does not establish successful FP Markets provisioning, connection or activation. The screenshot does not itself prove custom submission fails, but it demonstrates conflicting controls and poor onboarding clarity.

**Latest owner decision, November 9 — supersedes the earlier optional/unlisted-input proposal. Local PC repair L1c — 8.2 / 8.4f / 8.6c.3b:** only authorized admins maintain brokers and their exact MT5 server names, through Add/manage brokers on the Accounts page. One broker may have multiple Demo/Real server entries. Customers cannot create brokers or servers, including through crafted API requests. Remove Listed server / Enter my server modes and all customer custom broker/server entry. The single Add account form selects Demo/Real, account label, saved broker, matching saved server, MT5 login and protected password, then Connect account. Searchable database-backed choices contain only available entries for the selected broker and mode. If none exist, show a clear unavailable message; admins receive an Add broker/server action and customers receive guidance to contact the admin. No code change should be required to add ordinary broker/server catalogue entries.

Preserve protected credential storage, exact verified identity, global identity protections, subscription capacity and existing risk rules. Server-side validation must reject missing, inactive, mismatched or forged catalogue choices. Changes to catalogue availability must not silently change existing account bindings or interrupt existing trades. Show durable provisioning/connection progress, actionable errors and safe retry without duplicate accounts; Activate trading remains an explicit subsequent action. Never persist passwords in ordinary metadata, responses or logs. Catalogue membership is not proof of broker discovery or connection compatibility.

**Acceptance:** admin adds a previously absent broker and multiple servers from Accounts; both roles can select the saved entries without deployment or hardcoded additions. Customers cannot create/edit catalogue entries through UI or API. Test empty/populated catalogue, mode/broker filtering, duplicate servers/identity, inactive selections, incorrect credentials, broker discovery failure, timeout/retry, page reload during setup, and responsive modal/dropdown layout. Test registration through automatic terminal creation, authentication and activation with isolated fixtures and authorized demo accounts. Actual FP Markets compatibility remains unverified until an FP Markets demo connection is tested; Exness/IC Markets results are not proof for FP Markets. No application fix is included in this plan update. Live server and Payment + email work remain as listed below.

## 3. Engineering risk requiring a targeted test, not a claimed reproduced outage

**R01 — Recovery can delay other accounts' broker observations.**

`web/operations/managed_host.py:189` calls the observer tick and then `supervisor.step()` serially. `account_supervisor.py:232` performs account reconciliation synchronously. Terminal activation has a 95-second subprocess bound (`terminal_activation.py:51`) and the following read-only reconciliation has a 30-second bound (`account_configuration.py:140`). Meanwhile `entry_access.py` expires broker observations after 90 seconds. The separate host heartbeat thread protects host freshness but does not refresh each account's broker observation.

This creates a credible failure scenario: a slow recovery consumes the control loop long enough for healthy peers' observation checks to go stale. Multiple recovering accounts increase that delay. **No live worker was stalled to reproduce this during the audit.**

Before calling recovery complete, inject slow/timeout recovery in an isolated host test and measure healthy-peer observation age, signal processing and lease renewal. If the scenario is confirmed, isolate recovery jobs from observation scheduling and peer supervision with bounded concurrency and existing account fences. Do not relax freshness or risk checks to hide scheduling delays.

The host also deliberately fences its owned processes when the host loop exits. That behaviour should not be replaced with blind restart. Categorize per-account versus shared infrastructure failures and verify recovery with unknown-send evidence preserved.

## 4. What worked in the reviewed scope

- Custom model named `User`, PostgreSQL, email-based sign-in, separate MFA stage and case-insensitive email uniqueness are implemented. The Add user defect is specifically the maintenance creation form.
- Tested customer/private-account and owner-route authorization held. Customer connection pages omit server commands in the existing tests.
- Account metadata, terminal binding, protected credentials, independent account workers, desired/observed state and bounded recovery are implemented components.
- Worker transport signs method, target, timestamp, nonce and body digest; persistent nonce uniqueness and expiry are tested. These controls do not replace deployment/TLS/secret recovery acceptance.
- Verified brokerage identity, alias checks and account-specific ledger checks exist. Unknown broker outcomes are not a reason to resend blindly.
- Subscription calendar/trial/extension accounting, admin subscription exemption, account capacity checks and protection after subscription expiry have regression coverage.
- Trade report totals are calculated across the filtered result set, not just the visible page; profit/fees and cashflows are separate, currencies are separate, and CSV formula escaping exists.
- Current page styles, card rows, server-side pagination, searchable selectors and responsive shells pass the tested layout assertions. No broad colour redesign is proposed.

## 5. Phased repair plan

These are repair batches within the existing phases, not a new project renumbering. **All batches below are planned, not implemented by this audit.**

### Local PC

| Order | Existing phase/subphase | Work left | Exit test |
|---|---|---|---|
| L1a | 8.1 / 8.2 / 8.4f | Separate personal accounts from explicit customer administration; customer detail/account/report navigation (A02) | Two admins plus three customers; personal lists show only self, selected-customer workspace shows only that customer, unauthorized IDs rejected, actions/exports preserve scope. |
| L1b | 8.1 / 8.2 | Fix admin email creation and complete account recovery workflows (A03, A08) | Create/invite/sign-in/MFA journey; duplicate email, lost device, revoke/re-enroll and negative authorization cases. |
| L1c | 8.2 / 8.4f / 8.6c.3b | Admin-only broker/server management on Accounts and one catalogue-based connection form; no customer custom entry (A11) | Admin adds a new broker/server without code changes; customer selects it but cannot mutate catalogue; filtering, protected credentials, automatic preparation and failure/retry tests. |
| L2a | 8.4f | Complete global draft/verified identity lifecycle (A04) | Concurrent attempts across users, broker aliases, expired reservations, no permanent unverified squatting and one verified identity. |
| L2b | 8.5e / 8.6c.3c | Complete shared Demo/Real reporting and attribution, including real-account entry-readiness presentation (A01, part of A05) | Synthetic capture/import/attribution parity; wrong account/mode rejected; no real orders required. |
| L3a | 8.6d–f / 8.2 | Consolidate account status and lifecycle screens, remove obsolete static claims (A05) | Requested/running/listening/blocked/stale/recovering states agree across cards, details, logs and API; no misleading success from an accepted request. |
| L3b | 8.6f / 8.8c | Prove or repair independent recovery scheduling (R01); reconcile outdated controller tests with evidence-based recovery (A10) | Delayed/failed recovery for one account does not starve healthy peers; truly uncertain sends remain unreplayed; positive broker evidence permits continuation without duplicate effects. |
| L4a | 8.5e / 8.6g | Complete fleet status/options pagination and report navigation (A06) | 301-account fixtures, last-page operations, bounded query counts, all-account visibility and ownership controls. |
| L4b | 8.5e / 8.2 | Evidence-backed attribution, report distinctions and remaining usability/documentation repairs (A07, A09) | Golden accounting fixtures; exact filtered totals/exports, explicit unknown evidence, readable owner/customer reports and current status matrix. |
| L5 | 8.6c.3c / 8.6e–f / 8.8c | Existing implementation needs expanded actual demo acceptance after the repairs | Consecutive/overlapping OPEN and EXTRA, later details, TP1/TP2, SL updates, closes, rejects, delayed confirmations and peer recovery on multiple account owners. Preserve approved policies. |
| L6 | 8.6g / 2.1–2.2 | Sustained local capacity measurements and historical Telegram operational acceptance | Measured dispatch/observation delays and CPU/RAM at increasing terminal counts; every actionable message has evidence or an explicit unresolved outcome. UI tests do not add trading days. |

**Immediate next implementation, when authorized:** L1c in three tested steps: (1) admin-only broker/server management from Accounts with API authorization and validation; (2) one catalogue-based Add account form with no custom-entry switch, clear progress/errors and responsive browser checks; (3) full provisioning/connection/activation acceptance using fixtures and authorized demo accounts, recording broker-specific evidence limits. Then complete L1a personal/customer separation and the remaining repair batches. A01 and A03 remain high-priority defects. Reproduce R01 in isolation before any recovery-complete claim. Planning this sequence does not authorize live trading actions.

Already built but still needing market-open or disruption testing: shared execution, per-account workers, terminal preparation, activation, recovery, lifecycle controls and Close all. They need the L5 acceptance matrix; they do not need an entirely separate execution engine for real accounts. A01–A06 and A08 remain actual local code work and cannot be dismissed as market-closed blockers.

### Live server

| Phase/subphase | Work left | Dependency |
|---|---|---|
| 8.7c–f | Windows service identity, boot/logoff behaviour, deployment, private networking/TLS, credential protection, monitoring/alerts, encrypted backups and restore | Actual Windows hosting and domain, plus a repaired local build. |
| 8.6g / 8.8d–e | Measure safe accounts per node, capacity assignment across nodes, node-loss recovery, isolation and production end-to-end acceptance | Real hardware and controlled load. A three-account PC test does not establish 100–300 account server capacity. |

Customers should be assigned to available registered capacity, not require buying or configuring a server per registration. This architecture still needs measured node capacity and deployed acceptance. MetaApi remains deferred.

### Payment + email

| Phase/subphase | Work left | Dependency |
|---|---|---|
| 8.4d / 8.4g | Whop integration/approval and callback acceptance; verified crypto settlement/receipt workflow | Final domain/hosting and provider setup; no external payment transaction was tested here. |
| 8.3g | Production renewal/expiry scheduling and agreed commercial payment rules | Production scheduler and payment event acceptance. |
| 8.1d / 8.8b | Real verification, invitation, recovery email delivery and failure/expiry acceptance | Configured sender and mail delivery checks; no email was sent by this audit. |

ML remains with the other chat and was not reviewed or changed. Native Android remains separate; it must not be silently added as a blocker for a web-only local release.

## 6. Operational snapshot boundary

Read-only final observation: **9 November 2026, 13:50:15 Asia/Dhaka (07:50:15 UTC)**. All three stored process records were RUNNING with fresh observations and code `PROCESS_ALIVE_READINESS_SEPARATE`. Account lot hashes, approved configuration hashes and desired-state revisions matched the initial audit snapshot. This proves those recorded settings were unchanged across the checks; it does not prove every future signal will be accepted.

No operational trade history was relabelled, no missing evidence was invented, and no saved halt or ledger was deleted. Private audit JSON contains account identifiers and stays local; do not publish it as a marketing or performance report.

## 7. Reproducible test commands

Run from the project root. These are audit/test commands, not trading start commands.

```powershell
cd 'E:\Work and Projects\NSU\freelancing_projects\trading_app\trade_ai'
.\web\.venv\Scripts\python.exe web/scripts/test_product.py accounts billing trading reporting operations portal worker_gateway tests
```

The repository runner selects isolated PostgreSQL 55438 and disables native/live dispatch for tests. It requires that isolated database to be running. Do not replace its configuration with the operational database to get a test to pass.

Additional local audit reproductions (the scripts are retained under the ignored audit evidence directory):

```powershell
.\web\.venv\Scripts\python.exe data/product_platform/audit_20261109/run_audit.py audit_checks.PageAudit.test_inventory
.\web\.venv\Scripts\python.exe data/product_platform/audit_20261109/run_audit.py audit_checks.PageAudit.test_settled_populated_pages
.\web\.venv\Scripts\python.exe data/product_platform/audit_20261109/run_audit.py audit_checks.FindingEvidence.test_real_reporting_gap
.\web\.venv\Scripts\python.exe data/product_platform/audit_20261109/run_audit.py audit_checks.AdminUserFinding.test_add_user_has_no_email
```

The last two tests **pass when the current defect is reproduced**. They are audit evidence, not permanent acceptance tests. Repair implementation should replace them with tests requiring the desired behaviour.

Offline controller checks use the project's existing `unittest` runner (pytest is not installed in the main virtual environment):

```powershell
$env:PYTHONPATH='src;tests'
.\venv\Scripts\python.exe -m unittest test_p2_account_runtime test_p2_account_controller test_p2_product_broker_modes test_p2_controller_stream test_p2_entry_linking test_p2_management_unsent test_p2_management_unsent_stream test_p2_management_retry test_p2_management_precision test_p2_quote_retry
.\venv\Scripts\python.exe data/product_platform/audit_20261109/native_findings.py
```

`PYTHONPATH` here only tells this terminal where the source and test fixture modules live. These commands use fake brokers. The first command currently returns failure for A10; the second is the audit-only investigation, not a replacement for repairing the regression suite. The initial sandboxed attempt failed on temporary-directory permissions; the normal-permission test run produced the 136-test result above. No dependency was installed to change the test environment.

Page manifests, screenshots and test logs record the exact routes and fixture states. Review the route checklist generated alongside this report for coverage; registration/login error states and operational POST actions are covered by named regression tests, not by claiming that every GET screenshot proves a functioning action.
