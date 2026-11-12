# November 12 — audit explanations and three-terminal resource check

This turn completed specific tasks **within existing 8.5e / 2.1–2.2 and 8.6g**, not every remaining acceptance requirement in those phases. It adds no new phase. Risk settings, per-account lot rules, ML, running host and worker processes were unchanged. No trading controls or order requests were issued by these checks.

## Implemented and tested

The private message audit previously described a later-details message as having unconfirmed updates even when the exact target pair had already fully closed. It now reports `DETAIL_TARGETS_ALREADY_CLOSED` only if:

- The saved detail alias and source-message fingerprint agree.
- Both distinct allocations and position identities are present in this account's native ledger.
- Both have verified CLOSED history, matching full entry/close/request volumes.
- Fill precedes close, and close precedes publication of the details message, comparing timezone-aware instants.

Missing, malformed, partial, duplicated, wrong-source or later-close evidence remains unconfirmed. The report includes the exact closure evidence and explains that no open trade remained to amend; it does not claim an amendment was sent. It never chooses an unrelated surviving position. This is an offline reporting correction, not a change to signal execution or targeting.

The HTML column headed **Published UTC** now actually renders UTC. Raw source timestamps and evidence remain intact.

Final tests: **53 Telegram audit tests + 11 day-report tests + 21 isolated product resource-observation tests = 85 passed**. The named-module management-audit invocation initially lacked its shared test fixture import path; the correct discovery runner passed. Initial report tests reproduced both the ambiguous closed-target result and incorrect UTC display before repair. Fifteen negative closure-evidence variants verify that uncertain evidence is never promoted to a confirmed closed-target result.

Headless Chromium navigation passed against all **three** private rebuilt audit reports: actionable filtering, search, no-results behavior, evidence expansion and UTC timestamps. It did not use the owner's signed-in panel or operate trading controls.

## Actual evidence inspected

Rebuilt the previously frozen November 12 snapshot, retaining the prior generated JSON reports. Exactly two classifications changed: one owner Exness row and one owner IC Markets row now explain that their target trades were already closed. Their independent broker close-time/volume verification remains in the previous turn's private proof. Customer results and entry counts stayed unchanged: 8 / 8 / 6 native allocations. This is a reinterpretation of the same saved evidence, not 22 new trades in this turn. The older unknown-origin records and unavailable source references were not reclassified without proof.

**Five-minute actual OS observation, 09:52:14–09:57:14 Dhaka:**

| Measurement | Result |
|---|---:|
| Captured / expected samples | 20 / 20 |
| Probe failures / missing intervals | 0 / 0 |
| Terminals observed | 3 throughout |
| Terminal process-set changes | 0 |
| Peak combined resident memory | 62,427,136 bytes (about 59.5 MiB) |
| Peak terminal CPU, fraction of whole machine | 13.758% |
| p95 sampled terminal CPU | 13.546% |
| Total sampled time inside the five-minute window | 51.88 seconds |

These are sampled terminal process measurements, not continuous whole-system load or private/committed memory, and not an extrapolation to hundreds of accounts. The result explicitly retains `capacity_accepted=false`.

The bounded dispatch report scanned 1,000 rows, of which 558 fell within its 24-hour window. It was **capped**. There were zero unfinished rows within that sample, 24 timed native-entry samples, median 3,745.1 ms and p95 5,289.7 ms. The other 534 rows had no entry timing. These are receipt-to-first-attempt measurements, not broker-fill latency, full-day totals or evidence that every message should create a trade.

At **09:57:38 Dhaka**, all three accounts were **Listening for signals**, with zero recovery attempts and publisher alive. Host/worker process IDs, risk-policy hashes and lot-rule values/revisions matched the starting snapshot. Existing trading continued; no restart was necessary for this offline audit change.

## Normal screens and optional regression commands

- **Accounts → account status / Signal history / Reports** remains the normal way to inspect execution decisions.
- **Operations → Local resource measurements** shows OS sampling and bounded dispatch coverage; those controls do not enable trading or change account capacity.
- The detailed Telegram audit is a private local operator artifact. Its raw technical evidence is not being added to customer pages.

From the `trade_ai` project folder, the optional regression commands are:

```powershell
.\venv\Scripts\python.exe -m unittest discover -s tests -p 'test_p2_*audit.py'
.\venv\Scripts\python.exe -m unittest tests.test_p2_day_report
.\web\.venv\Scripts\python.exe web/scripts/test_product.py operations.test_terminal_resources operations.test_resource_observation
```

Expected: **53 / OK**, **11 / OK**, **21 / OK**. The product helper uses the isolated PostgreSQL test database on 55438; these tests do not operate the three demo accounts. Equivalent optional measurement commands already existed:

```powershell
.\web\.venv\Scripts\python.exe web/manage.py product_resource_observation observe --owner platformowner --seconds 300 --interval 15
.\web\.venv\Scripts\python.exe web/manage.py product_terminal_resources dispatch --owner platformowner
```

No new `.env` variables, dependencies or migrations. IC Markets and Exness examples remain unchanged.

## Remaining scope

| Category | Existing phase | Still needed |
|---|---|---|
| Local PC | 8.6e–f | Actual future MT5 vendor-update interruption verification. Reader tests and terminal-loss recovery already passed; do not fabricate an update event. |
| Local PC | 8.5e / 2.1–2.2 | Missing evidence for 21 older unknown-origin rows, four incomplete pairs and unavailable source references. The two explained current rows do not reduce this older count. |
| Local PC | 8.6g | Representative sustained larger-terminal-fleet capacity testing. Today's three-terminal observation does not close this item. |
| Live server | 8.7c–f / 8.8d–e | Deployment, production security, alerts, recovery and load acceptance. |
| Payment + email | 8.4d/g / 8.3g | Production Whop/crypto and email acceptance after domain/hosting selection. |

The fresh natural sequence case under **8.8c** remains verified from the previous turn. **No additional specific implementation defect remains from this turn. Next local work is the existing external verification above**, not a newly numbered subphase or an excuse to repeat already-passed tests indefinitely.

## Files and private evidence

- `src/trading_app/p2/signals/evidence_audit.py`: exact closed-target proof and correct rendered UTC times.
- `tests/test_p2_message_evidence_audit.py`: evidence guards, chronology and UTC regressions.
- Private `midnight_followthrough_20261112/`: unchanged frozen source evidence plus rebuilt reports and prior-report copies.
- Private `closed_target_browser_20261112.json`, `local_capacity_followthrough_20261112.json`, `local_dispatch_followthrough_20261112.json`, and `recovery_20261108/audit_capacity_final_20261112.json`: browser, resource, dispatch and final state results. These stay local and ignored by Git.
