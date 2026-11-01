# Telegram trading product: Django, subscriptions and account operations

Planning baseline: November 1, 2026; Django migration update: November 2, 2026. **Django-template implementation and local regression passed. Full Phase 8 production release remains incomplete. Current evidence: product_django_migration_20261102.md; the earlier 167-test React checkpoint is historical.**
Owner: project root administrator. ML development remains with the other chat.

## 1. Product direction and existing work

Build a multi-user subscription product around the existing Telegram trading
engine, not a replacement signal parser. Users see their own accounts and trading
reports; the owner controls packages, access exceptions and trading operations.
PostgreSQL is the operational database. The custom Django authentication class
is named exactly `User`.

The owner reports nine trading days and encouraging profitability. That claim
was not audited again in this planning turn. Activity days, profitable days,
automated test passes and accepted uninterrupted operating days remain different
evidence. Product development can proceed while operational acceptance continues.

This extends the existing **Phase 8 multi-user/accounting** plan. It does not
declare Phase 2 acceptance complete, authorize live-money execution, or change
the authoritative blueprint's risk/approval gates. Django is the web application;
the blueprint's optional internal schema/service boundaries remain intact.
MetaApi migration remains Phase 7 after the existing ten-day acceptance, with
separate migration tests. Offline web/billing work can proceed in parallel.

## 2. Architecture and proposed repository layout

```text
Customer browser / owner browser / future Capacitor app
                  | HTTPS
        Django templates + session APIs (Linux-ready)
        accounts.User / billing / reports / operations
                  |                 |
          PostgreSQL          background jobs + scheduler
                  |                 |
         durable commands / events / account leases
                  |
        account-specific execution workers
                  |
        existing MT5 adapter -> later MetaApi adapter
```

- Use one modular Django project with server-rendered templates, static CSS and minimal progressive JavaScript. The owner's explicit Django-template instruction supersedes the React/Vite choice. PostgreSQL, accounts.User, permissions, billing and reports remain in Django. No npm/frontend server is needed to run the website.
- Preserve responsive phone/tablet layouts, bottom navigation and desktop sidebar navigation. Customer and root views reuse the same validated application services. HTML forms use Django CSRF/session protections and POST-redirect-GET.
- Keep FastAPI private and optional for worker communication, using HMAC-SHA256, TLS, scoped credentials, durable replay protection and account leases. It is not browser authentication. The current gateway handles simulated commands only; it does not connect the existing controller.
- Native Capacitor packaging remains a separate acceptance gate. Django templates are rendered on the server; the retired React asset scaffold cannot simply be synchronized into an offline native app. A future secure hosted-webview/native-auth design must be tested on actual devices before claiming native support.
- Trading workers run on the execution host independently of whether the browser
  or phone app is open. Offline screens may show labelled cached reports, never
  queue trading/admin operations for silent replay after reconnection.
- Use a supported Django release with pinned dependencies at implementation;
  PostgreSQL is required in integration tests as well as production.
- A durable DB outbox records jobs/commands in the same transaction as state.
  A queue (proposed Celery + Redis) dispatches them; the queue is not the truth
  for payments or execution. Periodic recovery of outstanding jobs is idempotent.
- Keep HTTP requests outside order execution. Browser controls create authorized
  command records; workers validate and apply them, then report acknowledgement.
- Do not import MT5 or research dependencies into web startup. Give the web app
  its own dependency lock/environment, reusing versioned P2 interfaces. Preserve
  the existing CLI and real demo ledger until a separately tested migration.
- One process/terminal context per broker account for the current MT5 adapter;
  never switch a shared terminal login underneath another account's worker.
  Linux web hosting alone does not remove the MT5 execution-host requirement.
- Durable account leases with fencing prevent two workers submitting for the
  same account. Signal interpretation can be shared; risk, fills, lot size,
  entitlement and SL/TP state are always account-specific.
- Account A's error must not stop account B. A global stop is a distinct root
  control. Worker identity, demo/live environment and broker/account ownership
  are checked on every command. No network-wide retry of unknown submissions.

Current product paths (real broker/native integration remains pending):

```text
web/manage.py
web/config/                 # Django settings/URLs/ASGI
web/accounts/               # User, authentication, account ownership
web/billing/                # packages, invoices, periods, grants, payment events
web/trading/                # account records, reporting, worker-facing contracts
web/operations/             # incidents, recovery commands, owner control panel
web/portal/                # Django homepage, customer/root templates and CSS
web/worker_gateway/        # private HMAC FastAPI simulation boundary
web/portal/test_browser.py # responsive browser workflow acceptance
web/tests/ + web/tests/browser/
```

