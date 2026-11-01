# Product platform API contract (local development)

Base: `/api/v1/`. Browser requests use the Django session cookie. Call GET session
first and send its `csrf_token` as `X-CSRFToken` on every POST; login rotates it.
All financial/account views are private and use no-store responses. No API in
this release sends orders or connects to the trading application's ledger.

| Route | Method | Authorization | Purpose |
|---|---|---|---|
| health/ | GET | Public | Web process health, execution_connected=false |
| session/ | GET | Public | Current user/role or null; CSRF token |
| login/ | POST | CSRF | Username/password; rate limited |
| logout/ | POST | CSRF | End web session only |
| accounts/ | GET | Signed in | Own account metadata; root fleet scope |
| accounts/{uuid}/ | GET | Owner/root | Other customer's UUID returns404 |
| root/status/ | GET | Root | Web account counts; execution controls disabled |
| packages/ | GET | Signed in | Active package versions; root sees inactive too |
| packages/ | POST | Root + CSRF | Create immutable economic terms |
| subscription/ | GET | Signed in | Own entitlement/invoices only |
| extension-requests/ | POST | Signed in + CSRF | Request only; cannot grant access |
| root/customers/ | GET | Root | Customer access overview and pending requests |
| root/trials/ | POST | Root + CSRF | Grant eligible user's trial |
| root/subscriptions/{uuid}/extend/ | POST | Root + CSRF | Direct extension with expected revision |
| root/extension-requests/{uuid}/ | POST | Root + CSRF | Approve/decline within policy |

Package POST fields: name, version, mode (`per_account`/`bundle`), price (decimal
string), currency (three uppercase letters or USDT), bundle_size. Per-account mode uses1.
Trial POST fields: owner (User public UUID), package(UUID), slots(integer),
days(integer or null for policy default). Extension request: days, reason.
Decision: approve(boolean), reason. Repeating a decision cannot extend twice.

Unauthenticated401, non-root403, foreign resource404, invalid input400,
duplicate pending request409, rate-limited429. Do not retry a mutation blindly:
inspect its record and reconcile uncertain outcomes. Package name/version and
pending requests have database uniqueness constraints.

Internal `settle_verified_invoice` is called by the root-only manual USDT review adapter after explicit owner receipt verification. Automated webhook settlement remains unavailable until a provider/signature contract is selected. A browser success page never
activates access. Billing grants currently affect only this isolated product DB,
not running trading accounts. Owner MFA and registration/reset code are implemented; actual owner/mail setup and native session transport remain production release gates.

Direct extension fields: days, reason, expected_revision from root/customers.
A stale revision returns409 rather than adding trial days twice. For paid access,
days means total days beyond paid expiry; trial days add to the trial end.

Phase 8.4: POST accounts/ accepts label, broker, server, login (digits),
environment (demo/live), request_id (UUID). Requires active own entitlement and a
free subscription slot. Returns 201 on creation, 200 for identical retry, 400 for
changed request, duplicate identity, invalid metadata or no capacity/access; 503
if fingerprint configuration is missing. No broker password is accepted. The
response is draft metadata with execution_connected=false. This does not verify
broker ownership or enable trading.

## Phase 8.5 read-only reports

GET reports/ and reports/export/ accept account UUID (or all), start/end dates
(UTC, end exclusive, maximum 366 days), origin (all/bot/manual/unknown), and
nonnegative offset. JSON pages contain at most 100 accounting rows, total count
and whole-window totals per currency. CSV is bounded to 10,000 records; reduce
its window when rejected. Trading net includes profit, commission, swap and fee;
cash flow is separate. Partial deals are not complete signal-trade statistics.
Every response is tenant scoped and private/no-store; foreign UUIDs return 404.

GET observations/ accepts account UUID/all and returns the latest stored state
and up to 100 diagnostic events. An observation over 120 seconds old is unknown,
with its last reported state retained. No heartbeat is unknown, not healthy.
Status here is evidence from storage, not a broker probe. POST is not supported.

Internal reporting/services.py accepts typed deal/observation evidence with aware
occurrence and arrival timestamps. Stable per-account IDs deduplicate retries;
changed evidence under the same ID is rejected. Diagnostic input is a structured
allowlist, not arbitrary raw logs/credentials. These functions have no network or
execution side effects. Actual worker ingestion/authentication, broker history
reconciliation and corrections are still unconnected. Records are application
append-only, not cryptographic or database-administrator tamper protection.

## Phase 8.6 operation history

GET root/commands/ returns the latest 100 command records with transitions and
simulation flags. Root only; customers get 403. POST always returns 503 because
actual execution is disconnected. No endpoint can close positions or restart a
controller. Internal request_simulation accepts root intent only and writes to
the isolated product database. FakeBroker has no network access; reconciliation
and close-all tests are synthetic. Do not call this a production worker bridge.

GET root/readiness/ is root-only and reports schema connectivity plus explicit
release blockers. It never returns credentials or claims demo acceptance. It is
not a trading-controller health endpoint. Public health/ only measures web-process
availability; neither endpoint sends broker commands.

## Root MFA

POST login/ accepts an additional otp string for owners. Root password alone never
creates a privileged session when MFA is required (default on). Missing/rejected
code returns 400 root_mfa_required; broken encryption configuration returns 503.
After verification the session carries the authenticator version. Reset revokes
that version across API and Django admin sessions. Secrets are encrypted, accepted
time steps are single-use under row locks, and persistent failure throttling is
shared across browser sessions. Enrollment/reset is local operator CLI only; no
public endpoint discloses the seed. Customer login is unchanged. Root MFA is always
required outside DEBUG. Root email/password recovery and native auth remain separate.

