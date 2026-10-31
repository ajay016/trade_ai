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
string), currency (three uppercase letters), bundle_size. Per-account mode uses1.
Trial POST fields: owner (User public UUID), package(UUID), slots(integer),
days(integer or null for policy default). Extension request: days, reason.
Decision: approve(boolean), reason. Repeating a decision cannot extend twice.

Unauthenticated401, non-root403, foreign resource404, invalid input400,
duplicate pending request409, rate-limited429. Do not retry a mutation blindly:
inspect its record and reconcile uncertain outcomes. Package name/version and
pending requests have database uniqueness constraints.

Internal `settle_verified_invoice` is exercised with synthetic payment evidence
only. There is deliberately no public settlement/webhook endpoint until the
provider and signature contract are selected. A browser success page never
activates access. Billing grants currently affect only this isolated product DB,
not running trading accounts. Root MFA, registration/reset and native session
transport remain production release blockers.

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