## 3. Identity, accounts and permissions

Define `accounts.models.User(AbstractUser)` and `AUTH_USER_MODEL = "accounts.User"`
**before the first migration**; the model is in `accounts/0001_initial.py`.
All relations use `settings.AUTH_USER_MODEL`; runtime lookups use `get_user_model()`.
Do not create a second concrete `auth.User`, `CustomUser`, or `CustomerUser`.
Suggested login: unique verified email, with explicit normalization policy, UUID
public identifier, timezone and Django password management. Billing data belongs
in related models rather than authentication fields. Final email-vs-username
form choice is a UI detail, not a reason to rename the model.

| Capability | Customer | Owner/root |
|---|---|---|
| Own reports, history, subscription, account health | Yes | All customers |
| Add an account within paid/trial capacity | Yes, ownership verified | Yes |
| Buy/renew/request extension/cancel next renewal | Yes | Yes |
| Start/stop/resume/restart trading | No | Yes, guarded commands |
| Change packages/prices/trial/grace rules | No | Yes |
| Place an arbitrary trade from the dashboard | No | Out of scope |
| Inspect detailed internal incidents | Sanitized own summary | Authorized detailed view |
| Access another customer's accounts/logs | No | Audited access |

Expiry does not lock the user out of login, invoices, renewal, reports or support.
It removes new-trade entitlement. Paid status must not be implemented by toggling
`User.is_active`. No customer stop endpoint, hidden button or account-delete
shortcut that bypasses owner trading controls; removal of a connected account
requires the owned-position/pending-order offboarding workflow. Broker-side
credential revocation remains technically outside the product's control.

Require root MFA, strong session protection, CSRF checks, rate-limited login and
password reset. Separate user ownership from operator permissions. Every query,
download, cache key, WebSocket/stream and job carries tenant/account scope.
Test cross-user access even with guessed valid UUIDs. PostgreSQL row-level
security is defense in depth where used; the runtime role must not be table
owner/superuser/BYPASSRLS. Root operations use explicit audited service paths.

## 4. Packages and account capacity

Root creates versioned packages, prices/currency, billing mode, account capacity,
trial eligibility, availability and effective dates. Never rewrite old invoices
when changing a package. Existing subscribers retain their purchased version
until a disclosed change takes effect.

| Pricing mode | Formula | Examples |
|---|---|---|
| Per account | account slots × price | $25: 1=$25, 4=$100, 5=$125/month |
| Account bundle | ceiling(slots / bundle size) × bundle price | $100 per 4: 1–4=$100; 5–8=$200/month |

Amounts above are owner examples, not hard-coded prices. $100/account is also a
valid per-account plan. Charge for purchased connected-account slots, not for
how many trades happen to be open. A broker/server/login combination cannot
silently attach to two customers. Parallel account additions lock subscription
capacity transactionally; five concurrent requests cannot consume four slots.

One active subscription/package per customer initially; multiple units support
both pricing modes. All slots share that subscription's billing period. Mid-cycle
increases require an explicit invoice and confirmation; proposed proration is
remaining seconds / current period seconds. Decreases take effect next renewal,
with explicit account selection/offboarding rather than silently abandoning open
positions. Final proration policy must be signed off before payment integration.

## 5. Calendar billing, trials, grace and extensions

Store aware UTC timestamps; display a clearly labelled timezone. Freeze each
subscription's billing timezone/anchor, independent of changes to profile display
timezone. A month means a calendar month, not a hard-coded 30-day timer.
October 12 08:00 -> November 12 08:00. For day31, clamp a short month to its last
day and restore the original day31 in a later month. Test leap years and DST;
proposed local-time ambiguity policy is first occurrence, and move a nonexistent
time forward by the DST gap, recorded in the period. Default billing zone: UTC
unless root explicitly configures another zone before activation.

Keep distinct fields/records for **paid period**, **entry-access deadline**, and
**invoice balance**. Grace is borrowed access, not a new paid month or a trial.
Intervals are `[start, end)`; exactly at the access deadline new entries are denied.

### Trials

- Root enables/disables trials and defines default duration and account slots.
- An individual trial duration/extension can override the default; record actor,
  reason, original expiry and new expiry. Extensions add to trial expiry only.