## Customer identity

POST /api/v1/register/ accepts username, email, password. Eligible signup remains
inactive until verification. POST /api/v1/verify-email/request/ and
/api/v1/password-reset/request/ accept email and return the same generic result
for known/unknown eligible addresses. Confirm endpoints replace request/ with
confirm/ and accept uid, token, password. Verification needs the original signup
password; reset needs a new validated password. All routes require CSRF and are
rate-limited/no-store. Links use configured WEB_PUBLIC_URL, never request Host.
No public endpoint sets roles, grants access or bypasses root MFA.

Renewal maintenance is an operator command, not a public API. billing_tick creates due invoices with bounded batches; GET subscription exposes the resulting invoice and grace state. It cannot settle payment or authorize an order.

## Manual Binance/USDT adapter

GET payments/ returns own quotes/claims; root additionally sees receiving routes,
unpaid invoices and network presets. POST payments/claims/ accepts quote UUID and
reference only. It cannot approve payment. GET payments/quotes/{uuid}/qr/ returns
an authenticated, no-store, locally generated SVG only for payable quotes with
configured QR payload. Cross-user requests return 404.

Root + MFA + CSRF endpoints:
- POST root/payments/routes/: label, method(wallet/binance_pay), network,
  destination, qr_payload, receiving_verified:true.
- POST root/payments/routes/{uuid}/retire/: reason. Historical rows remain.
- POST root/payments/invoices/: owner(public User UUID), package(UUID), slots.
- POST root/payments/quotes/: invoice(UUID), route(UUID), amount_usdt(decimal string),
  expires_at(aware ISO timestamp). Active quote per invoice/route; changed terms
  supersede that route's previous quote without rewriting it.
- POST root/payments/claims/{uuid}/review/: approve(boolean), reason,
  verified_reference, received_amount_usdt(decimal string or null on rejection),
  received_at(aware ISO or null), credited_confirmed(boolean).

USDT package/invoice currency is supported natively. Old USD invoices require an
explicit USDT quote. Approval is manual, not a claim that a network API confirmed
funds. Full process and limitations: product_manual_payments.md. Requests never
send a broker order or start/stop a trading controller.

## Django pages and private worker boundary (November 2, 2026)

Public homepage is `/`; identity pages are `/login/`, `/register/`, `/forgot-password/`, `/resend-verification/`, `/verify-email/`, `/reset-password/`. Identity links transfer uid/token into a purpose-specific server-side session and redirect to a clean URL before rendering HTML. Tokens are still checked for validity and expiry by the existing identity service. Reverse-proxy logs must redact identity-link query strings.

Authenticated pages: `/overview/`, `/accounts/`, `/accounts/{uuid}/`, `/trades/`, `/subscription/`, `/notifications/`, `/profile/`, `/help/`, `/more/`. Owner pages: `/users/`, `/packages/`, `/incidents/`, `/controllers/`. Forms POST only to allowlisted `/actions/{name}/` routes and retain CSRF/owner/tenant checks. Logout requires POST. No React/Vite server is involved.

An optional separate FastAPI worker service uses HMAC, not Django browser sessions. It defaults off and exposes simulated command reads/execution only. See product_worker_security.md for exact signing, scopes, replay protection and provisioning. It has no real broker-order endpoint.

## Read-only broker captures — Phase8.5 (November2)

GET `/api/v1/broker-snapshots/` uses the same authenticated tenant scope and optional account UUID filter as reports. It returns the latest capture per visible account (maximum100), balance/equity/credit/margin/floating P&L, captured open positions, history interval/counts/net/cashflow and observed/received timestamps. More than120seconds old is stale; none is unavailable. It never claims controller health or execution connectivity. A late imported older snapshot does not replace newer state.

Trusted local CLI `product_report_collect` runs the allowlisted MT5 read client and passes its private capture to `product_report_import`. Registration of an owner's own reporting-only account requires an explicitly named active superuser; it grants no entitlement or execution permission. Existing customer accounts require their exact identity fingerprint/environment. There is no browser upload or public evidence-ingestion endpoint in this subphase. HMAC worker endpoints remain simulation-only.

Broker history rows currently support BUY/SELL entries/exits/reversals/close-by and balance/credit/bonus cashflow rows. Unsupported accounting corrections/standalone charges are rejected explicitly instead of silently dropped or mislabelled. Deal attribution stays unknown until matched to execution-ledger evidence. Amounts use an8decimal-place storage contract; MT5 binary floating-point noise is normalized within that precision. Real source files remain private/ignored.


## Owner controller evidence (8.5c)

GET `/api/v1/root/controller-evidence/?offset=0` requires an authenticated active owner with the normal MFA gate. Results are scoped to the importing owner. Customers receive 403. Returns separate latest status/halt/recovery records, freshness, received timestamps and up to 100 paginated events. `controls_enabled` and `current_process_verified` remain false. A heartbeat older than 30 seconds or in the future is unknown; a fresh saved status still does not establish current broker readiness. Diagnostics never overwrite status. The engine file modification time is labelled as such, not claimed as fault occurrence time.

`product_controller_collect --owner USERNAME` is a local file-only adapter, not a public ingestion endpoint. The append-only `ControllerEvidence` model stores sanitized owner-workspace records with content-derived IDs for repeated/rotated-file deduplication. Legacy logs lack verified tenant binding, so no customer account attribution is attempted. Files are bounded and read without importing trading modules. Malformed complete data or a changing file aborts the atomic import; incomplete trailing JSONL is deferred and reported. Raw logs, account IDs, balances and credentials are not stored. Automatic refresh, live process checks, signed per-account telemetry and operational alert delivery remain separate work.
