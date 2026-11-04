## November 4 owner control/recovery continuation

Implemented local8.6e Close all owner UI/CLI → signed grants → native account worker,
including manual positions and pending orders, broker-history/flat confirmation and
no uncertain resend.8.6f observed gateway-loss recovery now has durable backoff and
three-attempt budget, read-only reconciliation and post-check intent/approval checks.
Stopped/orphan/unknown-send cases and real broker acceptance remain. No actual
supervisor, demo trading, terminal login or risk settings changed. See
[current categorized checklist](product_remaining_work.md), [Close all](product_close_all.md)
and [automatic recovery](product_automatic_recovery.md).

## November 4 current product checkpoint — configuration, recovery, attribution

Current completed/left categories: [product_remaining_work.md](product_remaining_work.md).
Local PC8.6c.3b/8.4f configuration review/prepare/approve/export/revoke and8.6d.2
read-only reconciliation/resume-check UI+CLI are implemented.8.5e now links customer
broker deals to that customer's private ledger; unknown rows are not guessed manual.
Actual multi-account acceptance remains. Next implementation:8.6e broker-confirmed
Close all, then8.6f order-aware automated recovery. This supersedes older next-step
notes below, without marking actual activation or whole Phase8 complete.

# Windows MT5 account hosting — November 2, 2026

## Architecture review clarification — November 4

Owner direction: continue the existing plan and incorporate useful evidence;
do not adopt tools simply because another assistant recommended them. No phase
renumbering, risk changes, trading activation or ML changes follow from this note.

- **Local PC8.6f/8.6g:** document the queue/supervisor decision. Compare current
  PostgreSQL coordination with established task systems for ordering, duplicate
  delivery, restart recovery, monitoring, maintenance and operating cost. Celery
  and Redis are candidates, not dependencies or approved architecture changes.
  Separate background billing/email/report jobs from terminal-bound execution.
  The current Telegram collector already uses asyncio.
- **Local PC8.6g / Live server8.8d:** measure per-terminal memory/CPU, queue age,
  signal-to-submit latency (including p95/p99), failures and recovery during
  simultaneous account bursts. Define acceptance thresholds before measurement.
  Synthetic account counts cannot certify real MT5 host capacity; size the host
  pool from measured results, not an assumed40–50 accounts per terminal.
- **Live server8.7c/e /8.8d:** test the Windows supervisor and actual terminal
  user-session lifecycle across service restart, logoff and reboot. Do not assume
  wrapping a process as a Windows Service proves MT5 works in that session.
  Verify exclusive account ownership and no duplicate submissions after recovery.
- **Local PC8.6d/f / Live server8.7e:** distinguish process alive, terminal
  connected, message backlog and execution readiness in status/alerts. Record
  account-scoped action identifiers, broker results and recovery history without
  exposing credentials. Recoverable failures must be isolated to the affected
  account; uncertain order outcomes require broker reconciliation before retry.

Keep one isolated standard MT5 terminal/worker per continuously connected broker
account. Shared-terminal account switching is not simultaneous account routing.
These are clearer acceptance criteria for existing phases, not extra phases.
The next implementation remains8.6c.3b/8.4f configuration/activation workflow.

