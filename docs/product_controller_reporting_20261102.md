# Phase 8.5c — saved controller reporting

## Outcome

Implemented a file-only importer and owner dashboard for the existing controller's saved heartbeat, status/reason, saved halt flag, recovery check and sanitized diagnostic history. This fills the owner-monitoring part of 8.5c. It does not start a controller, check a live process, call MT5, repair halts or grant trading permissions.

The existing legacy logs do not carry verified tenant/account identity. They are therefore owner-workspace evidence, not customer-account evidence. Customers cannot read them. Account-specific observations remain separate. Historical diagnostic entries may be handled exceptions rather than controller crashes.

## Actual operator evidence — November 2, 2026 (Asia/Dhaka)

- Applied reporting migration 0004 to the product PostgreSQL database on port 5432 after a private backup.
- Ran `product_controller_collect --owner platformowner` successfully.
- Imported **1,421 records**: 1 saved status, 1 halt-state snapshot, 1 recovery check and 1,418 controller-related diagnostic entries. Selected history spans September 19–October 31 in Dhaka time; this is existing stored evidence, not continuous verified uptime.
- Repeated the command: **zero new rows**, no duplicate events.
- Compared SHA-256 hashes of **222 source files before/after**: zero changes.
- Last saved heartbeat was October 31 at 02:07:59 Dhaka (October 30 20:07:59 UTC): FAILED, P2_DEMO_RECONCILIATION_REQUIRED. This old record is not evidence of current process state.
- Engine file separately had halted=false with a retained P2_DEMO_POSITION_PROTECTION_MISMATCH reason. The earlier saved restart check passed. Neither overrides the later failure status or proves readiness. The UI explicitly labels retained reasons and file modification times.
- Backup/restore verification passed with **38 tables and 35 migrations**; temporary restore database removed.
- No order, trading-process lifecycle operation, risk-setting change or ML change. Actual MT5 connectivity was unnecessary for this step.

## Implementation

- `web/reporting/controller_import.py`: bounded stable file reads, explicit source selection, timestamp validation, privacy filtering, content-based replay/rotation deduplication, atomic import. No imports from trading_app or MetaTrader5.
- `web/reporting/management/commands/product_controller_collect.py`: one-shot operator command, active-owner check, fixed repository source path and safe errors.
- `web/reporting/models.py` / migration 0004: append-only ControllerEvidence, source/arrival timestamps, owner scope and uniqueness.
- `web/reporting/views.py`, `web/config/urls.py`: authenticated owner-only paginated evidence API; independent status, halt and recovery views. A stale/future heartbeat is unknown. Even a fresh saved report does not independently verify the process or broker.
- `web/portal/views.py`, `workspace.html`, `controller_evidence.html`: owner Controllers/Incidents panel; customer isolation; responsive inherited styling.
- `web/reporting/test_controller_import.py`, `web/portal/test_browser.py`: backend and browser regressions.

Only allowlisted metadata is saved: times, status/error codes, operation, exception class, relative code locations and numeric OS error codes. No raw exception text, message bodies, secrets, balances or full ledger content is copied. Changed source files during a read abort; a partially written final JSONL line is deferred and reported. A malformed complete record aborts the whole transaction. Limits are 512 log files, 32 MiB total and 50,000 log lines. Non-controller operations from shared logs are excluded.

## Tests

Targeted importer: **16 passed**. Reporting plus new browser journey: **59 passed**. Coverage includes repeat/rotated logs, source preservation, wrong-user access, stale/missing/future evidence, late old snapshots, recovery not implying running, malformed files, partial writes, bounds, page offsets and append-only behavior.

The browser journey navigates real Django pages at 390/768/1440 widths, expands diagnostics, checks status wording and verifies customers cannot see owner evidence. An existing whole-page assertion initially counted three unknown badges instead of two after the new panel was added; it was scoped to account status rather than changing correct UI behavior. A subsequent full run exposed an existing payment-browser minute-boundary failure: Chromium normalized zero seconds in datetime-local inputs. The test now uses the canonical format and explicitly exercises a zero-second quote expiry. Both corrected browser journeys passed in a focused 2-test run. Payment runtime code was not changed. **Final cumulative result: 239 tests passed in 164.608 seconds, including 14 browser journeys.**

System and migration checks passed. Existing Starlette/httpx deprecation warning is unrelated and remains non-fatal. Tests use the isolated 55438 cluster and disposable test database, never the product database. Browser fixtures use synthetic users and do not bypass the actual owner's MFA.

## Run and test

Open the repository in VS Code, select web/.venv/Scripts/python.exe, then use the repository terminal:

```powershell
.\web\.venv\Scripts\python.exe web/manage.py product_controller_collect --owner platformowner
```

Success: CONTROLLER_REPORT_IMPORTED, orders_sent=0, controller_changed=false. This finishes automatically. Repeat to refresh saved evidence, then refresh Controllers/Incidents in the browser. A new_rows count of zero is normal.

If the website is not already running:

```powershell
.\web\.venv\Scripts\python.exe web/manage.py runserver
```

Open http://localhost:8000/login/ and use your normal owner password/authenticator code. Controllers: http://localhost:8000/controllers/. Incidents: http://localhost:8000/incidents/. Ctrl+C stops only the website; rerun runserver to start it again. This reporting work requires no trading restart or environment changes; both existing ICMarkets/Exness presets remain untouched.

```powershell
.\web\.venv\Scripts\python.exe web/scripts/local_postgres.py start --bin "E:\Software\PostgreSQL18\bin"
.\web\.venv\Scripts\python.exe web/scripts/test_product.py reporting.test_controller_import portal.test_browser.TemplateBrowserTests.test_saved_controller_evidence_owner_navigation_and_stale_status
.\web\.venv\Scripts\python.exe web/scripts/test_product.py
.\web\.venv\Scripts\python.exe web/scripts/local_postgres.py stop --bin "E:\Software\PostgreSQL18\bin"
```

The first command starts only the isolated test database; targeted tests exercise this change, the full command checks the product suite, and the final command stops only that test cluster. Full setup, broker reporting, MFA and failure meanings remain in product_platform_commands.md.

## Status and next implementation

| Subphase | Status |
|---|---|
| 8.5a | Existing tenant-scoped report storage, filtering and CSV implemented |
| 8.5b | Actual bounded broker capture/import/UI implemented and verified previously |
| 8.5c | Owner legacy controller-file adapter/UI implemented and verified; actual runtime health and customer attribution are not inferred |
| 8.5d | **Next:** automatic/incremental product reporting and interrupted-collection recovery; current commands are one-shot |
| 8.5e | Partial: broker snapshot totals checked; complete history, manual/bot/signal attribution and per-account telemetry still need reconciliation |
| 8.4e–f / 8.6c–g | Broker ownership, worker entitlement and actual broker/control integration remain |
| 8.7 / 8.8 | Existing local checks retained; hosting, alerts, external integrations and production acceptance remain |

No claim that the whole Phase 8 product, trading controller, or commercial release is complete. Missing historical diagnostics cannot be reconstructed; a generic ValueError record without a P2 code cannot reveal the original exception text. Automatic refresh, notifications and self-recovery are not added in this subphase. ML remains the other chat's scope.
