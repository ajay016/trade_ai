# Phase 8.6g — timed local resource observation

This is the next component of the existing capacity-measurement phase, not a new product phase. Implemented November 10, 2026 (Dhaka). It measures the Windows machine hosting Django; it does not contact a broker or control trading.

## What is implemented

- Owner-only Start/Stop observation controls on **Operations → Local resource measurements**, with duration, sampling interval, progress and saved results. Buttons update without page navigation.
- Bounded 30-second, 1-minute, 5-minute or 15-minute windows. Reopening the page resumes sampling only within the original window. Closing the browser creates visible gaps; missed samples are not fabricated.
- Saved sample counts, terminal count, peak aggregate memory, available machine memory, valid sampled CPU peak/p95, process changes, failed probes and actual sampling coverage.
- Duplicate-click protection, one active window per owner, per-window PostgreSQL advisory locks, cross-owner isolation and CSRF protection. Concurrent tabs cannot duplicate a slot. A failed OS probe retries on the next interval. Stopping during a probe does not attach late results to the stopped observation.
- Matching CLI for observation/start/tick/status/stop. Ctrl+C stops this observation only. No scheduled task, trading start, terminal login or capacity change is involved.
- Current panel colours retained. Stop is hidden when inactive; progress uses the existing accent. Desktop/tablet/mobile navigation was tested.

## Normal panel steps

1. Sign into [SignalDesk](http://127.0.0.1:8000/login/) and complete MFA.
2. Open [Local resource measurements](http://127.0.0.1:8000/controllers/resources/).
3. Choose duration and interval, then **Start observation**. Keep this page open while collecting. **Stop observation** stops only this measurement.
4. Read the sample coverage and gaps with the CPU/RAM results. The separate dispatch section reports receipt-to-first-entry-attempt time, not broker fill time.

No new `.env` variables. Existing Exness and IC Markets examples are unchanged. Risk policies, account activation, workers and ML are unchanged.

## Optional operator commands

From the project folder in VS Code PowerShell, using the existing web Python environment:

```powershell
Set-Location 'E:\Work and Projects\NSU\freelancing_projects\trading_app\trade_ai'
.\web\.venv\Scripts\python.exe web/manage.py product_resource_observation observe --owner platformowner --seconds 300 --interval 15
```

This runs the bounded measurement without needing an open browser. Its start message prints a run UUID. In a second terminal, replace `RUN_UUID` with that value:

```powershell
.\web\.venv\Scripts\python.exe web/manage.py product_resource_observation status --owner platformowner --run RUN_UUID
.\web\.venv\Scripts\python.exe web/manage.py product_resource_observation stop --owner platformowner --run RUN_UUID
.\web\.venv\Scripts\python.exe web/manage.py product_terminal_resources dispatch --owner platformowner
```

The additive operations migration `0026` was applied locally; on another checkout apply it with `web/manage.py migrate operations`. It only adds observation/sample metadata.

## Verification

```powershell
.\web\.venv\Scripts\python.exe web/scripts/test_product.py operations.test_resource_observation operations.test_terminal_resources operations.test_live_signals portal.test_resource_observation_browser portal.test_browser.TemplateBrowserTests.test_resource_sample_owner_navigation_and_mobile_tablet_layout
```

**38 tests passed in 63.083 seconds**, using isolated PostgreSQL and Chromium. Coverage includes timer expiry, gaps, failed probe recovery, process changes, empty inventory, duplicate requests, two concurrent database connections, stop during probe, CLI interruption, owner/customer isolation, CSRF, invalid windows, clock reversal and wrong host. Existing dispatch tests also cover 300-account fan-out for OPEN/EXTRA/CLOSE and first-attempt timing; these are simulated deliveries, not 300 live terminals.

Browser tests exercised Start → progress → reload → Stop → new observation → timer completion without button-triggered navigation, plus widths 390/768/1440 and the existing manual sampler. The focused browser rerun passed (1 test, 39.748 seconds), with screenshot scroll position corrected for visual inspection. Private artifacts remain under `data/product_platform/` and are not committed.

## Actual local evidence

Completed observation: November 10, 00:30:58-00:35:58 Dhaka (November 9, 18:30:58-18:35:58 UTC). **20/20 samples, zero gaps/failures, one terminal throughout, no observed process changes.** Peak terminal working memory **18,788,352 bytes (17.9 MiB)**; minimum free machine RAM **12,832,235,520 bytes (about 11.95 GiB)**; peak sampled whole-machine CPU **0.498%**, p95 **0.366%**. The actual CPU sample intervals totaled **59.38 seconds within the 300-second window**. This is periodic observation, not continuous measurement or busy-market capacity acceptance. Zero orders and no controller changes. The isolated test suite was also running during part of the window, so available system memory is not an idle-machine baseline.

Read-only saved dispatch check: 342 deliveries within the bounded last-24-hour scan; 21 with first-entry-attempt timestamps, median **1,193.7 ms**, p95 **3,388.4 ms**, zero clock exclusions. **160 were queued without completion**, split 80/80 across two accounts. Their last saved worker observations were BLOCKED / ACCOUNT_TRADING_TERMINAL_UNAVAILABLE at approximately 13:13 UTC November 9. These old records are not fresh broker health checks. No queue was cleared, replayed or retried by this work.

## What remains

- **8.6g:** longer representative busy-market measurements on the intended Windows host, with sufficient active accounts and fresh dispatch evidence. This tool never approves account capacity automatically.
- **8.6c.3c / 8.6e–f / 8.8c:** controlled actual multi-account trading/recovery acceptance, including loading earlier recovery changes at an authorized restart. No restart performed here.
- **8.5e:** matching broker history for the previously reported incomplete outcomes and unknown rows; **2.1–2.2:** retained channel/day audit.
- Live hosting and payment/email dependencies remain in the [current checklist](product_remaining_work.md).