- Once a paid subscription activates, `ever_paid_at` makes the user permanently
  ineligible for another trial, even after cancellation, refund or account removal.
  Prevent duplicate-account trial reuse where broker identity is known.
- Trial expiration has no automatic paid grace unless root explicitly grants
  a trial extension. Payment during trial starts a paid calendar period at
  successful activation; do not accidentally stack trial and paid time.

### Paid grace and extensions

- Default automatic paid grace: **one day**, editable by root for future cycles.
- Root can grant extensions directly or approve a user's request. A request
  alone grants nothing. Default maximum: **15 total days beyond paid expiry**,
  configurable by root; this includes the automatic day, not 1+15. This matches
  November12 -> November27. Record policy version and the explicit grant.
- Changes to defaults do not silently change existing grants. Root sees a
  before/after date preview and must explicitly apply an individual change.
- During valid grace, account access continues. At its exact end no new entries
  are allowed. Returning from expiry never backfills old missed entry messages.

### Required date examples and approved late-payment rule

| Event | Expected result |
|---|---|
| Subscribe Oct12 08:00 | Paid through Nov12 08:00 |
| No payment; one-day automatic grace | Entry access through Nov13 08:00 |
| Root grants 15 total extra days | Entry access through Nov27 08:00 |
| Pay Nov20 while extended access is active | Pay November renewal; next paid expiry Dec12 08:00, not Dec20 |
| Pay Dec1 08:00 after Nov27 suspension | Resume15 unused days; access ends Dec16 08:00 |

Owner confirmed November1: **resume the remaining service time from payment**.
The30-day Nov12–Dec12 renewal period has15 days consumed through Nov27; the
remaining15 days are frozen during suspension. Payment Dec1 at08:00 resumes them
until **Dec16 at08:00**. Do not charge service time for Nov27–Dec1, erase consumed
grace, grant a fresh full month, or issue a second trial. The Dec15 example is
superseded by this explicit answer.

Record the original invoiced period, actual grace/access intervals, remaining
duration, verified payment time and resumed expiry separately. Compute remaining
duration from the actual calendar period, not a universal30-day constant; count
overlapping grants once. Duplicate payment notifications must not extend it again.
Active-grace payment still ends on the existing anchor (Nov20 -> Dec12). For
post-suspension payment, proposed subsequent renewal uses the resumed expiry as
its new anchor (Dec16 -> Jan16), shown explicitly in checkout and the receipt;
this follow-on anchor is a planning default, not an additional owner quotation.

### Payments

Select the payment provider only after owner business country, currency, business
eligibility and recurring-payment support are confirmed. Stripe is a documentation
reference, not an approved provider. Keep an adapter boundary for a supported
local/international gateway. No purchase or paid API is authorized now.

Use hosted checkout; no card data stored in this product. Access activates on
verified server-side payment evidence, not the browser's success page. Validate
webhook signatures, currency, amount, customer/invoice and transaction identity.
Handle duplicate/delayed/out-of-order webhooks with unique event IDs and atomic
payment-to-period allocation. Root-confirmed manual payments use an auditable
reference; refunds/disputes retain original history and follow a stated access
policy. Money uses decimal amounts plus currency, never binary floats.

## 6. Entitlement and treatment of existing trades

Before **each entry send**, validate account ownership, active paid/trial/grace
access, purchased capacity, owner stop state, current risk checks and worker lease.
Recheck immediately before submission, not only when a signal is first queued.
Use a short-lived signed entitlement lease if workers cannot reach PostgreSQL;
never extend access past the known deadline. If control-plane freshness cannot
be verified, block new entries and continue permitted protective operations.

