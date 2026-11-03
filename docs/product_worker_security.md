# Private FastAPI worker interface — Phase 8.6

Live-message continuation: [product_live_message_transport.md](product_live_message_transport.md).
New TLS-only routes, all separately disabled by WEB_LIVE_SIGNALS_ENABLED=0:

| Route | Scope | Binding |
|---|---|---|
| POST /v1/streams/{id}/receipts/ | signals.publish | Publisher's assigned channel stream |
| POST /v1/accounts/{uuid}/message-claim/ | signals.consume | Account assignment and current worker lease |
| POST /v1/accounts/{uuid}/message-ack/ | signals.consume | Same account, worker, lease epoch and claim token |

No publisher or consumer key can authorize an order without native.authorize and
its separate approval/risk gates. Internal trusted provisioning now includes
`worker_key create-publisher --label LABEL --stream STREAM_ID`; this creates an
uncredentialed channel-only identity, no process or route. No real publisher,
key, route or consumer process was created in this implementation.

This interface supports simulated command records and, as of November3, a separately disabled account-specific native authorization endpoint. It does not dispatch native orders. It is disabled by default. It cannot place orders, connect MT5, change broker accounts, or start/stop/resume the existing demo controller. No real worker credentials were provisioned during implementation.

The customer website is one Django-template application. FastAPI is an optional, separate internal service in the same repository, with the same PostgreSQL models. FastAPI alone does not make trading concurrent: account leases, durable command state, worker isolation and broker adapters provide that behavior. Browser users use Django sessions, CSRF and owner MFA. **Never embed an HMAC shared secret in JavaScript, HTML or a mobile app.**

## Authentication and authorization

- HMAC-SHA256 authenticates exact request contents. It is not encryption: HTTPS is required separately.
- Each credential belongs to one active worker, has explicit account assignments and scopes, expires after 1–90 days and can be revoked. Secrets contain 32 random bytes encoded as hex and are encrypted at rest with a separate Fernet key.
- A request timestamp must be within 60 seconds of server time. Nonces are unique per credential in PostgreSQL, so replay protection survives processes/restarts. Concurrent repeats have one authentication winner.
- Nonce consumption commits before command work. A failed business operation does not permit replay. Retrying uses a fresh timestamp/nonce/signature but the **same durable command ID**; command state/leases prevent duplicate simulated effects.
- Authentication checks account ownership and scope before work. Requests cannot select another worker's account. Key revocation affects subsequent authentication; it cannot undo an already accepted operation.
- Each key has a persistent limit of 120 authenticated attempts per minute. Duplicate critical headers and oversized bodies are rejected. Body limit is 64 KiB. Invalid signatures, stale requests and scope denials return explicit codes. Database/auth-key failures fail closed.
- HMAC comparison is constant-time. Logs/audit records omit signatures, shared secrets and request bodies. HTTP responses are private/no-store. Documentation/OpenAPI endpoints are disabled.
- This is application-level protection, not a claim of completed production security acceptance. Production still needs private networking/firewall rules, TLS certificate management, proxy request-size/rate controls, encrypted backups, secret recovery, monitored clocks and an independent review. Do not trust arbitrary forwarded headers.

## Protocol version 1

Headers:

```text
X-Worker-Key: credential UUID
X-Worker-Timestamp: integer Unix seconds
X-Worker-Nonce: fresh lowercase hexadecimal string, 32–64 characters
X-Worker-Signature: lowercase HMAC-SHA256 hex digest
Content-Type: application/json (POST only)
```

Canonical input is UTF-8, seven lines joined with LF, **no trailing LF**:

```text
signaldesk-worker-v1
<canonical credential UUID>
<UPPERCASE HTTP method>
<exact raw path, plus ? and exact raw query when present>
<timestamp header>
<nonce header>
<SHA256 hex digest of the exact body bytes>
```

Sign with the **UTF-8 bytes of the issued hex secret string**, not its decoded binary bytes. The reference implementation is `web/worker_gateway/security.py:signature`. Serialize a JSON request once, then sign and send those identical bytes. Do not reorder query fields, normalize the path or reserialize the body after signing. GET has an empty body. Use a fresh random nonce even after a failed response.

## Implemented routes

| Route | Scope | Behavior |
|---|---|---|
| GET /v1/accounts/{uuid}/commands/ | commands.read | Up to 100 simulated command records for an assigned account |
| POST /v1/accounts/{uuid}/simulate/ | simulation.execute | Executes an existing simulated command using FakeBroker only |
| POST /v1/accounts/{uuid}/native-grant/ | native.authorize | Fresh account/policy/lease grant only; requires TLS and WEB_NATIVE_GRANTS_ENABLED=1, disabled by default |

