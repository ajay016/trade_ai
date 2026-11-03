# Windows MT5 fleet: first implementation evidence

## November3 follow-up: actual two-demo read-only verification

Both running replacement terminals were verified as demo accounts and registered
under the owner. Exness matches the historical product identity. One bounded
fleet tick checked two separate processes: both READ_ONLY_READY, both0positions/
0pending,0orders sent. Deliberately using each other's terminal path returned
IDENTITY_MISMATCH in both directions without modifying bindings. Exness scheduled
reporting recovered to CAUGHT_UP/0failures/LastTaskResult0 at15:26 Dhaka.
IC Markets incremental deal-report scheduling is not yet configured; its ongoing
connection observations are enabled.42 focused controls/fleet/browser tests passed
for verified terminal relocation. This supersedes the earlier missing-terminal
blocker below, not the remaining execution/provisioning/customer acceptance gates.

## Scope and conclusion

Implemented Phase8.6c.1 and the read-only process/recovery subset of8.6c.2/f.
Windows MT5 is selected; MetaApi is deferred. This is a connection-worker
foundation, **not a completed multi-customer trading engine**.

New demo-account registration queues connection work transactionally. Hosts have
bounded slots and concurrency; PostgreSQL locks and unique constraints prevent
duplicate assignments. Compatible free slots are reused as customers arrive.
Additional hosts can drain the same durable queue without changing the customer
model. Real slots currently require a preconfigured terminal/account fingerprint.
Credential enrollment and automatic terminal provisioning are still pending8.4e.

Each observation executes in its own bounded Python process. Native checks attach
to the configured running terminal, verify demo mode and exact account identity,
read position/pending counts, and disconnect their own IPC client. They do not
call login, order_send, the legacy controller, resume or risk-setting migrations.
Worker crashes/timeouts and unavailable terminals retry independently with5–300s
backoff. Lease expiry and generation/token checks reject late results. Identity
mismatch blocks only its account. An operator can request recheck without deleting
incident evidence. Order-aware recovery remains a distinct unimplemented gate.

## Automated evidence

- Initial25-test run exposed three fixture errors: repeated blank emails violated
  the custom User email constraint. Corrected fixtures to use unique test emails.
- Focused PostgreSQL/worker/trading/browser run: **37 tests passed,30.595s**.
- Full product regression: **288 tests passed,251.609s**, including16 Chromium
  browser journeys. Expected authorization/CSRF/host rejection logs are negative
  tests, not application crashes. FastAPI TestClient reports an upstream httpx
  deprecation warning; no dependency changes in this task.
- A final recheck regression was added after that full run;26 focused tests passed
  in20.688s. Do not count overlaps twice. November3 adds observer UI/CLI and
  reporting diagnostics:302 full product tests passed, with17 browser journeys;
  see current_project_handoff.md and product_account_operations.md.
- Scale sequence:100,200,300 simulated customers, each with two accounts;
  200/400/600 unique placements across six simulated hosts.96 bounded observations
  exercised across those hosts. This is scheduling evidence, not600 live terminals,
  MT5 throughput, customer fills or production-capacity certification.
- Actual spawned fixture child processes tested success, abrupt exit and timeout;
  retry recovered while the peer stayed healthy. Other faults use injected broker
  boundaries. PostgreSQL tests race host assignment and duplicate supervisors.
- Chromium verifies owner fleet failures/recovery at390/768/1440px, no overflow,
  customer denial and automatic connection request after account registration.
- Django system check passed; migration consistency check found no changes.

## Operator actions and real limits

Created a private40-table product backup, then applied additive operations0002 to
the existing PostgreSQL5432 product database. Registered `local-pc` with capacity3
and concurrency3 for observations. One existing owner-demo account was registered
as a terminal slot. This does not change the legacy trading group's capacity.

Installed `TradeAI-ReadOnly-Fleet-local-pc` as a limited interactive Windows task,
every minute and at sign-in, no wake and no overlapping task instances. Verified
LastTaskResult0 and bounded tick logs. MT5 disappeared during the owner's second
installation work; actual ticks returned WAITING_FOR_MT5 and persisted retries.
No successful real multi-account connection is claimed from those observations.

The owner was guided to the MT5 installer Settings/folder screen to create a
second separate installation. A second distinct demo login and registered product
account are required before claiming real multi-account acceptance. Credentials
stay inside MT5. No account was switched by the implementation.

The read-only task remains independent from demo trading and the existing report
collector. Trading controller, risk settings, ML files and private ledgers were
not modified. No new .env variable is required; broker presets remain unchanged.

## Remaining work

8.4e secure customer credential/ownership enrollment, approved broker templates
and isolated automatic terminal provisioning;8.4f/8.6c.3 account-specific engine
dispatch/entitlements/ledgers;8.6d/e actual owner controls;8.6f order reconciliation
and fenced host failover;8.6g real MT5 throughput;8.7 node services/authenticated
remote transport/alerts/deployment;8.8 multi-customer demo acceptance.

The current node runner uses a trusted local Django environment and private DB
connection. Remote per-node HMAC enrollment is not wired to the fleet yet. Do not
expose PostgreSQL or treat Windows interactive Task Scheduler as accepted service
hosting after logoff. Production needs a tested dedicated session/service design.