Proposed subscription-expiry behavior (distinct from root's explicit stop-all):

- Block fresh entries, EXTRA and risk-increasing hedges/changes.
- Cancel bot-owned pending entry orders as a worker operation with confirmation;
  broker execution can race cancellation, so reconcile any fill that wins.
- Continue closes and risk-reducing protection on existing bot-owned positions;
  SL to entry is allowed when valid. Never strand positions solely for nonpayment.
- No forced liquidation on subscription expiry by default. Manual positions are
  counted under existing exposure rules and never modified as bot-owned trades.

Owner confirmed November1: **STOP ALL TRADES means close every open trade on
the platform's connected trading accounts**, not merely pause new entries.
This explicit root emergency action includes manual positions on those accounts;
routine signal management remains restricted to bot-owned positions. The panel
must show the full account/position scope, including manual exposure, before
execution. This plan does not authorize closing anything in the current session.

The action first blocks new entries, cancels pending entry orders so they cannot
reopen exposure, and submits closes for all open positions. Reconcile fill/cancel
races and every close result. Keep entries disabled until root explicitly enables
them again. Customers have no access to this action. Show requested, in-progress,
partially completed and confirmed-flat states; never equate a click or accepted
request with successful closure. Unknown sends require reconciliation before retry.
If a broker is disconnected or the market is closed, show the outstanding
positions and reason; do not claim they were closed. A separate pause-new-entries
control may exist, but it must never substitute for STOP ALL TRADES.

## 7. Operational dashboard, recovery and debugging

Status dimensions remain separate: process heartbeat, Telegram connection, broker
connection, execution permission, subscription entitlement and reconciliation.
A green process heartbeat alone must never mean “ready to trade.” Show server
timestamps, last successful check, current version/config digest, last accepted
message and explicit blocked reason. Display stale data as stale.

Suggested states: Starting, Ready, Market closed, Broker unavailable,
Entry access expired, Execution paused, Reconciliation required, Stopped,
Heartbeat missing. Root sees the affected accounts and a recommended next action.

Root-only recovery workflow:
1. Inspect incident and current process/account ownership.
2. Request read-only reconciliation with a command ID and expiry.
3. Show expected versus actual broker state and unknown submissions.
4. If reconciliation passes, offer explicit start/resume/restart.
5. Wait for worker acknowledgement and fresh heartbeat before showing Ready.

For a known no-send failure, use bounded retries/local rejection. For an unknown
send, reconcile before retry. A supervised process crash can restart the worker
in **collection/recovery mode**, not blindly enable order submission. Apply
backoff/crash-loop limits. A critical issue may require root intervention; the
product must explain that rather than claim “restart works no matter what.”

Persist structured events in PostgreSQL: incident ID, account/user scope, UTC
occurred/observed/received times, severity, exception type, sanitized traceback,
source revision, signal group/allocation, command ID, preflight checks, native
send-started flag, broker return code, confirmation evidence, retry count,
worker/code version, configuration digest and resolution chronology. Keep raw
secrets, tokens and credentials out of logs. Payment and broker secrets are
encrypted with keys outside the DB, narrowly scoped and rotated; root UI masks
them rather than exposing plaintext.

Use local durable spooling if DB/event ingestion is temporarily unavailable;
ordered idempotent upload on recovery. A process crash must not erase the final
intent. Monitor the scheduler/queue as well as the worker. Preserve append-only
audits for privileged commands, grant changes and incident resolution.

Support debugging through scoped read-only SQL views or sanitized incident exports,
preferably a read replica. Connecting this chat to a DB later does not imply
automatic monitoring, access to credentials, or permission to mutate production.
Test backups and restore, not just creation. Retention limits for detailed logs
are configured; essential payment/order/decision history remains auditable.

## 8. Core data model

| Model/group | Purpose |
|---|---|
| User | Authentication, ownership, timezone, ever-paid marker |
| TradingAccount / AccountCredentialReference | Broker identity, environment, owner, secret reference, lifecycle |
| Package / PackageVersion | Root-defined pricing mode, quantity, currency, trial/extension policy |
| Subscription / BillingPeriod | Anchor, immutable terms, paid period and lifecycle |
| TrialGrant / AccessExtension / ExtensionRequest | Independent, auditable access grants and requests |
| Invoice / Payment / PaymentEvent / Allocation | Amounts and idempotent assignment to the correct invoice/period |
| Entitlement / AccountSlotAssignment | Effective permissions and purchased capacity |
| SignalMessageRevision / SignalGroup / TradeAllocation | Source and exact account-specific trade targeting |
| OrderIntent / BrokerReceipt / PositionSnapshot / Deal | Causal send/confirmation/history, monetary results |
| WorkerLease / Heartbeat / OperationalCommand | Exclusive worker ownership and acknowledged recovery/control |
| Incident / DiagnosticEvent / AdminAuditEvent | Debugging and accountability |

Use database uniqueness/check constraints and transactions for ownership, payment
deduplication, slot allocation and command processing. Keep transport message
IDs separate from internal UUIDs. Never use a shared unscoped ledger for customers.
Migrate existing private records by a verified import with hashes/counts and owner
mapping; preserve the source files. No destructive cutover or dual writer to the
same execution state. Historical missing evidence stays explicitly unknown.

## 9. UI specification

Reference concept: [customer and owner screens](ui/p2_product_dashboard_concept.html).
This is a static, labelled design preview with fictional values, not the product.

The existing concept is a desktop-oriented visual reference, not a completed
mobile app design. Phase 8.2 must implement the adaptive layouts below.

### 9.1 Modern visual system

| Token | Initial color | Purpose |
|---|---|---|
| Navigation | `#142C3B` | Deep navy sidebar and app chrome |
| Primary | `#087F76` | Teal main actions and selection |
| Workspace | `#F4F7F9` | Soft light background |
| Surface | `#FFFFFF` | Cards, sheets and panels |
| Text | `#182F3C` | Primary readable content |
| Warning | `#936000` | Degraded/pending state text |
| Error | `#AE3345` | Faults and destructive actions |

Use shared tokens rather than page-specific colors. Consistent 8px spacing,
readable tabular financial numbers, clear typography, restrained shadows and
modest corners. Status always includes text/icon, not color alone. Verify contrast,
visible keyboard focus and 200% text zoom. Respect reduced-motion preferences.
Light theme first; prepare semantic tokens for dark mode without claiming that
dark mode is already implemented or tested.

### 9.2 Adaptive, app-style layouts

- **Phone (initial target below 768px):** fixed bottom navigation Home, Accounts,
  Trades and More; compact top bar with account switcher; full-screen detail
  routes with a back button; bottom sheets for filters. Replace wide tables with
  summary cards and drill-down details. Respect safe-area insets and the software
  keyboard. Minimum 44px touch targets, no hover-only actions or page overflow.
- **Tablet (768–1199px):** navigation rail, expanding sidebar when space permits,
  and list/detail panes for accounts, trades and incidents. Portrait can collapse
  to one pane; landscape uses the extra width. Never simply stretch phone cards.
- **Desktop (1200px and above):** persistent sidebar, multi-column dashboard and
  sortable tables. Filters, selected account and dates survive layout changes.
- Breakpoints are starting design values; test content at intermediate widths,
  including small phones, rather than using device-name detection.
- Root mobile navigation prioritizes Fleet, Incidents, Users and More. Root
  controls remain permission-checked; customers never receive trading controls.
  A destructive action uses a dedicated confirmation view with scope and progress,
  not a swipe gesture or a button beside ordinary navigation.

### 9.3 Capacitor readiness and delivery

Use the responsive Django website as the current UI source. A future hosted native shell requires a separately tested authentication/transport design; no native build is claimed. Keep
platform features behind adapters. Specify hardware-back behavior, deep links,
app foreground/resume refresh, session expiry and keyboard/safe-area handling.
On resume, fetch current account/incident state; cached "ready" must not imply
the controller is still ready. Do not cache credentials in ordinary web storage
or include broker credentials in the UI bundle.

The previous React Android asset-sync experiment is superseded and is not evidence for the Django-template version. Phase 8.8 requires native device/emulator checks alongside
browser tests; iOS verification needs a suitable macOS/Xcode environment.
App signing, distribution and store release are separate Phase 9 work, not an
automatic result of a responsive website. Native builds are not implemented yet.

Capacitor packages the built web assets into native projects; see its official
[build, sync and device-test workflow](https://capacitorjs.com/docs/basics/workflow).

### 9.4 Screen content and permissions

**Customer navigation:** Overview · Accounts · Trades & Reports · Subscription
& Invoices · Notifications · Help · Profile. Global account/date filters and
timezone label persist. Root-only controls never appear on these pages.

- Overview: subscription/grace deadline, account connectivity, realized and
  unrealized P&L separately, equity chart, latest activity, unresolved notices.
- Accounts: masked broker login, balance/equity timestamp, connection status,
  slot usage, account-add wizard and ownership validation.
- Trades: group -> TP1/TP2 allocations -> broker deals; manual trades labelled
  separately. Deposits/withdrawals are not trading profit. Explain why a signal
  was skipped or a management instruction did not execute. Filters/export and
  explicit incomplete-data labels; no fabricated win rate when data is missing.
- Subscription: plan, price formula, billed slots, calendar renewal date,
  effective access end, extension used/remaining, invoices, payment and requests.
  Expired users can still renew and inspect reports. No customer trading toggle.
- Help/status: customer-specific status and plain-language incident explanation;
  commands to operate infrastructure are root-only, not instructions customers
  can use to start unauthorized workers.

**Root navigation:** Fleet overview · Users · Accounts · Packages · Billing &
Extensions · Controllers · Incidents · Audit trail · Settings.

- Fleet view: ready/paused/offline counts, exposed accounts, payment expiry queue,
  heartbeat freshness and failures; direct links to account incident timelines.
- User view: subscription history, trial eligibility, package/capacity, extension
  request decisions, date preview and audit of every change.
- Package editor: per-account vs bundle, editable price/currency/bundle size,
  trial default, version/effective date and live example calculator.
- Controller detail: last error with evidence, read-only reconcile, guarded
  start/resume/restart, action progress and safe copyable CLI fallback.
- Global controls: prominently labelled scope and operation; no arbitrary trade
  entry screen. Dangerous actions require explicit confirmation and root MFA.

All screens need loading, empty, stale, permission-denied, error and success states.
Tables support pagination/sorting, never unbounded downloads of private logs.

## 10. Phases, deliverables and gates

These are subphases of existing Phase 8; prior P2 phases are not renumbered.

| Phase | Deliverable | Completion gate | Current status |
|---|---|---|---|
| 2.1–2.2 | Operational evidence and ten-day acceptance | Reconciled coverage and failures, not day count alone | Open |
| 2.3 | Remaining interpreter/linking and execution repairs | Full-sequence regressions plus broker evidence | Partly implemented; known cases remain |
| 8.1 | Django API skeleton, PostgreSQL, accounts.User, tenant permissions, frontend/API contract | Clean DB migrations, root/user login, cross-user denial | Foundation/User/identity/MFA implemented locally; real owner and email-delivery acceptance open |
| 8.2 | Django templates, homepage, customer/root screens and responsive layouts | Responsive navigation, state layouts and tested customer/root forms | Homepage, customer/root templates and React removal completed locally; native acceptance remains |
| 8.3 | Packages, periods, trials, extensions and invoices | Agreed date examples, property/boundary/concurrency tests | Billing core/root workflows and bounded renewals implemented; deployment scheduling and final payment terms remain |
| 8.4 | Payment adapter and entitlement service | Manual receipt replay, capacity race and expiry tests; webhook tests when a provider is added | Capacity/idempotent registration and manual Binance/USDT receipt adapter implemented; real payment acceptance, broker ownership and worker enforcement remain; automated provider deferred |
| 8.5 | Per-account events, reports and incidents | Broker-to-report totals and isolated logs verified | Reporting/diagnostic read models and UI tested; actual ingestion and broker reconciliation remain |
| 8.6 | Root controls and worker bridge | Authorized/idempotent commands, leases, fault isolation | Durable fake-adapter contracts plus private HMAC FastAPI implemented/tested; real worker/start/restart/close-all gates remain |
| 7.1–7.2 | MetaApi integration and separate migration acceptance | Account compatibility + controlled demo migration tests | After existing acceptance; not implemented |
| 8.7 | Deployment, backups, alerts, support tools | Restore and failure drills; secrets and tenant isolation | MFA/identity code, local restore and readiness tested; real mail/hosting/alerts/off-site recovery remain |
| 8.8 | Integrated browser/system and native-shell acceptance | Staging journeys, device checks and multi-account demo sign-off; unavailable platforms explicitly blocked | Django-template cumulative local acceptance passed; current counts in product_django_migration_20261102.md; real payment/worker/native/staging acceptance remains |
| 9 | Limited customer/live-money launch | Separate owner approval and release review | Not authorized |

Suggested order: 8.1 -> 8.2 -> 8.3 -> 8.4/8.5 -> 8.6 -> 8.7 -> 8.8.
Phase 7 can join once operational acceptance allows it; fake adapters support
web development before then. **At 8.8, with the execution adapter and demo gates
passed, the multi-user product is ready for a controlled demo pilot.** It is not
automatically authorized for real-money sale/execution. Define written release
criteria and known limitations before Phase 9; do not promise a date based solely
on the number of trading days. Existing-user pricing/risk migration is separate.

## 11. Test and browser-navigation plan

1. **Unit/date tests:** exact expiry instant, month29/30/31, leap year, timezone,
   DST, active-grace renewal, post-suspension remaining-time renewal, default and
   individual trial extensions, paid-user trial denial, extension limits and
   automatic-day inclusion. Clock-controlled tests; no month-long waiting.
2. **PostgreSQL integration:** migrations from an empty DB; authentication and
   constraints; simultaneous fifth-account attempts; duplicate payments; extension
   approval vs expiry; transaction rollback; tenant-scoped rows and background jobs.
3. **Execution integration:** paid->grace->expired during queued signal and between
   TP1/TP2 sends; only still-eligible sends proceed; manage already-open allocation;
   pending fill/cancel races; risk checks remain unchanged; partial groups explicit.
   Late renewal never replays stale signals. Worker A failure leaves B operating.
4. **Operational faults:** stale quotes, order rejects, lost acknowledgement,
   terminal/network outage, process kill after intent and after send, duplicated
   commands, DB/queue outage, old-worker lease, crash loops, restart/reconciliation,
   callback outage, stop-all partially acknowledged and broker market closure.
   Root stop-all includes manual positions in its explicit scope, cancels pending
   entries, reconciles concurrent fills, and remains latched until root re-enables
   entries. Routine subscription expiry must not accidentally invoke stop-all.
5. **Browser automation:** Playwright/pytest with separate owner, user A and user B
   sessions; deterministic seeded PostgreSQL fixtures, fake broker/payment provider.
   Retain failure screenshots/traces; CI runs repeatably without this chat.
   Cover 360/390px phone, 768/1024px tablet and 1440px desktop widths, intermediate
   resizing, portrait/landscape, touch targets, overflow and text zoom. Verify
   bottom navigation, rail/sidebar, list/detail transitions and all UI states.
   Browser emulation does not count as native testing: separately test Capacitor
   back navigation, keyboard, safe areas, suspend/resume, deep links and revoked
   login on a device/emulator. Report unavailable iOS/Android coverage explicitly.
6. **Integrated browser walkthrough here:** use the available browser navigation
   tools on the local/staging app to click login, account-add, pricing calculator,
   checkout sandbox, invoices, extension requests/approvals, expiry screens,
   reports, root incidents and recovery controls. Verify visible UI plus underlying
   test-state changes. Reload/back navigation, double-clicks, expired sessions,
   keyboard and mobile widths included. No production payment or orders in UI tests.
7. **Security/authorization:** direct forbidden URLs and POSTs, customer attempts
   to stop/start or grant access, cross-account export/log reads, invalid webhook
   signature/replay, credential redaction, root sessions and restore permissions.
8. **Performance and acceptance:** measure multi-account event fan-out and dashboard
   response on target hosting; set capacity limits from measurement. Reconcile
   reports with broker history. Zero critical tenant leaks/duplicate orders or
   unresolved payment-entitlement errors before pilot. Test results are published
   by phase with exact environment and fake vs broker evidence labelled.

Historical planning snapshot (superseded by the implementation checkpoints and current phase table): no application tests or Django migrations were run in the initial planning turn. Browser
verification of the local concept was blocked by the integrated browser's file-URL
security policy; no workaround or alternate browser was used. Static HTML checks
verified unique IDs, both role panels and absence of external resources/form
endpoints. Date arithmetic for the15-day examples was checked separately. This
does not validate navigation, responsive rendering or any functional gate.
Current setup/run/test commands are now in docs/product_platform_commands.md. Broker presets remain unchanged.

## 12. Decisions to resolve before dependent implementation

- Late-payment remaining-time and root stop-all definitions are now confirmed.
  Subsequent renewal-anchor default and subscription-expiry treatment of existing
  positions must be explicit in final terms; expiry is not a root stop-all command.
- Payment provider/business country/currency, automatic vs customer-initiated
  renewals, proration and refund policy before payment work.
- Production account connection/hosting method and deployment budget before
  provisioning; existing MetaApi order of work is retained.

Sources checked for engineering planning:
- [Django custom User and first migration](https://docs.djangoproject.com/en/5.2/topics/auth/customizing/).
- [Calendar billing anchor examples](https://docs.stripe.com/billing/subscriptions/billing-cycle) — reference only, provider not chosen.
- [PostgreSQL row security and bypass roles](https://www.postgresql.org/docs/current/ddl-rowsecurity.html).
- [Playwright pytest/browser traces](https://playwright.dev/python/docs/test-runners).

## Historical first checkpoint: Phase 8.1 (November 1)

See `product_platform_progress.md` and `product_platform_commands.md`. Separate
Django5.2.18 environment and PostgreSQL18 cluster; custom User initial migration,
read-only tenant-scoped account API, session/CSRF/login throttle, root-only status.
Twelve DB tests and one Chromium navigation test passed. First browser attempt
ran before the browser download finished; rerun passed after installation.
At that initial checkpoint these features were still open. Subsequent work below implemented root MFA and customer verification/password reset; actual delivery, execution connection and deployment remain release gates. No demo/risk/ML changes.

## Customer identity checkpoint

Customer registration, email verification/resend and password recovery now work locally with CSRF, expiry, single-use tokens, throttling and fixed-origin links. Verification requires the registration password; reset invalidates old sessions. Neither flow grants a subscription or trading access. Sixteen backend tests and one complete Chromium registration/recovery journey passed (17 total). Real email delivery remains disabled pending SMTP setup and delivery acceptance. Demo trading, risk settings and ML were not changed.

## Renewal maintenance checkpoint

Added bounded, repeatable billing_tick renewal processing, with subscription locks and payment-period rechecks. Fixed delayed invoice creation retroactively consuming grace days that were never available. All 41 billing/backend/browser checks passed, including concurrent jobs, late payment accounting and customer invoice display. Five frontend tests, production build and Android asset sync also passed. No payment, message or order is sent; no scheduler was installed. Browser identity pages now explicitly suppress referrers.

## Payment direction confirmed: manual Binance/USDT (November 1)

The owner chose Binance Pay and USDT wallet transfers first; a future UK company
and card/payment-provider integration remain a later migration. Interpreting
"TEC20" as TRC20 (TRON). Provide BEP20/BNB Smart Chain, TRC20/TRON, ERC20/Ethereum,
Arbitrum One, Polygon and Solana setup presets. Presets are not a claim that the
owner's Binance account currently supports every route. Each receiving route must
be configured and checked by the owner before customers can use it.

Implemented Phase 8.4 manual payment workflow: immutable receiving-instruction versions, explicit
USDT invoice quotes, customer transfer-reference submission and root receipt
verification/approval. Customer claims/screenshots never activate access. Root
must verify actual credited receipt, asset, network, destination, amount and time;
atomic settlement prevents duplicate subscription extensions and reuse of a
receipt across invoices. No API credentials, automatic blockchain watcher,
withdrawals, refunds or recurring charges are included. USD package amounts must
not silently become USDT: the root explicitly quotes the required USDT amount.
Wallet-address QR and original Binance Pay QR payload remain distinct. No real
receiving address or Pay ID is configured by Codex.

This is authorized product work only; existing demo trading, risk and ML stay
untouched. Actual payment acceptance requires configured destinations and a
verified end-to-end receipt test, separate from synthetic browser/unit tests.

## Django template migration (November 1)

Owner replaces React/Vite with one Django-template website. Sequential phases: 8.2a homepage/navigation; 8.2b customer screens; 8.2c owner screens; 8.2d remove React after parity; 8.3-8.5 feature regression; 8.6 private HMAC FastAPI and simulated worker checks; 8.7 startup/security/recovery; 8.8 cumulative browser acceptance. Preserve PostgreSQL configuration (currently port5432), custom User, billing and all data. No demo/risk/ML changes. External payment/mail/worker/hosting/native gates remain pending.

## Current sequential implementation checkpoint — November 2, 2026

- **8.2a–8.2d done locally:** public homepage and identity pages; customer pages; owner pages; React retirement after feature parity tests.
- **8.3–8.5 local regression done:** subscription/date/extension rules, manual payment and account capacity, reports/CSV/incidents retain their backend enforcement.
- **8.6 private interface done locally:** scoped HMAC keys, timestamp/nonce checks, encrypted secrets, simulated concurrent-account work and idempotency/failure tests. Real trading integration remains explicitly disconnected.
- **8.7 local recovery/security checks done:** PostgreSQL5432 backup and disposable restore verified, clean identity URLs, startup commands and release blockers documented.
- **8.8 local browser acceptance done:** actual Django forms/navigation, responsive layouts and PostgreSQL tests. This is not production or broker acceptance.

Next implementation from this plan is the isolated account-worker/report ingestion adapter and entitlement enforcement contract (8.4–8.6), followed by separately authorized broker validation. This must not attach to or alter the current demo controller under the present no-touch instruction. Independent deployment work requires the actual hosting/domain/mail inputs. Owner enrollment, real receiving-route/QR checks, production scheduling, off-site recovery and native acceptance remain open. ML belongs to the other chat.