Simulation JSON contains exactly `command_id` (UUID) and `mode` (`ok`, `reject`, `lost_ack`, `late_fill`, `crash`). An unknown acknowledgement remains uncertain; a fresh HTTP signature does not authorize resending it. A wrong account, non-simulated command or malformed payload cannot dispatch. Responses explicitly report simulated=true and orders_sent=0.

## Optional operator setup — not needed for the website

Edit **web/.env**, not the trading .env. Keep the gateway disabled unless testing this internal boundary. Generate a separate private Fernet encryption key and put it in WEB_WORKER_ENCRYPTION_KEY; do not reuse WEB_SECRET_KEY or WEB_MFA_ENCRYPTION_KEY. Loss of this key makes stored worker secrets unreadable. No actual worker account assignment or secret is supplied here.

For local simulation only: WEB_WORKER_GATEWAY_ENABLED=1 and WEB_WORKER_ALLOW_LOOPBACK_HTTP=1 with WEB_DEBUG=1. This exception accepts HTTP only from loopback and is unavailable in production. Keep WEB_WORKER_ALLOWED_HOSTS restricted. Run from the repository root:

```powershell
.\web\.venv\Scripts\python.exe -m uvicorn worker_gateway.api:app --app-dir web --host 127.0.0.1 --port 8019 --no-proxy-headers
```

Ctrl+C stops only that interface. The ordinary website still runs with Django on8000. For deployment, configure verified TLS/private transport; do not expose the development HTTP listener publicly.

Trusted server commands (replace UUID placeholders with intended product account/worker IDs):

```powershell
.\web\.venv\Scripts\python.exe web/manage.py worker_key create-worker --label local-simulation --account ACCOUNT_UUID
.\web\.venv\Scripts\python.exe web/manage.py worker_key issue --worker WORKER_UUID --scope commands.read --scope simulation.execute --days 30
.\web\.venv\Scripts\python.exe web/manage.py worker_key list
.\web\.venv\Scripts\python.exe web/manage.py worker_key revoke --key KEY_UUID
.\web\.venv\Scripts\python.exe web/manage.py worker_nonce_cleanup
```

Issuance prints the secret once for private storage in the worker's secret store. Never paste it into chat, logs or source files. Rotate by issuing a replacement scoped key, updating the intended worker privately, then revoking the old key. Cleanup removes at most 1,000 expired nonce records; it preserves unexpired nonces, credentials and audit events. No command here starts a worker or sends orders.

## Verification

```powershell
.\web\.venv\Scripts\python.exe web/scripts/test_product.py worker_gateway
```

19 tests cover altered body/path/query/method, nonce replay including concurrent requests, timestamp boundaries, scopes, cross-account targeting, disabled/expired/revoked keys, rotation, HTTPS/host handling, duplicate headers, body limits, rate limits, database failure, encryption-key failure, command idempotency, crashes, lost acknowledgements and two accounts concurrently. Synthetic credentials are disposable test data. This evidence does not certify a real broker adapter, network deployment or throughput target.

Common responses: 401 authentication/stale/key failure; 403 scope; 409 replay or command not ready; 429 rate limit; 503 disabled gateway or unavailable security/storage. Correct the underlying condition. Do not bypass authentication or blindly retry an uncertain broker action.

## Native authorization transport checkpoint — November 3

`native-grant` takes exactly epoch, operation, request_digest, account_key,
settings_digest, identity and terminal_path. Worker identity comes from the
credential; the account comes from the signed URL. No caller timestamp for business
authorization, worker override, extra JSON field or duplicate field is accepted.
A verified enabled AccountExecutionApproval must match the exact account, slot,
credential enrollment version and settings digest. Grant validity is at most
three seconds, capped by approval/lease expiry. Entry entitlement is rechecked;
existing-trade management has separate billing behavior and still needs approval
and native ticket/risk checks. No approval record is created by this endpoint.

The root-venv GrantClient implements the same canonical signature, verified TLS,
two-second socket timeout, bounded response and no redirect/automatic retry.
There is no live worker lifecycle or message coordinator connected to it yet.
It cannot prove a fill, resolve unknown submissions or certify host failover.
No real keys/approvals were created, no gateway was started, and no actual .env
flag was changed. WEB_NATIVE_GRANTS_ENABLED=0 is documented in web/.env.example.
Unlike simulation, native grants reject plain HTTP even on loopback.

Test without running the gateway:

```powershell
.\web\.venv\Scripts\python.exe web/scripts/test_product.py worker_gateway operations.test_native_authorization
.\venv\Scripts\python.exe -m unittest discover -s tests -p test_p2_account_authorization_client.py
```

See product_account_adapter.md for current limitations and the next integration.
