# PostgreSQL connection exhaustion on 17 December 2026

**OPEN · Fix deployed in `a456b6f` · Sustained production verification pending**

The website recovered. The owner asked to keep this incident open. The measurements below describe the incident and the rollout on 17 December. They are historical observations.

## Why the website failed with only two demo accounts listening

The Windows trading processes contact the Linux gateway continuously to renew permission to run, check for signals and report status. This traffic continues when nobody is browsing the website. Both the Django website and FastAPI gateway use Django's database layer and the same PostgreSQL server. A single trading account can generate many requests.

The gateway used a general-purpose pool of temporary threads. To reduce the cost of connecting on every request, it kept a database connection attached to each thread for reuse. Django normally checks connections at the start and end of a web request. The separate FastAPI gateway ran those checks around database work itself.

The mistake was relying on a 30-second connection age check to release idle connections. It only ran when a thread handled work. A thread could finish its last request while the connection was still young, then retire. Nothing ran the age check on that thread again. Its connection could remain open until Python reclaimed the abandoned objects. Repeating that cycle consumed database slots even after queries finished.

## Evidence and impact

- PostgreSQL had 100 connection slots. Three were reserved for administrators. All 97 application slots were occupied by idle TradeHum sessions whose last statement was `COMMIT`. The two lease gateway processes held 44 and 30. The main gateway held 23.
- New application connections failed. The web journal recorded 18 server errors from 11:10:34 to 11:18:05 UTC. The homepage and pricing returned HTTP 500. The old health endpoint returned 200 because it never queried PostgreSQL.
- In a controlled local reproduction, six thread-pool shutdowns left six connections open with cyclic garbage collection deferred. Triggering collection released all six. This demonstrated how the old design could accumulate sessions.
- The signal collector restarted. TradeHum recorded seven signals in the incident window and completed 14 demo deliveries. The original Telegram stream was not reconciled, so these counts cannot establish that every message arrived.

## Confirmed trading impact

The 14 completed deliveries count processing outcomes, including skipped trades. A delivery marked `done` does not establish that an order filled. The following times are UTC on 17 December, before deployment at 11:28.

- At 11:12:25.980 one live demo renewed its 30-second permission to trade. Subsequent renewals received HTTP 503. PostgreSQL recorded connection refusals within milliseconds of the errors at 11:12:26 and 11:12:41. Permission expired around 11:12:56.
- The SELL was published at 11:13:11 and arrived as an edited message at 11:13:12.793. Renewal succeeded at 11:13:18.587 after a 52.607-second gap. The new session started after publication. Both copies recorded `P2_PROVISIONAL_EDIT_PREDATES_SESSION`. No execution grant or fill followed. The later details recorded `P2_PROVISIONAL_DETAILS_CALL_NOT_EXECUTED`.
- The other live demo renewed often enough to keep its session. The same signal produced two SELL fills at 11:13:14. The follow-up confirmed the first protection change. The second recorded `TP2_PROTECTION_P2_MANAGEMENT_WAITING_GRANT` and a grant request returned HTTP 503 at 11:13:41 during another database refusal. Both positions still had stops and targets at 11:44:11. The local demo recorded three entry fills and three confirmed changes.

From 11:28:12 through 11:45:18 the two gateway journals recorded 1,960 successful renewals and zero HTTP 5xx responses or tracebacks. At 11:45 both live demos were listening and no deliveries were unfinished. There was no newer signal to verify execution after deployment. Keep this open for a fresh signal and sustained traffic. Check each entry decision, fills and subsequent protection updates. No signal was replayed and no position was changed in this investigation.

## How service was restored

First, 60 stale sessions were released, followed by nine more during testing. Only TradeHum sessions idle after commit for over ten minutes with no open transaction or locks qualified. This restored the website before the code rollout. Killing idle sessions alone would have left the cause in place.

## How the deployed fix works

1. The gateway now runs database work on eight dedicated reusable threads per process. The deployed topology has one main gateway and two lease processes, giving a combined budget of 24 connections. Signal polling waits outside these threads.
2. If all eight threads in one process are busy, additional work waits for a free thread. It can run immediately when one finishes. Under sustained overload a request can still time out.
3. Django checks connection health and keeps the 30-second age check. PostgreSQL independently closes a gateway session after 60 continuous seconds of inactivity. This timeout does not interrupt active queries or impose a 60-second wait on queued requests.
4. The web health endpoint now queries PostgreSQL and returns HTTP 503 when the database is unavailable. It does not test broker connectivity.
5. Linux web and gateway services were restarted. The Windows worker, trading rules, payment settings and global PostgreSQL connection limit were unchanged.

## Verification and remaining work

The two regression suites passed 76 and 10 tests. The patched pool reused one session across 15 sequential calls. The first expiry check also expired its observer. With a fresh observer, zero gateway sessions remained after 63 seconds and the next call reconnected. Three bursts of 100 calls tested the per-process limit.

Across 23 production samples over 117 seconds, the gateways used 4–9 connections and all TradeHum services combined used 6–11. All 15 sampled page and health responses returned 200. Both demos retained their leases through the deployment and reporting caught up.

**Still open.** Measure connection counts, request latency, page errors, lease renewals and report freshness during sustained normal and peak traffic. Compare busy periods with subsequent idle periods. Record the tested workload and duration. The maximum sustainable account count remains unverified. Other database clients can still exhaust shared capacity. Recalculate the budget before adding gateway processes.

See [test and monitoring commands](project_commands.md#gateway-connection-and-public-page-checks), [affected code](project_file_map.md#gateway-database-connections-and-availability) and [rollout evidence](current_project_handoff.md#17-december--website-database-outage-and-recovery).