References checked in the accompanying discussion:
[MetaQuotes account switching](https://www.metatrader5.com/en/terminal/help/start_advanced/account_manage),
[Exness separate instances](https://get.exness.help/hc/en-us/articles/360020561100-Can-I-open-many-platforms-and-trade-on-a-single-device),
[Celery platform and broker support](https://docs.celeryq.dev/en/stable/getting-started/introduction.html).

## November 4 current status — later checkpoint supersedes older notes

Local PC8.6c.3b/8.4f now includes account launch/serial monitoring, authenticated
renewable leases and a separate durable live publisher.8.6d.2 now includes owner
web/CLI lifecycle requests and host supervisor process start/stop/restart/status
coordination. Unknown process outcomes do not become blind restarts. No actual
trading activation was performed. Details/tests/commands:
[product_account_runtime.md](product_account_runtime.md).

| Category | Remaining phases/subphases |
|---|---|
| Local PC |8.6c.3b/8.4f policy configuration and activation workflow;8.6d.2 reconciliation/resume;8.6e actual Close all;8.6f order-aware crash/failover recovery;8.5e attribution;8.6c.3c/8.8c real multi-account acceptance;8.6g measured MT5 capacity |
| Live server |8.7c–f hosting/domain, Windows service/network/secrets/alerts/backup recovery;8.8d–e deployed load, security, outage and pilot acceptance |
| Payment + email |8.4d/g Whop/crypto setup and real acceptance;8.3g final payment terms;8.1d/8.8b real email delivery |

Fresh managed-terminal login, owner MFA and separate collector login/TLS keys are
real-acceptance prerequisites. They do not make unfinished coding complete.
No risk settings, demo controller or ML work was changed.

<!-- live-message-transport-20261103-start -->
## November 3 continuation — authenticated live receipt transport

Continued Local PC8.6c.3b after db68688: separate PostgreSQL live receipt/routes/
claims/acknowledgements, immutable channel binding, route audit, scoped HMAC/TLS
publisher/consumer endpoints, account MessageClient and processing bridge to
AccountSession. Imports/replay queues cannot become live orders. Receipt times
are preserved; a lost processing acknowledgement cannot duplicate a native send.
Owner submission-recovery screen exposes queue counts with matching read-only
product_live_signals status command. Collector registration creates no key/process.

Tests:421 full product tests passed291.290s;45 root account component tests passed
41.294s. Final41 focused security/concurrency/fan-out/browser tests passed33.320s.
63-table website backup restored and verified. Additive operations0011/0012 and
worker_gateway0002 migrations applied to product5432. Actual checks: both live
transport/native grant flags False;0 live routes,0 receipts,0 execution approvals.
No installed MT5/Telegram connection, demo restart, risk setting change, real orders,
actual .env edit, SMTP send or ML work. Only web/.env.example adds a disabled flag.

Details, file purposes, test/run instructions and expected failure meanings:
[product_live_message_transport.md](product_live_message_transport.md).
Next Local PC8.6c.3b/8.4f: real collector/worker launcher wiring and explicit policy
activation;8.6d.2/e/f actual lifecycle/close-all/recovery controls;8.5e attribution;
8.6c.3c/8.8c real multi-account acceptance;8.6g measured terminal capacity.
The300-account synthetic fan-out check is not measured MT5 host capacity.
Live server8.7c–f/8.8d–e awaits hosting/domain. Payment + email8.4d/g Whop/crypto
await setup;8.1/8.7 email delivery remains unverified. MetaApi/Android deferred;
ML separate. Later MFA/managed-terminal acceptance does not block next coding.
<!-- live-message-transport-20261103-end -->

<!-- account-controller-20261103-start -->
## November 3 continuation — account controller and exclusive session

Local PC8.6c.3b: AccountController now reuses the Telegram OPEN/EXTRA/details/close/
SL/TP workflow with AccountNativeBroker and fresh product grants. Added approved
AccountFeatures digest binding and AccountSession account/terminal OS locks, private
paths and serialized receipts. Legacy owner settings/risk formulas remain unchanged.
Fixed legacy-consent and missing preview-context integration failures found by tests.
No product live feed/launcher or activation was enabled; no installed MT5, demo
controller, risk settings, broker orders, actual .env or ML work was touched.

Tests:236 selected trading regressions passed136.849s; expanded14 controller tests
passed22.331s;45 product authorization/gateway/browser tests passed25.590s.
Final40 component tests passed23.861s. Suites overlap. Tests use injected broker effects;
existing product5432 data was not changed. No claim of real-broker acceptance.

Implementation, files, exact test/run commands, expected errors and remaining work:
[product_account_controller.md](product_account_controller.md).
Next Local PC8.6c.3b/8.4f: authenticated live receipts/fan-out, worker launch and
explicit policy activation; then8.6d.2/e/f actual lifecycle/close-all/recovery,
8.5e attribution,8.6c.3c/8.8c real acceptance and8.6g measured capacity.
Live server8.7c–f/8.8d–e awaits hosting/domain. Payment + email8.4d/g Whop/crypto
await setup;8.1/8.7 mail delivery remains unverified. MFA/new managed-terminal
acceptance is still needed later, but does not block the next coding step.
Do not stop merely to request another implementation instruction.
<!-- account-controller-20261103-end -->

Owner decision: Windows MT5 hosting is the active deployment direction. MetaApi
is deferred, not a prerequisite for product launch. ML remains in the other chat.
No existing demo controller, risk policy or trading ledger is migrated implicitly.

## What happens when a customer registers

Registration creates a customer, not a server. After subscription entitlement and
broker-account ownership/credentials are verified, a durable connection request
enters the placement queue. The scheduler assigns a compatible slot on a healthy
Windows host. A node agent provisions an isolated terminal/profile and starts a
dedicated account worker. Another customer five minutes later uses another slot
in the same pool. If capacity is exhausted, show WAITING_CAPACITY and alert the
owner; do not overload a host or claim the account is connected.

Capacity is counted by connected brokerage accounts, not users. 300 customers
with four accounts each means 1,200 connections. Host limits must come from CPU,
RAM, quote latency and simultaneous signal tests, not a promise that one PC can
run 300 MT5 terminals. Add Windows hosts to the pool as measured capacity fills.
Buying hosts is an operator/cloud-budget action, never an unrestricted automatic
purchase. Pre-warm compatible terminal installations to shorten onboarding.

## Deployment boundaries

- Django templates, PostgreSQL, billing, customer identity, reports and durable
  commands form the control service. Initially local Windows; Linux may host this
  service later without changing account-worker semantics.
- Each Windows node has a bounded pool of isolated terminal directories and one
  account context per worker process. Never switch a shared MT5 login. Use private
  authenticated node communication, unique account ownership and fencing tokens.
- Separate directories/ledgers/locks and broker account checks on every execution
  prevent cross-customer actions. The legacy single-account controller cannot be
  cloned with its shared data directory.
- Known connection failures retry with bounded backoff. Unknown order outcomes
  require broker reconciliation; never resend because a process restarted. A
  failed account stays isolated. Losing a host does not authorize a second host
  to trade until the old sender is fenced/stopped and broker state reconciled.
- AI incident investigation is later optional. It cannot change risk settings,
  clear uncertain orders or directly send orders. Routine recovery uses code.

## Phases and acceptance

### Local PC — owner operations and server command parity (November 3)

8.6d.1: one shared service for owner screen and trusted-server CLI operations,
account-scoped status/history and idempotent auditable requests. Initially wire
available read-only observers (pause/resume/recheck), clearly separate from
unavailable trading controls. Stopping observation lets a bounded in-flight read
finish but cannot re-enable future reads. No trading lifecycle is implied.
8.6d.2: after8.4e/f and8.6c.3, wire actual Start/Stop/Resume/Restart through that
same service pattern and publish matching commands.8.6e Close all stays distinct
and must confirm broker results. Each screen shows command examples and meaning.

### Live server

8.7 uses the same commands/services under a restricted operator identity. Verify
service startup/logoff/reboot, remote authentication and account fencing on the
target host. Interactive local tasks alone do not complete server acceptance.

### Payment + email

Whop plus crypto remain selected; payment integration waits for finalized domain
and hosting. Secondary personal email is for testing once securely configured.

| Part | Implementation | Acceptance / status |
|---|---|---|
| 8.6c.1 | Host registry, slots, durable placement queue, capacity locking | Implemented; local PostgreSQL and concurrency tests passed |
| 8.6c.2 | Separate bounded read-only processes, terminal identity checks, node heartbeat and retry recovery | November3 actual Exness/IC Markets demo observers passed together; wrong-terminal reads rejected. Simulated fault tests passed; not multi-account trading acceptance |
| 8.4e.1 | Owner-approved executable snapshots, disabled slot reservations and isolated terminal file preparation | Implemented locally with owner screen and shared CLI; no terminal launch or credentials |
| 8.4e.2 | Secure credential enrollment, broker access verification, portable startup and onboarding loop | Local code implemented;351 product tests plus4 hidden-launcher tests passed. Fresh real prepared-account login/terminal persistence acceptance remains; no onboarding task enabled |
| 8.4f / 8.6c.3 | Account-specific Telegram dispatch, entitlement at send, private ledgers and unchanged deterministic risk controls | Adapter, serial runtime/launcher, publisher, grant renewal and host supervisor implemented/tested with injected MT5; account policy configuration/approval workflow is now implemented; actual activation and real multi-account acceptance remain |
| 8.6d–e | Owner start/recover/status and latched close-all, broker confirmations | Owner Start/Stop/Restart requests, CLI and host process observations implemented. Read-only reconciliation/resume-check now implemented; real Close all remains |
| 8.6f | Read-only worker failure recovery, bounded retries, expired leases and stale-result fencing | First subset in c.2; order-aware recovery and host failover remain pending |
| 8.6g | 100/200/300-account scheduling tests, concurrent worker tests, measured real MT5/node capacity | Synthetic scale first; real broker capacity must be measured independently |
| 8.7c–f | Windows node bootstrap/service identity, private network, secrets, signed releases, alerts, backups and host recovery | Pending deployment acceptance; no VPS purchased |
| 8.8c–e | Several customers/brokers, crashes during sends, isolation, expiry and owner controls on demo accounts | Required before customer demo pilot; not satisfied by read-only probes |
| 7 MetaApi | Alternative execution adapter | Deferred by owner; separate future migration tests if selected |

The same scheduler/state machine/process isolation is used locally and on future
Windows nodes. Local tests do not certify deployed ACLs, firewall/TLS, remote HMAC
node endpoints or 300 simultaneous broker connections. Real-money execution
remains behind existing approval and operational gates.

### November3 continued local implementation

8.5d now supports all bound account workers with fair bounded reporting ticks, owner screen and matching CLI. Existing hidden reporting task was updated to fleet mode and returned0. Actual Exness and IC Markets reports caught up, with zero failures/orders. Stored accounting rows:294 Exness and1 IC Markets; these are accounting rows, not numbers of trades. Exness ledger attribution verified; IC Markets attribution remains unverified.8.4e.2 migration0005 applied after48-table backup/restore verification. Fresh prepared-terminal login acceptance is still required. Next independent8.6c.3 work: durable account-scoped message delivery before actual broker dispatch; no legacy controller/risk/ML changes.


### Local PC8.6c.3a — durable message transport (November3 continuation)

Split8.6c.3 into: **a** durable per-account message transport/replay; **b** isolated
Telegram interpretation/execution adapter with private state, fresh entitlement
and unchanged risk checks; **c** real multi-account demo acceptance. This is a
breakdown of existing integration work, not a claim that product trading is ready.
3a implemented: stable event keys, arrival order, reply metadata, immutable
revision/deletion records, explicit future-only routes, account-isolated replay
receipts and expired-claim recovery. No Telegram session or broker adapter is
connected to it. 362 full product tests passed;16 final focused tests and the repeated browser
journey passed after validation/status/UI corrections. Includes300-account fan-out,
concurrent duplicate/claim cases, and mobile/tablet/desktop navigation.
3b/3c remain; prepared-terminal broker-login acceptance still needs credentials
entered by the owner through the secure flow. No saved passwords are extracted.

Migration0006 applied after50-table backup/restore verification. No real replay routes/messages or broker credentials seeded. Existing owner-demo service inspection confirmed hardcoded owner_demo workspace, Exness selection and initial100 balance bootstrap; it must not be cloned for customer accounts.8.6c.3b needs account-specific configuration, policy/approval binding, private ledgers, broker intents and recovery before actual sending.

<!-- interpretation-20261103-start -->
## November 3 — account interpretation and email readiness

Implemented the language-context subset of Local PC 8.6c.3b: account/stream
checkpoints and results commit atomically, reuse the existing interpreter in a
bounded broker-free root-venv subprocess, preserve reply/revision evidence,
fence competing workers, back off failures, and process waiting accounts fairly.
Owner screen/CLI support binding, step, tick, status and retry. No Telegram
session, execution adapter, filled-ticket binding or order sending is attached.
Import receipt time is not original Telegram receipt time; historical links are
review proposals. 8.6c.3b overall remains incomplete, not trading-ready.

Earlier prerequisites checked rather than skipped: actual platformowner MFA is
NOT_ENROLLED; real fresh managed-terminal login acceptance has no prepared
credential enrollment. New root_mfa --status exposes no secret. Email config has
a 16-character password with no formatting spaces, but SMTP authentication
connection closes (SMTPServerDisconnected). Zero emails sent. Added owner SMTP
check page/CLI and Gmail App Password instructions in web/.env.example.
No root .env, IC/Exness presets, risk settings, demo controller or ML touched.

Validation: 382 full product tests passed in 257.940s; final focused18 passed in
5.301s. Real Chromium navigation passed390/768/1440px after fixing email-page
overflow. SMTP greeting/TLS/secure EHLO passed250/220/250; environment-file
password matches loaded settings, but authentication still disconnects. Zero
emails/orders.55-table backup and temporary restore passed; additive operations
0007/0008 applied on product5432. No real routes/messages were seeded.
Details: docs/product_account_interpretation.md.
Next: the execution side of 8.6c.3b, then real per-send8.4f, trading controls and
multi-account demo acceptance; see categorized Local PC/Live server/Payment +
email checklist there. Do not treat an interpreted idea as a broker fill.
<!-- interpretation-20261103-end -->

<!-- submission-recovery-20261103-start -->
## November 3 continuation — per-allocation submission recovery foundation

Continued Local PC8.6c.3b after committing the interpreter as377dbfe. Added
account/source/allocation-scoped rehearsal intents, request and semantic-effect
deduplication, exact-ticket management references, atomic attempts, worker/epoch
fencing, bounded definitive-no-send retries, expiry without account blockage,
unknown-outcome preservation and exact-evidence simulated reconciliation.
One account's uncertainty does not block another account. Root read-only screen
and product_order_intents status CLI expose transition history. Actual broker
execution remains deliberately disconnected and fails closed in this contract;
rehearsal records do not certify fills or change customer P/L.
Validation: full390 product tests passed in276.101s; final21 focused tests
passed in12.848s after semantic-effect and partial-pair recovery hardening.
Includes PostgreSQL concurrency and Chromium390/768/1440px.59-table backup and
disposable restore passed; additive migration0009 applied to product5432.
No real intent records, signals, routes, orders or credentials were created.
No risk, legacy demo controller, Telegram session, native MT5 or ML changed.
Code: web/operations/order_intents.py, models.py, migration0009,
management/commands/product_order_intents.py, test_order_intents.py, portal
order_intents view/template/route and browser test.
Guide: docs/product_submission_recovery.md. Still left: actual account execution
adapter/policy/approval/ticket binding,8.4f send-time checks,8.6d.2/e controls and
real8.6c.3c/8.8c acceptance. These code/integration items remain distinct from
external MFA-phone, fresh-login, SMTP, hosting and payment acceptance blockers.
<!-- submission-recovery-20261103-end -->


<!-- account-adapter-20261103-start -->
## November 3 continuation — account adapter, send authorization and HMAC transport

Local PC8.6c.3b/8.4f: implemented the Exness/ICMarkets AccountNativeBroker with
private account ledgers, terminal/fingerprint/policy binding, fresh request-bound
grants and operation serialization. Product bootstrap accepts verified balances;
legacy owner-demo $100 bootstrap, saved settings/digests and risk formulas remain.
Native injected tests cover entry pairs, pending cancel/restart, TP1 close → entry
SL → TP2 update/close, lost acknowledgements, partial/rejected/unprotected fills,
account isolation and revocation between allocations. No MT5 initialized or orders.

Continued into shared entry/management prerequisites, explicit durable approval
bindings and grant/denial audit, owner status screen/CLI, and a separately disabled
HMAC/TLS native-grant endpoint plus root-venv GrantClient. Credentials bind worker
and account; no caller-selected identity/clock, reused nonce, wrong scope or stale
lease can authorize. Native TLS required even locally; no automatic grant retry.
Subscription expiry blocks entries without itself preventing owned-trade protection.
No real approval/keys were created. Actual DB counts:0 approvals,0 grant events.

Tests:180 trading regression tests passed102.082s; final15 adapter tests passed
4.603s including wrong-target management;4 grant-client tests passed0.010s.
Final409 product tests passed248.287s, followed by46 focused grant, prerequisite
and browser tests passed25.691s after preserving sanitized denial reasons.
Counts overlap and must not be summed. Browser390/768/1440px included.
A pre-existing test blanket-rejecting valid fresh edits was corrected to match
existing delivery chronology; runtime edit behavior was not changed.
61-table product backup and disposable restore passed; migration0010 applied to
product5432. Schema/system checks passed. Test DB55438 restarted after PC shutdown;
no trading process/task, root .env, risk configuration, Telegram session or ML
changed. web/.env.example adds only disabled WEB_NATIVE_GRANTS_ENABLED=0.

Guide:docs/product_account_adapter.md. Next remains account worker/coordinator
wiring: live arrival → interpretation → exact policy approval → native intent →
fill/management mapping, followed by8.6d.2/e lifecycle/close-all controls and
8.6c.3c/8.8c real multi-account acceptance. The private authorization transport is
implemented/tested but not connected to a running customer execution worker.
Do not label8.6c.3b or full8.4f complete. MFA phone enrollment, fresh managed
terminal login and Gmail delivery remain external local acceptance; hosting/
payments remain deferred. These dependencies do not block further local coding.
<!-- account-adapter-20261103-end -->

Categorized completed/left checklist and exact next integration: [product_account_adapter.md](product_account_adapter.md).
