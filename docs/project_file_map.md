## P2 · Customer email header

`web/accounts/customer_notices.py` builds one private multipart email per recipient for the existing billing_mail job. Two owner screens (preview and report) and the email wrapper in `web/accounts/templates/accounts/customer_notice_email.html` use `customer_notice_letter.html`. The header uses `web/portal/static/portal/public/tradehum-email-logo.png`, rendered at 510 × 120 from `tradehum-logo.svg`. Display size is 153 × 36. Both existing send callers use the same code. No billing, trading, delivery state, database schema or recipient changes. Existing messages show the logo in history without being resent. Tests in `accounts/test_customer_notices.py` and `portal/test_browser.py` cover the MIME structure, preview and history.

## P2 · Formatted service announcements

- Two existing callers, `web/portal/customer_emails.py` and `web/accounts/management/commands/customer_notice.py`, pass optional operations to `accounts/customer_notices.py`. `accounts/notice_text.py` validates supported Quill inserts and generates escaped HTML and plain text. `accounts/models.py` and additive migration `0009_customer_notice_rich_body.py` retain plain messages and store optional formatting once per new notice.
- Two owner screens, `portal/templates/portal/customer_emails.html` and `customer_email_report.html`, use `portal/static/portal/customer_emails.js` and `customer_emails.css` for composing and reviewing. Three display paths (preview, report, email) share `accounts/templates/accounts/customer_notice_letter.html` via `accounts/templatetags/notice_text.py` and the `customer_notice_email.html` wrapper. No new customer screen, delivery job, billing or trading rule. The existing billing_mail worker renders the same template per private message.
- `accounts/test_customer_notices.py` checks SMTP content, escaping, replay and plain compatibility. `portal/test_browser.py` covers Quill interaction, paste, preview and edit. [Operator reference](project_commands.md#p2--customer-service-emails).

## P2 · Customer service emails

- Two send callers, the owner panel in `web/portal/customer_emails.py` and CLI in `web/accounts/management/commands/customer_notice.py`, share the primary-owner, content and audience checks in `web/accounts/customer_notices.py`. Entry points are `web/portal/urls.py` and `web/portal/navigation.py`. Two owner screens use `customer_emails.html`, `customer_email_report.html` and `customer_emails.css`. No customer panel changed.
- `accounts/models.py` and migration 0008 add two empty tables. The creator, subject and message are recorded once. Each delivery stores a customer UUID and address digest to prevent forwarding an old message to a changed mailbox. No backfill or retained old email address. `billing/background.py` runs one bounded batch after billing emails on the existing communications schedule. It sends separate plain-text and HTML messages using `accounts/templates/accounts/customer_notice_email.html`.
- Checks in `accounts/test_customer_notices.py` and `portal/test_browser.py` cover owner and customer boundaries, preview, submission replay, changed addresses, pagination, failure states, large audiences and responsive screens. See [commands](project_commands.md#p2--customer-service-emails).

## P2 · Worker status after automatic renewal

- The single production caller is `web/operations/remote_hosts.py:sync`. In `web/operations/remote_runtime.py`, `work` now passes signed observations from an existing worker to `record_runtime` after a launch marker changes. `_renewed_launch` compares the stored original and current approved configuration, including preparation, enrollment and worker identity. Only expiry and same-worker key rotation may differ. The reply stays `existing`.
- `approval_renewal.py` and `credential_rollover.py` continue to own authorization. There is no new command, lease extension, background job, schema change or backfill. Existing accounts recover on the next valid poll. `account_activity.activities` and `portal/account_status.py:card_activity` present status to both the owner and customers through Accounts and the activity endpoint.
- `web/operations/test_credential_rollover.py:PairedRenewalStatusTests` covers stale status repair, repeated renewals, customer and owner renewals, key handover, invalid reports and changed authority. See the [runbook](project_commands.md#p2--worker-status-after-automatic-renewal) and [handoff](current_project_handoff.md).

## P2 · Customer journey and trial welcome

- `web/marketing/models.py` and migration 0002 add seven nullable timestamps to the existing signup. Saved signup attribution stays in `marketing/tracking.py`. Historical signups are retained. There is no inferred backfill, per-visitor identifier or new customer-deletion dependency.
- The three milestone callers are `billing/catalogue.py` (package views and trial submission results), the CSRF-protected, signed button endpoint in `marketing/journey.py` routed by `portal/urls.py` (visibility and clicks via `marketing/static/marketing/trial.js`), and `accounts/views.py` (first successful account addition). The signup's first hit per field is retained. A database error in analytics is isolated from the product transaction. No raw error, broker data, user-entered text or ad SDK call is added.
- One customer Packages screen uses `billing/templates/billing/{offers,welcome,offer_cards,trial_button}.html` and `billing/static/billing/offer_palette.css`. The public pricing card and disabled trial states retain their paths. `billing/commercial.py` and `billing/trials.py` still own eligibility and approvals. Existing queued notifications, checkout, capacity and workers are unchanged.
- Two owner/team reports share `marketing/report.py`, `marketing/views.py`, `marketing/templates/marketing/{base,journey,rows}.html` and `marketing/static/marketing/dashboard.css`. The campaign report can focus its journey on one tagged link. The privacy page explains internal measurement. No new operational button or background job.
- Coverage includes `marketing/{tests,test_journey,test_onboarding_browser,test_browser,test_pixel}.py`, subscription, customer directory, permissions, trial request and account tests. See the [operator guide](project_commands.md#p2--customer-journey-and-trial-welcome) and [handoff](current_project_handoff.md).

## P2 · Individual trial deadlines

- `web/billing/trial_schedule.py` owns eligibility, UTC parsing, revision protection, the audit and email transaction. `billing/services.py` sends the two existing trial extension paths through this same recording step. `billing/views.py`, `config/urls.py` and `billing/management/commands/product_billing_operations.py` expose the owner API and CLI.
- The three owner entry points use `portal/views.py`, `portal/trials.py`, `billing/portal.py` and their templates `customers_table.html`, `trials.html`, `billing/customer.html`. Shared `portal/trial_button.html`, `portal/trial_editor.html` and `portal/static/portal/trial_editor.{js,css}` provide the calendar, confirmation and status. `extension_dialog.js` remains for paid access.
- `operations/models.py`, migration `0049_trial_change_notifications` and `billing/trial_notifications.py` connect one notice per audit to the existing communications worker. Existing request notices keep their links. Existing expiration and terminal release jobs enforce the deadline.
- `billing/test_trial_schedule.py`, `operations/test_capacity_reservations.py`, `portal/test_browser.py` cover the new behavior. [Impact and release checks](billing_change_impact.md#p2--individual-trial-deadlines) · [Operator commands](project_commands.md#p2--individual-trial-deadlines).

## P2 · Verified signup measurement

Linux release `a3db9f0` serves the updated inbox and hashed choice script. The browser-only receipt check and outstanding provider confirmation are documented in the [handoff](current_project_handoff.md#p2--25-december-2026--verified-signup-measurement).

One new caller on one customer screen. The opt-in check in `web/marketing/pixel.py` enables the waiting script in `web/portal/templates/portal/identity_inbox.html`. The existing `web/marketing/static/marketing/choice.js` checks the new registration-only frame in `web/config/urls.py`. The server validates the original session proof, matching inbox, credential version, consent time and verified customer eligibility. Both paths use the same opaque event ID and the existing browser replay guard. No new owner screen, background job, historical backfill, schema change, email change or change to payment rules. The owner can compare first-party Marketing Analytics with Events Manager. See `web/marketing/test_pixel.py` and the [verification notes](marketing_analytics.md#diagnosing-a-missing-registration).

## P2 · Customer directory filters

- `web/billing/customer_directory.py` defines the owner directory filters, stable sorting and read-only billing term projections. Keep the projection aligned with entitlement, first-payment presentation and trial queue changes. [Billing change impact](billing_change_impact.md) remains the reference for write rules.
- `web/billing/views.py` exposes the existing guarded customer JSON list. `web/portal/views.py` requests separate payment form choices. `web/portal/options.py` supplies paged, owner-only package and country search.
- `web/portal/templates/portal/customers_table.html` and `web/portal/static/portal/customer_directory.css` render the owner Customers page. No customer-facing screen, delegation grant, background job, account or stored billing state changes.
- `web/billing/test_customer_directory.py` exercises filters, package transitions, authorization and page two. `web/portal/test_browser.py` covers actual Select2 and responsive rendering.

## P2 · Trial server picker

- `web/portal/trials.py` returns the registered code alongside the display label and UUID for the owner review. It also formats the server column and decision confirmation.
- `web/portal/templates/portal/trials.html`, `web/portal/static/portal/trials.js` and `trials.css` keep the Select2 list in the dialog layout. The server search uses the existing paged endpoint for larger fleets.
- `web/billing/trials.py` remains the rule owner for reservations, capacity revalidation and notification scheduling. No approval API, customer entitlement, background job or worker changes. Browser regressions live in `web/portal/test_browser.py` and `web/billing/test_commercial_browser.py`.

## P2 · Production dashboard acceptance

Linux serves the collected web static tree through the public HTTPS site. Account order and permissions belong to the scoped list in `web/portal/views.py`. Both the initial view and polling query load unsorted data into ID maps. The tests in `web/portal/test_navigation_delivery.py` cover scope, ordering and asset URL generation. The live check covered seven owner views plus public login and registration. No account records, subscription rules, worker jobs or customer actions changed.

## P2 · Dashboard delivery

- `web/portal/views.py` keeps the requested card order and drops redundant sorts from the initial account status and polling queries. `web/portal/test_navigation_delivery.py` checks both order and account visibility.

- `deploy/linux/tradehum_static.conf` serves only the collected static tree with gzip and immutable caching for hashed files.
- `web/config/staticfiles.py` generates build-specific static URLs. `web/portal/static/portal/navigation.js` and `motion.css` indicate pending same-site navigation.
- `web/portal/views.py`, `web/operations/account_access_status.py` and `web/billing/{services,views}.py` reuse per-request display data. Write-time revision and authorization checks stay independent.
- `web/portal/test_navigation_delivery.py` checks manifest updates, conditional scripts and directory query scaling. `web/portal/test_browser.py` covers navigation progress and browser history.

## P2 · 24 December 2026 · Customer sign-in and slot availability

- Web identity policy lives in `web/accounts/mfa.py`. The HTML and API boundaries in `web_login.py` and `views.py` share it. `backends.py` reuses password proof and annotates session users. The Profile security view uses password confirmation and the existing short-lived authenticator challenge. `email_login.py` rejects email substitution during pairing. Confirming the first code invalidates previous password-only access.
- `accounts/identity.py` requests mail through `identity_delivery.py`. Migration `0007_identity_delivery` adds a worker heartbeat and expiring delivery intents without rewriting users. Celery beat and `billing/tasks.py` poll on communications. A lock skips active deliveries. Claim recovery can retry after a process crash, so SMTP acceptance just before a crash can cause a duplicate. A stale worker falls back to synchronous delivery for new requests. `accounts/verification.py` separates queued and accepted mail in Customers. Only the original signup browser can read delivery failure feedback.
- Auth, recovery, security and team invitation templates use shared `portal/submit_feedback.js` and CSS. `portal/views.py` retains the original verification proof and intended redirects. Sign-up alerts in `operations/capacity.py` use fresh host time. The 90-second threshold, slot counts, paid access, trial approval, trading and notification recipients are unchanged.
- Regression coverage includes `accounts/test_signin_policy.py`, `test_customer_email_flow.py`, portal authentication, customer verification and recovery browser suites, plus `operations/test_capacity_reservations.py`. [Reproduction commands](project_commands.md).

## P2 · 23 December · Conditional gold close

Linux and the enrolled VPS now run `9a2d571` and its matching workflow 22 worker. The existing `web/operations/runtime_controls.py` stop and start operations handled the two demos. The release report, account activity and broker snapshots verified the switch. [Deployment evidence and separate stop-message finding](current_project_handoff.md).

- `src/trading_app/p2/signals/reviewed_language.py` separates the complete directive from reviewed reasons. `workflow.py` records workflow 22. `fallback.py` checks the original price condition, action, side, allocation, scope and evidence.
- `web/operations/fallback_service.py` checks candidate management wording before claim. The shared account session repeats the source check. No changes to order submission, target binding, publication deadlines, storage or UI.
- `tests/test_p2_message_replay.py` covers edited and repeated replies, three allocations, independent groups, expiry and rejection of altered meaning. `tests/test_p2_fallback_demo.py` exercises both simulated account modes. `web/operations/test_fallback_service.py` covers direct delivery and checked model routing. See [test instructions](project_commands.md).

## P2 · 22 December · Gold management instructions

The previous Windows VPS release used workflow 21. The one-time `TradeHum-Resume-cbc1002.txt` helper was outside Git. The existing runtime controls handled the supervised pause and restoration. See the [release and reporting checks](current_project_handoff.md).

- The worker owns the decision. In `src/trading_app/p2/signals`, `reviewed_language.py` and `workflow.py` interpret whole messages. `fallback.py` independently checks action, evidence, side and scope before accepting a model proposal. The gateway interpreter and per-account worker use these rules.
- In `src/trading_app/p2/demo`, `context_entry.py` isolates unavailable old sources. `controller.py`, `workflow_binding.py` and `provisional.py` constrain replies, additional entries and protection. `amendment_risk.py` and `management_execution.py` reconcile exact closed positions during amendments. No order path was added.
- One shared Signal history page uses `web/portal/activity_copy.py` and `web/portal/templates/portal/signal_history.html`. Both audiences receive clearer decision labels. Only the owner sees the additional proposal explanation. No database migration, redelivery, billing change or new job.
- `tests/test_p2_message_replay.py` covers simulated account sessions, duplicate delivery of emphatic entry messages, malformed inputs, ownership, stop changes and broker races. `web/operations/test_fallback_service.py` tests interpreter routing. See [commands](project_commands.md) and [live acceptance](current_project_handoff.md).

## Website · 23 December 2026 · Meta measurement

`web/marketing/pixel.py` owns optional consent and read-only conversion eligibility. Web settings, URLs and the public, registration and billing templates load the marketing templates and assets. Payment result polling requests a new eligibility check after success. Existing signup and receipt rows remain unchanged. The owner report and all background jobs stay independent. See `marketing/test_pixel.py` and `billing/test_nowpayments.py` for coverage, including no historical backfill across the opt-in date.

## P2 · Re-entry history isolation · 22 December

The deployment changes no further runtime files. The host-specific kit contains the existing `deploy/windows/Update-Worker.ps1`, `worker_boot.py`, update manifest and patched payload. See [worker procedure](project_commands.md) and [rollout evidence](current_project_handoff.md). Compare the full digest since the agent label is unchanged.

`src/trading_app/p2/demo/context_entry.py` owns strict entry proof and missing-parent identity checks. Two management callers use that identity. `provisional.restore_context` keeps the unavailable contract out of language resolution. `workflow_binding.capture` requires a matching instruction and engine record before existing explicit-scope management may bind already owned tickets. `workflow_execution.context` rebuilds history without replaying commands. The controller entry gate still calls strict verification. No new callers, screens, jobs, settings or data migration. The local runtime and Windows workers both consume these modules. Owner and customer Signal history and Trades & reports retain their existing read paths.

`tests/test_p2_context_entry.py` covers open and settled groups, duplicate delivery, proof mismatch and scope. `tests/test_p2_trade_group_mode.py` verifies three positions and delayed details with an exact close reply. See the [handoff](current_project_handoff.md) for the results and outstanding deployment.

## P2 · Marketing Analytics

The [Linux release verification](current_project_handoff.md) covers the two protected views, all 14 public Telegram placements and three HTTPS source checks. The web service handles tracking synchronously. Celery, the gateway, trading and payment processors require no new analytics job.

[Measurement rules and commands](marketing_analytics.md). Two entry points in `web/marketing/tracking.py` cover nine public route names through middleware and one shared signup handler in `accounts.identity` for both web and API. `models.py` and migration 0001 add five tables. `report.py` reads existing verification, trials, settlement and adjustment records without writing to them. No prior customer is backfilled. No background task or trading path changes.

Two admin screens in `marketing/views.py` use the marketing templates, dashboard stylesheet and team shell. `portal/navigation.py` and `team/{policy,access,views}.py` control discovery and grants. Two callers of `services.record_spend` are the campaign form and `marketing_spend`. One fixed public welcome template in `operations/telegram_channel.py` uses campaign tags. The Docker allowlist, local Compose mounts, Django config and product test runner include marketing. Regressions cover the registration, verification, trial and payment paths, two analytics views, team permissions, cost entry, link destinations, Telegram payload and browser layouts. See `marketing/tests.py`, `marketing/test_browser.py`, `billing/test_nowpayments.py` and `operations/test_telegram_channel.py`.

The local gateway overrides the application volume list and also loads Django settings. Keep the read-only marketing mount in both lists. The public links are separate from the welcome template. The channel description and posts 3 and 5 through 14 use the 14 short codes in `marketing/tracking.py`.

## P2 · Telegram welcome post

[Channel service](../web/operations/telegram_channel.py) owns the fixed welcome, public destination, primary owner authorization, attempt revision, one-minute cooldown and Telegram result. Two callers share it, the [owner view](../web/portal/telegram_channel.py) and [operator command](../web/operations/management/commands/repost_telegram_welcome.py). The channel has its own optional web secret in [settings](../web/config/settings.py) and [the example environment](../web/.env.example).

One owner screen uses [navigation](../web/portal/navigation.py), [route](../web/portal/urls.py), [template](../web/portal/templates/portal/telegram_channel.html), [CSS](../web/portal/static/portal/telegram_channel.css) and [confirmation](../web/portal/static/portal/telegram_channel.js). Zero customer screens or background jobs. A confirmed attempt writes one existing BillingAudit row with its result. No migration, existing row conversion, customer data, private alert routing or pin changes. [Service tests](../web/operations/test_telegram_channel.py), [Chromium](../web/portal/test_browser.py) and existing private notification tests cover the two callers and alert boundary. See [verification and outstanding checks](current_project_handoff.md) and [operator instructions](project_commands.md#p2--telegram-welcome-post).

## P3 isolated demo

One local [desktop](../p3/desktop.py) and one [CLI](../p3/__main__.py) use
the same controller. [Terminal](../p3/terminal.py) owns demo identity and
signed portable setup. [Strategy](../p3/strategy.py) builds opposite requests
with P2 checks and request formatting. [Execution](../p3/execution.py) owns
one approved pair, reconciliation and limited protective closure.
[Records](../p3/records.py) owns private SQLite observations, durable intents,
the first-preview check, cooldown and locks for one local recorder plus
one foreground command. Both desktop and CLI select 0.05, 0.10 or 0.20 lots.
The desktop separates preview from confirmation and periodically checks
open or unresolved fills. Execution verifies deal and order IDs before settlement.
Existing recordings and intents retain their original size and ledger.
Zero customer screens, server jobs or existing P1 or P2 data migrations.
[Tests](../tests/test_p3.py) and [operator guide](p3_demo.md).

## Private Telegram alert delivery

- `web/operations/capacity_alerts.py` owns ID validation, the form, enabled destinations, hosting queue and Telegram transport. `web/operations/models.py` and `migrations/0048_private_telegram_recipients.py` retain the existing setting name and store one private ID per line. A valid single ID survives the upgrade. An invalid or shared destination is cleared and disabled. Only unclaimed, unsent legacy rows for an enabled private ID are bound. Sent records and uncertain provider claims retain their history.
- `web/operations/notifications.py` owns save, removal confirmation, test results and audit counts. Two owner interfaces use it, the [settings screen](https://tradehum.com/controllers/notifications/) in `web/portal/templates/portal/notification_settings.html` and `web/operations/management/commands/product_notification_settings.py`. The legacy capacity form also delegates saves to this service. Only the owner can view the settings and capacity delivery list. No new customer screen. `web/.env.example` documents where the existing token is used.
- Four calls to the Telegram sender cover hosting shortages, approved multi-server layouts, trial requests and a fixed owner test. `web/billing/trials.py` and `web/billing/trial_notifications.py` handle trial alerts. Both queues use per-recipient uniqueness, retry and a saved-list check. Removing a recipient cancels unclaimed work. Provider calls already in flight cannot be recalled. Customer email and public channel publishing are separate. See [billing impact](billing_change_impact.md).
- `web/billing/trials.py` and `web/operations/capacity.py` take the current time after locking capacity. The owner review and automatic reconciliation paths must count a competing trial that just started before deciding if another approval email can be queued. Explicit timestamps are still honored.
- Run the [notification regressions](project_commands.md#private-telegram-alerts) covering `operations.test_notifications`, `operations.test_capacity_reservations`, `operations.test_group_placement`, `billing.test_trial_requests`, `billing.test_background` and the owner settings case in `portal.test_browser`. Live receipt requires a private check with the intended recipients after release.

## Help Center and tutorial links

- `web/portal/guides.py` owns ten fixed, customer-facing lessons and FAQ pairs. Stable slugs match the local video bundle and public links. Keep teaching material focused on customer controls and visible outcomes. Exclude provider identities, examples of incoming messages and trading decision logic.
- `web/portal/urls.py` routes the library, lessons and owner editor. `help_center.py` reads public site context and the operator email. Its publisher verifies owner access, validates IDs and handles, and checks revisions inside a transaction. The only writes are the singleton `billing.HelpPublication` and existing `BillingAudit`. Migration `0041_help_publication` adds an empty table. No jobs or existing customer, trading or billing records change.
- `portal/help_library.html`, `portal/help_editor.html` and `portal/public/help.{css,js}` own the pages, local search, filter and click-to-load player. Navigation comes from `public_base.html`, `member_pages.html`, `accounts_heading.html`, `account_lots.html`, `report_tabs.html`, `billing/offers.html` and `billing/policy_manage.html`. Existing signed-in readiness stays separate.
- `web/portal/test_help_center.py` covers anonymous reading, owner/CSRF boundaries, input rejection, stale saves, clearing links, responsive filtering and offline player requests. See [publishing and test steps](project_commands.md#customer-help-and-tutorial-publishing).

## Customer signup, trial and reservation emails

- `web/accounts/identity.py` and `accounts/identity_email.html` own signup guidance in both formats.
- `web/billing/trials.py` records requests and approvals. `trial_notifications.py` delivers current decisions. `web/portal/trials.py` and `portal/trials.html` expose customer delivery state on the owner’s paged queue.
- `web/operations/capacity.py`, `capacity_alerts.py` and `operations/account_ready_email.html` handle paid shortages and account access through the existing capacity and communications jobs. `portal/capacity.html` distinguishes waiting and access mail.
- Tests changed in `accounts/test_customer_email_flow.py`, `billing/test_trial_requests.py`, `billing/test_nowpayments.py`, `operations/test_capacity_reservations.py` and `operations/test_notifications.py` under `web`. See [callers, screens and existing data](billing_change_impact.md#19-december--trial-and-subscription-emails-before-advertising) and [commands](project_commands.md#customer-emails-before-advertising).

## P1 R2 source audit

**Local PC** · [Ledger and evidence](p1_source_audit.md) · [commands](project_commands.md#p1-r2-source-audit).
One new offline CLI under src/trading_app, two actions; no other production
consumer. No customer or owner screens, jobs, migrations, account, API,
settings or trade execution changes. No read or write dependency on P2/P3.
Local ignored output gold-r2-01 only. Earlier archives are read-only.

- `decision_episodes/source_audit.py`: `scan` dispatches on finished
  candles, `daily`, `wick_zones`, `block_returns`, `pennant` handle D1
  context. `range_sweep` (V05), `m5_levels`/`reject` (V08/V10),
  `h4_triggers` (V15–18), `second` (V22), `h1_zones`/`zone_entries`
  (V24) and `block_triggers` (V29) own entry timing and stop anchors.
- `decision_episodes/source_books.py`: `scan`, `sniper`, `retest`,
  `reversals`, `atr_pads`, `ema_signs` handle the distinct book
  and candle rules. `timed` and `opening` separate BOX from V26.
- `services/source_audit.py`: `parents` validates the earlier results;
  `resolve` checks trigger order and book sessions, `replay` requires the
  old records to match exactly. `comparison` and `report` compare clocks,
  paired outcomes, missing evidence and target grids. `run` publishes
  once, `inspect` recomputes and verifies, `display` prints the selected slice.
- Reused without edits: `decision_episodes/source_entries.py` (`idea`,
  `trigger`), `sweep_retest.py` (`scan`), `source_frames.py` (`common`,
  `exposure`), `source_retest.py` (`replay`, `net`, `comparison`) and
  `simulator/trade_groups.py` (ordered leg exits and `_protect`).
- `tests/test_source_audit.py`: 26 P1 regression cases for source
  differences, timestamps, SL, expiry, partial profit, protection, cash,
  unresolved evidence, comparison and write-once handling. See the command
  list for the wider P1 checks. No deployment or live acceptance requested.

**Live server** · None. **Payment + email** · None.

## P1 S05.3 breakout versus trend

**Local PC** · [Study](p1_s05_trend.md) · [commands](project_commands.md#p1-s053-breakout-versus-trend).
One new opt-in CLI. No UI, customer/owner screens, background jobs,
migrations, trading code, deployments or settings. Local ignored archive
and results only. No changes to prior IDs or saved experiments.

- `decision_episodes/public_gold.py` (under src/trading_app): `fetch`,
  `catalog`, `read_month`, `months` separate the early pinned snapshot;
  default 2016–25 unchanged. `s05_structure.horizontal` adds an opt-in
  trend comparison using the original pre-bar H1 states and break test,
  without looking for a future retest.
- `decision_episodes/s05_trend.py` owns eligibility and scoring.
  `setup`, `bind`, `compatible`, `clocks` match earlier trends;
  `path`, `score` resolve ±V; `representatives` removes connected
  overlaps across arms; `describe`, `bounds`, `verdict`, `evaluate`
  measure balance, missingness, paired advantage and uncertainty.
- `services/s05_trend.py`: `datasets`, `verify_setups`, `run` check
  data, freeze matches then publish once. `report`, `inspect`, `display`
  verify identities and evidence and print the decision.
- `tests/test_s05_trend.py`: 13 synthetic tests, including mirrored
  breaks, no future retest dependency, DST, matching, gaps, overlapping
  paths, resampling, tamper and overwrite guards. Real archive verified
  against the S05.2 detector separately.

**Live server** · None. **Payment + email** · None.

## P1 R1c swing retest

**Local PC · 21 December 2026.** [Ledger](p1_sweep_retest.md) ·
[CLI](project_commands.md#p1-r1c-swing-retest). One opt-in P1 CLI,
no owner/customer screens, background jobs, deployments or migrations.

- `src/trading_app/decision_episodes/source_entries.py:stacked`:
  documentation only. Frozen R1 previous-candle controls, not V21 swings.
- `src/trading_app/decision_episodes/sweep_retest.py`: rule owner.
  `level` and `sweeps` freeze earlier levels. `following`, `rejection`,
  `combinations` and `returns` separate first rejection, M15 confirmation,
  M5 push and bid return. `controls` and `scan` build the comparisons;
  `match`, `totals`, `results` count common parents, USD, risk, unknowns
  and side-specific profiles. Reuses P1 source_frames and source_retest
  for contiguous quote windows, bid checks and simulation.
- `src/trading_app/services/sweep_retest.py`: only new caller. `run`
  checks pinned inputs and costs, `verify_controls` compares all archived
  paths, `publish` creates only gold-r1c-01, `inspect` verifies and
  recomputes, `display` shows completed and matched groups.
- `tests/test_sweep_retest.py`: 12 synthetic tests for chronology,
  invalidation, alternate clocks, pairs, missing legs and artifact safety.
  Also verified 328 real development controls, no change to previous
  reports, simulator, risk or P2.

**Live server** · None. **Payment + email** · None.

## P1 R1 source retest

**Local PC** · [Rule ledger, interpretation and evidence](p1_source_retest.md)
· [commands](project_commands.md#p1-r1-source-retest). Two offline study
CLIs, no owner/customer screens, schedulers, workers, execution callers,
migrations or account settings. No change to the shared simulator.

- `src/trading_app/decision_episodes/source_entries.py`: `chart_cards`
  dispatches book, clock, day, block, sweep, channel and compression
  rules. `idea` freezes the source and SL; `trigger` orders pending breaks,
  invalidations or returns on bid ticks. No targets involved in recognition.
- `src/trading_app/decision_episodes/source_quotes.py`: `prepare/verify/read`
  validate the pinned quote inventory and build/read a lossless compressed
  cache under ignored P1 data. No network or running terminal.
- `src/trading_app/decision_episodes/source_retest.py`: `legacy/controls`
  recover old clocks; `resolve/unique` apply quote verification and keep one
  event per rule/side/time. `simulate/replay` pass each stop/target path
  to existing `trade_group_labels.replay` → `simulator.trade_groups.Group`.
  `net` reweights the same fills on the checked zero-fee grid. `comparison`
  distinguishes matched stops from matched target counts. `check/summarize`
  verify cash, levels, timing, splits and completeness.
- `src/trading_app/services/source_retest.py`: `archives/run/reproduce`
  bind earlier results and check unchanged controls. `publish` atomically
  writes once; `inspect` verifies hashes and recalculates the summary
  without raw data; `display` selects an already evaluated setting.
- `src/trading_app/decision_episodes/source_frames.py`: `broker_h4/sequences`
  use the broker clock. `scan/inside/blocks/hourly_revisit/staircase` identify
  the corrected H4, H4→H1 and M15 conditions. `simulate` keeps UTC-midnight
  charts together, `merge` replaces rather than pools, `common` fixes the
  cohort across TP settings, `exposure/inside_context` explain missing risk
  and what was knowable at each inside break.
- `src/trading_app/services/source_frames.py`: `parent` binds R1, `run`
  replays corrections, `report/publish/inspect` reconcile both artifacts,
  `risk_view` prints loss scenarios; no write on inspection. R1b stores
  only replacement paths plus the combined report.
- `tests/test_source_retest.py` checks timing, stop anchors, quote order,
  gaps, actual 70% equivalence, protection, unresolved comparisons and
  write refusal. Existing P1 entry, group, quote and shape tests also apply.
  See [audit](trading_billing_audit_20261126.md#p1-r1-source-retest).

**Live server** · None. **Payment + email** · None.

## P1 entry research

- [p1_entry_research.md](p1_entry_research.md) compares external evidence,
  earlier P1 measurements and candidate entry/skip rules. Owns the proposed
  S05.3, S06 and S07a comparison designs, not an executable protocol.
- [p1_entry_timing.md](p1_entry_timing.md) keeps the source-specific
  setups distinct. [Plan](xauusd_research_plan.md) and
  [handoff](current_project_handoff.md) track status and boundaries.
  [Commands](project_commands.md#p1-entry-research): no new operation.
- Documentation only: no rules, call sites, screens, jobs, dependencies,
  tests, persisted data, server, payment, email or P2 changes.

## P1 S05.2a stops

[Rules, risk and evidence](p1_s05_stops.md) · [commands](project_commands.md#p1-s052a-stops).
All paths below are relative to `src/trading_app/` unless noted.

- `decision_episodes/s05_stops.py` owns the structural mapping. `anchor`
  selects H1, retest, wick, gap or block; `level` rounds outwards;
  `plans` preserves separate simultaneous tags; `compare` replays the
  original and revised stops together; `summarize`, `stats` and `risk`
  check matching entries, realized differences and nominal initial risk.
- `simulator/trade_groups.py`: `Group` accepts an optional absolute initial
  stop in ticks. `observe` rejects a breach during latency and `_open`
  checks distance at fill without shifting the stop price. No changes
  to protection, targets or P2. `decision_episodes/trade_group_labels.py`
  and `decision_episodes/s05_replay.py` pass the opt-in callback through
  their `replay` functions. The original fill-relative behavior is default.
- `services/s05_stops.py` is the **one** new offline CLI and the only
  opt-in consumer. `original` pins the S05.2 reference; `run` regenerates
  entries and requires exact agreement on all original paths. `publish`
  and `inspect` protect the new pairs and reconcile report hashes.
- `tests/test_s05_stops.py`: 12 cases for both sides, tag collisions,
  unavailable structure, stale ideas, pre-fill rejection, nominal risk,
  changed outcomes, partial exits, protection and artifact integrity.
  Also checked unchanged default behavior through existing P1 tests.
- Impact: no customer or owner screens, jobs, migrations, live execution
  callers, settings or payment/email changes. New ignored output only.
  No changes to the saved S05.2 charts or earlier native evidence.

## P1 S05.2 structure

[Locked design, video timing and evidence](p1_s05_structure.md) ·
[Commands](project_commands.md#p1-s052-structure).

- `src/trading_app/decision_episodes/s05_structure.py` owns the chart
  hypotheses. `horizontal` uses only confirmed H1 highs/lows, previous M15
  volatility and a closed M5 approach. `grade` scores historical rejection
  zones. `levels` and `decisions` locate a prior swing and distinguish
  sweep, same-push gap/block and breakout retests. `bridge` reconstructs
  the earlier channel clock. `scan` returns signal evidence without labels.
- `src/trading_app/decision_episodes/s05_comparison.py` owns movement
  evaluation. `score` calls the existing first-crossing measure **after**
  decision selection. `pairs` and `measure` distinguish missing, skipped
  and known outcomes; `lower_bounds` resamples weeks; `verdict` applies
  fixed development criteria. No fills inferred from candle extremes.
- `src/trading_app/decision_episodes/s05_replay.py` owns the separate
  quote check. `native` verifies the P1 development sources; `candidates`
  merges coincident entries and saves closed M5 evidence. `replay` checks
  bid alignment, reuses unchanged `trade_group_labels.replay` and
  `simulator/trade_groups.py` profile two. `summarize` counts overlaps
  separately by rule and does not treat missing evidence as a loss.
- `src/trading_app/services/s05_structure.py` is the single new P1 CLI
  calling these three modules. `run` and `publish` stage separate write-once
  studies; `inspect` checks hashes and recomputes reports. `charts` and
  `chart_report` keep ICMarkets outside the public comparison.
- `tests/test_s05_structure.py` exercises direction, availability times,
  entries, missing data, pairing, gates, native TP1 protection, alignment
  and write-once reports. Related tests listed in the command reference.
- Impact: 1 offline CLI, 0 owner/customer screens, background jobs,
  execution callers or database changes. No shared simulator, P2, settings,
  live, payment or email changes. New local artifacts only, prior inputs
  and decisions read-only. No deployment or live acceptance for this CLI.

## P1 S05 channels

[Study and result](p1_s05_channels.md) · [CLI](project_commands.md#p1-s05-channels).

- `src/trading_app/decision_episodes/public_gold.py` owns the fixed source
  and dates. `catalog` and `check_blob` verify inventory and file bytes;
  `fetch` stages monthly pairs with times and hashes; `read_month` checks
  receipts; `parse`, `clean`, `months` validate UTC/OHLC, match sides and
  exclude flat repeats or crossed rows. Two direct service consumers.
- `src/trading_app/services/public_gold_history.py` owns the P1 download
  and offline quality CLI. `main` dispatches fetch or `inspect`; inspection
  validates all months and totals quality counts.
- `src/trading_app/decision_episodes/s05_channels.py` owns S05, one direct
  service caller. `frames` builds complete bars; `confirmed`, `project`
  and `contacts` freeze the H1 map and find M15 approaches. `confirmation`
  waits for an M5 wick and a subsequent break. `movement` compares first
  crossings on M1; `scan` records both clocks. `separated`, `metrics`,
  `weekly_interval`, `summarize` and `verdict` handle overlap, skips,
  uncertainty and the stop decision.
- `src/trading_app/services/s05_channels.py` owns the offline run and
  inspection CLI. `datasets` and `ic_candles` isolate the three public
  periods and the existing development chart. `report` pools only public
  periods. `run` stages contacts, summary and manifest once. `inspect`
  checks integrity and recomputes summary; `display` prints it.
- `tests/test_public_gold.py` (12) and `tests/test_s05_channels.py` (20):
  corruption, resume, missing bars, chronological pivots, both directions,
  timing, ambiguous moves, separation, decision limits and immutable output.
  See the command list for 185 related regressions.
- Impact: two P1 CLI entry points, **zero** customer or owner screens,
  workers, order paths, live consumers or migrations. Two new ignored
  directories; existing research inputs read only. No configuration,
  payment/email, P2, terminal, broker or live acceptance required.

## P1 S01 extension

- [4.3 decision, source contract and results](p1_s01_extension.md) ·
  [offline commands](project_commands.md#p1-s01-extension).
- `src/trading_app/decision_episodes/s01_extension.py`: `opportunities` and
  `select` reuse the original `s01_comparison.scan` and restrict the dates;
  `capacity` applies the possible-sample floors to A/B/D, broad and repeated.
  `index_bars`, `mandatory_minutes`, `alignment` match the M1 calendar to native
  bid OHLC and check every confirmation minute. `representatives` handles
  overlaps and the new split. `compare` reuses 4.1 metrics and gates,
  separately measuring the B decisions D would skip.
- `src/trading_app/services/s01_extension.py`: `run` orders the stages;
  `shapes`, `candles` and `screen` bind the prior P1 sources and decision
  fingerprint. `inventory` and `verify` validate native day files without
  collecting anything. `verify_day` is the isolated July 2 compatibility
  check, never an admission. `replay` calls P1's two-leg simulator only
  after admission in the CLI. `publish`, `inspect` and `display` provide
  write-once stage receipts, digest verification and status. Only new
  ignored outputs under `data/research/xauusd/s01_extension`.
- `tests/test_s01_extension.py`: counts, split, overlap, synthetic native
  exports, synchronization, protected runners, rejection on change and
  readback. 32 tests plus 175 related passed. Real count and duplicate-day
  check passed; earlier bid/ask export missing, no earlier cash results.
- Impact: one P1 offline CLI consumer, zero owner/customer screens,
  background jobs, execution, P2, live server, billing or email callers.
  No change to old labels, settings, engine, collectors or permissions.

## P1 S01 evidence

- [Phase 4.2 design and results](p1_s01_evidence.md) · [commands](project_commands.md#p1-s01-evidence).
  [4.1](p1_s01.md) owns the unchanged A/B/C/D decisions.
- `src/trading_app/decision_episodes/s01_evidence.py`: `representatives`
  verifies the 4.1 join, common grouping and leg amounts. `replay` and
  `trace` reproduce each interrupted development group before testing
  any ambiguity. `unanimous` checks all permitted same-ms permutations
  on private copies of P1's simulator. `capacity` checks the duplicate
  smoke date and older probe coverage. `sensitivity`, `comparison`,
  `summarize` and `report` explain unknown cash, first outcomes, runner
  protection, D vs A/B differences and period limits in integer cents
  or mean cents. No new fills are added to canonical data.
- `src/trading_app/services/s01_evidence.py`: one local research CLI.
  `inputs` pins sources and checks 4.1; `run` calls the audit;
  `publish` writes a new ignored evidence/report/manifest bundle once.
  `inspect` checks hashes and recomputes the report from that bundle.
  `display` prints USD. No imports or calls into P2 or MT5.
- `tests/test_s01_evidence.py`: synthetic windows exercise evidence
  replay, gap handling, same-ms disagreements, partial and paired
  accounting, capacity, source integrity and overwrite refusal.
  Zero live consumers, customer/owner screens, existing records updated,
  scheduled jobs, billing paths or deployment changes.

## P1 S01 comparison

- [p1_s01.md](p1_s01.md) owns frozen 4.1 design, evidence and stopping
  rules. [Commands](project_commands.md#p1-s01-comparison). Plan, handoff,
  strategy shapes, timing, coverage and trading audit cross-reference it.
- `src/trading_app/decision_episodes/s01_comparison.py`: `scan` and
  `frequency` count covered breakouts, retests, strict TRAP subset and
  eligibility before outcomes. `rejection`, `trend`, `accepts` apply the
  four decision rules. `attach` verifies one matching two-leg path;
  `compare` calls existing `entry_coverage.separated` before subgrouping,
  `_measure` scores common opportunities and `_failures` checks support
  separately from net performance. Heuristic signals, not ML labels.
- `src/trading_app/services/s01_comparison.py`: one offline CLI caller.
  `collect` verifies shapes-02 and pinned tick inventory. `outcomes` gates
  and verifies groups-02 with its reference. `run` and `publish` write
  one ignored local evidence/report/manifest bundle; `inspect` checks
  hashes and recomputes totals. `display` converts cents. No old data,
  simulators, settings, production jobs, execution or account code changed.
- `tests/test_s01_comparison.py`: 18 synthetic tests across both sides,
  timing, intersections, archive matching, loss of evidence, grouping,
  gates, atomic publication and integrity. Verified CLI count, historical
  run, inspect and duplicate refusal. Zero owner/customer screens, zero
  jobs, zero live consumers; no deployment or billing acceptance needed.

## P1 entry coverage

- [p1_entry_coverage.md](p1_entry_coverage.md) records 3.3b results and
  the decision not to train on this comparison. [Commands](project_commands.md#p1-entry-coverage).
- `src/trading_app/decision_episodes/entry_coverage.py` owns the audit:
  `tie_kind`, `_prefix` and `diagnose` test wait-only conflicts and both
  orderings; `separated` and `capacity` group, purge and check eligibility;
  `inventory` screens older M1 ranges against the saved probe; `legacy_rows`
  and `legacy_summary` separately examine older TP1 labels and activity.
- `src/trading_app/services/entry_coverage.py`: one local CLI. `run` binds
  existing studies and fixed sources. `publish` stages new evidence and
  a report; `inspect` rechecks hashes and recomputes the summary.
- `tests/test_entry_coverage.py`: synthetic conflicts, mirrored triggers,
  expiry, missing data, split/overlap controls, legacy deduplication,
  artifact checks. No original detector, labels, simulator, data files,
  trading or billing settings changed. Zero live consumers, scheduled
  jobs or customer/owner screens. No migration or live acceptance.

## P1 entry timing

- [p1_entry_timing.md](p1_entry_timing.md): source cards, frozen 3.3a
  research design, evidence, limitations and 3.3b stop conditions.
- `src/trading_app/decision_episodes/entry_timing.py`: `scan`, `reclaim`
  and `first_push` build new D1/H1/M5 blocks using completed candles;
  `aligned` checks bid OHLC; `clocks` distinguishes first return from
  subsequent break; `study` streams relevant verified chunks. `compare`
  calls the existing 02 replay for both alternatives. `geometry` records
  distances only. Does not call the old confirmed-only `candidates()`.
- `src/trading_app/decision_episodes/entry_timing_report.py`: `paired`
  and `summarize` separate passes, ambiguous observations and actual
  comparisons. `chart` stops each panel at the trigger or wait boundary.
- `src/trading_app/services/entry_timing.py`: one [offline CLI](project_commands.md#p1-entry-timing).
  `run` verifies pinned sources, `publish` stages a separate immutable
  study. `inspect` and `reconcile` verify files, chronology and totals.
- `tests/test_entry_timing.py`: synthetic causality, side symmetry,
  timing, interruption, paired accounting, chart and integrity checks.
- Impact: one new local research caller; zero changed owner/customer
  screens, workers, risk settings, billing or execution paths. No migration,
  ML, old label edits, P2 or broker access. No live acceptance applies.

## P1 trade group labels

Local Phase 3.1–3.2 · [design and evidence](p1_trade_groups.md) · [commands](project_commands.md#p1-trade-group-labels).

- `src/trading_app/simulator/trade_groups.py`: `Plan` and `Rules` define
  the leg sizes, distances and execution assumptions. `Group.observe` owns
  the event order, `observe_tie` checks every tied quote for possible
  stop/target or pending protection events in the optional 02 replay,
  `_protect` models TP1-triggered entry stops or fresh
  crossed-entry exits, `_close` books individual fills and costs, and
  `interrupt` / `result` preserve unresolved positions without liquidation.
- `src/trading_app/decision_episodes/trade_group_labels.py`: `rules_from`
  checks the unit convention, `candidates` merges simultaneous same-side
  triggers, `quote_blocks` verifies bound quotes, `replay` preserves active
  groups across file boundaries, `label` separates observed outcomes and
  their end times, `summarize` reports capacity without a portfolio return.
- `src/trading_app/services/trade_group_labels.py`: `run` uses fixed
  development inputs, `publish` atomically writes an ignored artifact,
  `inspect` reconciles the saved labels and simulated paths without replay,
  `check_extension` checks the later study preserved every known answer.
- `tests/test_trade_groups.py`: synthetic accounting, protection latency,
  unfavorable gaps, two-hour positions, data interruptions and publication.
- `src/trading_app/services/mt5_history_backfill.py`: defer recorder import
  until `run_history_backfill` to break an existing storage/research import
  cycle exposed by the simulator batch CLI test. No collection logic changed.
- Impact: 1 offline CLI caller. Zero online callers, jobs, owner/customer
  screens, P2 or billing changes. P2 read as source reference only, not
  imported. Existing archives, simulator paths and O1/O2 results unchanged.
  Regression scope: P1 simulator, tick outcomes, shapes and history fixtures.

## P1 O2 repeated levels

[Frozen design and findings](p1_rejection_outcomes.md) · [local commands](project_commands.md#p1-o2-repeated-levels).

- `src/trading_app/decision_episodes/strategy_shapes.py`: `Levels.nearest_with_visits`
  exposes the separated, confirmed pivots already counted by `nearest`. The
  Phase 1 caller retains its original interface, thresholds and result.
- `src/trading_app/decision_episodes/rejection_forecast.py` owns O2.
  `RejectionStream.push` reconstructs S04; `contact_features` freezes the
  approach and prior visits; `confirmed_features` adds the completed
  rejection. `replay` checks archive parity; `compare` reports third and
  later visits without selecting a subgroup.
- `src/trading_app/decision_episodes/sweep_forecast.py`: shared O1/O2
  `train_fold` fits the entire supplied PLUS design. `evaluate` checks the
  feature contract, retains O1's S03 count only for O1, applies the original
  gates. Two research callers; no change to the existing O1 artifacts.
- `src/trading_app/services/rejection_outcomes.py`: `run` publishes one
  results folder, `inspect` verifies hashes and recalculates validation
  scores from saved predictions. No model deployment or operator control.
- `tests/test_rejection_outcomes.py`: mirrored and delayed contacts, gaps,
  confirmation chronology, design width, unseen answers, grouping, unchanged
  archives and output integrity. Regression scope: shape/recognition, O1,
  chart and forecast dataset suites.
- Impact: 1 new offline CLI, 0 customer/owner screens, jobs or execution
  callers. Historical sources read only. No changes to P2, billing, email,
  broker, risk, server or live acceptance.

## P1 O1 and O1b

Local only · [protocol and decision](p1_sweep_outcomes.md) · [commands](project_commands.md#p1-o1-and-o1b).

- `src/trading_app/services/sweep_outcomes.py`: single offline CLI caller. `run`
  pins the inputs and publishes one ignored result directory atomically;
  `inspect` checks the saved hashes and flags without training or connecting.
- `src/trading_app/decision_episodes/sweep_forecast.py` owns O1. `replay`
  calls the existing S02/S03 state machine on closed candles; `reserve`
  spaces events before `answers` checks and joins archived outcomes.
  `train_fold` fits direction and distance models, `measures`, `paired`
  and `evaluate` compare them and enforce the development decision.
- `src/trading_app/decision_episodes/daily_sweep.py` owns O1b. `daily_reference`
  and `verify_day` reconcile prior days. `scan` and `sequence` count
  mirrored V34 stages without labels. Uses the offset calculation only;
  no terminal, account, model or price-outcome reader.
- `tests/test_sweep_outcomes.py`: synthetic replay, timing, censoring,
  fold isolation, scoring, prior-day integrity, stage order, stop rules
  and artifact checks. Also run strategy, chart, session and price-dataset tests.
- Impact: 1 research entry point, 0 platform screens, 0 worker jobs and
  0 execution callers. Existing archives read only; no change to P2, customer
  data, payment, email, risk, broker behavior or live acceptance.

## P1 blind chart review

- [AI design audit](p1_blind_review.md): the ignored `strategy_notes/blind-A-qualitative-20261219.json` records visual observations in A display order. No runtime or training consumer. [V34](p1_playbook_screen.md) is a separate hypothesis, not a change to the scorer.

Local Phase 2.1–2.2 · [Rubric, actual results and gates](p1_blind_review.md)
· [CLI and reviewer steps](project_commands.md#p1-blind-chart-review).

- `src/trading_app/decision_episodes/blind_shapes.py`: protocol owner. `source` verifies the exact Phase 1 parent; `eligible`, `sample` exclude illustrated runs and separate periods. `chart` and `packets` create anonymized relative candles with different IDs and presentation orders. No future candles.
- `src/trading_app/decision_episodes/shape_review.html`: one self-contained offline research screen, distributed as two packets. Draws charts, saves local drafts and exports individual final JSON. Packaged by `pyproject.toml`.
- `src/trading_app/decision_episodes/shape_agreement.py`: `validate` checks packet/answers, `agreement` measures coverage and agreement, `evaluate` compares independent returns and selects consensus only for qualifying families.
- `src/trading_app/services/strategy_blind.py`: single CLI consumer. `build`, `check`, `review` own local immutable publication, verification and scoring. No changes to existing data, zero customer/owner platform screens, jobs, broker or billing consumers.
- `tests/test_strategy_blind.py`: chronology, distinct runs, hidden fields, role boundaries, sparse evidence, disagreement, tamper and immutable output. Also exercise the Phase 1, decision-episode and playbook suites. Browser smoke test covers both HTML exports with no submitted answers.

## P1 strategy shapes

[Local Phase 1 rules and verified counts](p1_strategy_shapes.md) · [commands](project_commands.md#p1-strategy-shapes).

- `src/trading_app/decision_episodes/strategy_shapes.py`: rule owner. `ShapeStream.push` reuses chart frame aggregation; `describe` measures shape; `Levels.update/nearest` track confirmed visits. `Side.step` calls `_breakout` (S01), `_sweep` and `_return` (S02/03), `_touch` (S04). Changes require reviewing the archive version, training allowlist and review sampler.
- `src/trading_app/decision_episodes/shape_dataset.py`: `build` pins the parent; `_extract` streams minutes; `_roles` preserves development boundaries; `_validate` and `inspect` check timestamps, evidence, hashes and counts. Rule-specific fields are separate from candidate inputs. No edits to existing archives.
- `src/trading_app/decision_episodes/shape_review.py`: `cases` chooses FIT examples; `render` exports annotated past-only charts and an index, not labels.
- `src/trading_app/services/strategy_shapes.py`: `main` handles build/inspect/charts. The additional offline consumer `blind_shapes.source` uses `shape_dataset.inspect` and `shape_review.cases`. No observer, trainer, Telegram, execution, billing, database, operator/customer UI or service job consumer.
- `tests/test_strategy_shapes.py`: chronology, missing minutes, mirroring, scale, near misses, independent features, splits, pinning, tamper/overwrite checks and chart export. Also run playbook and decision-episode regression suites.

## P1 local playbook screen

- `src/trading_app/decision_episodes/playbook.py` owns offline rule definitions. `detect` checks SNIPER and HUNT_PIN, `structure_retest` handles a separate video hypothesis and `reference` prices the next chart open, stop and target.
- `src/trading_app/services/playbook_screen.py` is the only consumer. `screen` pins the archive; `checkpoints` reconstructs context; `paths`, `evaluate`, `first_touch` and `decision` measure development forecasts and chart thresholds. Stdout only. [Commands](project_commands.md#p1-local-playbook-screen).
- `tests/test_playbook_screen.py`: chronology, mirrors, invalidations, barrier ambiguity, controls, gate and source isolation. [Source ledger and study](p1_playbook_screen.md). Zero owner/customer screens, jobs, database effects, runtime order paths or billing consumers.

## 18 December · Public link previews

Production static collection serves `web/staticfiles/portal/public/tradehum-share.jpg` at [the public image URL](https://tradehum.com/static/portal/public/tradehum-share.jpg). Only the source JPEG belongs in Git.

`web/billing/catalogue.py` supplies public preview URLs and home and pricing metadata. `web/billing/website_policies.py` supplies page-specific titles and summaries. `web/portal/views.py` and the pricing view accept HEAD requests. `web/portal/templates/portal/public_base.html` renders the tags for home, pricing and policy templates. `web/scripts/render_share_card.py` uses the original `tradehum-logo.svg` to build `web/portal/static/portal/public/tradehum-share.jpg`. Regression coverage lives in `web/portal/test_home.py`.

## 18 December · Selected package, current access and receipts

- `web/billing/models.py` owns effective package selection. `catalogue.py`, `presentation.py` and `portal.py` supply the package name, invoice state, current receipt and renewal price to Packages, Subscription and shared owner customer details.
- Under `web/billing/templates/billing/`, `offers.html`, `offer_cards.html`, `festival_card.html`, `panel_monthly_action.html`, `profit_action.html`, `customer.html`, `customer_identity.html`, `receipt_label.html` and `change.html` present the selection and billing status. `invoice.html`, `crypto.html`, `payment_invoice.html`, `payment_result.html` and `payment_watch.html` keep invoices and checkout aligned. Styles and scripts live in `web/billing/static/billing/{offer_palette.css,payment_watch.js,payment_result.js}`.
- `web/config/urls.py` maps the customer-only invoice progress GET to `billing/crypto_views.py`. The existing finance job in `billing/jobs.py` uses `crypto.py` and `nowpayments.py` to reconcile recent authenticated pending receipts. Existing eligible invoices can settle on the next successful check. No migration, automatic replacement invoice or change to prices.
- Regression coverage in `web/billing/test_crypto_browser.py` and `test_nowpayments.py` plus the navigation, prepaid, commercial, provider, upgrade and background suites. See [billing impact](billing_change_impact.md) and [test and rollout instructions](project_commands.md).

## Customer checkout and receipts

`web/billing/static/billing/payment_checkout.js` handles the mobile invoice disclosure and keeps the submit button in sync with the selected network. `payment-marks/` contains local network icons and a USDT badge. The selector in `crypto.html` and server validation in `crypto_views.payment` apply to the same checkout form. The compact upgrade view in `payment_invoice.html` reads the saved invoice terms. Full timing and previous credit details remain in `upgrade_breakdown.html` on the ordinary invoice.

Two browser routes, `invoice-checkout` and `invoice-result`, render standalone documents. In `web/billing/`, `crypto_views.py` supplies the invoice through `_invoice_details` and `presentation.py` owns the status wording. Under `templates/billing/`, `crypto.html` and `payment_result.html` share `payment_shell.html`, `payment_banner.html` and `payment_invoice.html`. The result and its refresh both render `payment_result_card.html`. Under `static/billing/`, `payment_result.css` handles screen and print, `payment_result.js` refreshes the receipt and title, and `billing.css` no longer styles the retired dashboard checkout. The invoice history screen keeps its existing layout.

See [billing impact](billing_change_impact.md#standalone-checkout-and-receipts) for payment rules, scope and regression coverage and [local verification](project_commands.md#standalone-checkout-and-receipts) for commands.

## NOWPayments checkout and settlement

The [owner settings page and command](project_commands.md#nowpayments-production-review) call `web/billing/nowpayments_status.py`. `web/portal/navigation.py`, `web/config/urls.py`, `web/billing/crypto_views.py`, `web/billing/templates/billing/nowpayments_{settings,report}.html` and `web/billing/static/billing/nowpayments.{css,js}` provide the owner interface. `web/billing/management/commands/product_billing_operations.py` provides the equivalent operator check. See the [impact and tests](billing_change_impact.md#17-december--owner-nowpayments-settings).

The [production rollout](current_project_handoff.md#17-december--nowpayments-production-deployment) verified the merchant selection and USD checkout at `15a0b7d`. The [operator checks](project_commands.md#nowpayments-production-review) make read-only API requests.

`web/billing/nowpayments.py` reads the [merchant payment methods](billing_change_impact.md#17-december--merchant-payment-methods) via `merchant_currencies`, checks minimums and verifies IPN signatures. `web/billing/crypto_views.py` and `web/billing/templates/billing/crypto.html` display the supported selection and handle unavailability. `web/billing/crypto.py` checks the provider receipt against the original invoice, currency and amount. `web/billing/customer_access.py` limits the end-test-period action to sandbox. `web/billing/services.py` checks the paid-through date independently of the gateway mode. See the [production review](current_project_handoff.md#17-december--nowpayments-production-review).

## Gateway database connections and availability

`web/operations/runtime_lease.py` sets the trading lease duration. `src/trading_app/p2/demo/delivery.py` and `src/trading_app/p2/demo/provisional.py` handle edited signals that predate a new session. See [the missed entry and partial follow-up](postgresql_gateway_incident.md#confirmed-trading-impact).

See the [open PostgreSQL gateway incident](postgresql_gateway_incident.md) for the failure mechanism, rollout evidence and outstanding verification.

`web/worker_gateway/api.py` routes signed requests, polling, enrollment, installer authorization and pairing checks through eight dedicated database threads per process. Keep long polling outside those threads. The main gateway and the two lease processes use the same startup configuration. Active connections are reused for up to 30 seconds. A 60-second PostgreSQL idle timeout applies only to connections opened by those gateways. There are no database migrations or changes to order logic, user data, or worker packages.

`web/accounts/views.py::health` checks the application database before returning success. The health endpoint reports 503 if the database is unavailable. Public pricing and account pages require the same database. `web/worker_gateway/tests.py` verifies the backend count and session settings. `web/accounts/tests.py` covers HTTP 503, recovery and avoiding disclosure of connection errors.

## Remote account removal inspection

`web/trading/account_removal.py::_erase_records` removes a locked registration and queues cleanup for the central exports and each private terminal. The queued owner and customer requests and direct removals share this path. `web/operations/models.py` and migration `0047_account_manifest_cleanup` store the central job independently of an account or slot. `web/operations/manifest_cleanup.py` checks file ownership and removes the normal and rotated exports created by `account_configuration.py`, `approval_renewal.py` and `credential_rollover.py` after commit. The existing capacity sweep retries failed or interrupted jobs. Local `compose.yaml` and `deploy/Dockerfile` share the export directory between services without granting access to the native Windows credentials.

`web/operations/remote_agent.py::cleanup` and `terminal_process.py::remove_private_files` handle the assigned Windows files. `terminal_cleanup.py::remote_cleanup` accepts the worker confirmation and releases the slot. The owner inventory uses `server_health.py` and `host_setup.py`. The Accounts list and polling endpoint in `web/portal/views.py`, `product_account_delete` and `reset_sandbox_customer` include outstanding file cleanup. Regression coverage lives in `web/operations/test_manifest_cleanup.py` and `test_remote_hosts.py`. The migration creates an empty table and never scans old accounts or rewrites financial history.

## Account recovery diagnostics

The private gateway launcher in `deploy/central.py` calls `web/worker_gateway/api.py::private_app` to reuse healthy, thread-local database connections for up to 30 seconds. The API limits only the optional wait for an empty queue and logs slow scopes without payloads. On native Linux, `deploy/linux/tradehum_gateway_routes.conf` routes runtime renewals to `deploy/linux/tradehum_gateway_leases.service`. Port 8001 remains the fallback on connection failure and handles publish and claim in one process for immediate wakeups. The renewal process uses the same authenticated handler and validation. Existing leases, subscriptions, execution rules, database schema, Windows client and owner/customer account views are unchanged. Tests live in `deploy/linux/test_service_units.py`, `web/worker_gateway/test_native_grants.py` and `web/worker_gateway/test_live_signals.py`.

`src/trading_app/p2/demo/account_runtime.py` records gateway and MT5 waits separately. `web/operations/remote_runtime.py` stores the latest accepted observation on the lease. `web/operations/account_activity.py` and `account_messages.py` select the state and explanation. `web/portal/static/portal/account_setup.js` groups these states under the same recovery heading. Brief waits can clear without a recorded process restart.

## Signal interpretation deadlines

`web/operations/fallback_api.py` provides a cancellable HTTP request and a reusable session for the Linux and Docker interpreter. `web/operations/management/commands/product_signal_fallback.py` owns that session for the command lifetime. One-shot diagnostics and offline replay retain the synchronous `propose` interface. `fallback_service.process_once` computes the remaining source window. No trading rules, existing receipt rows, enrollment, delivery claims, migrations, broker processes or payment jobs change. The owner sees the same outcomes in Signal history. No change to customer screens. See `test_fallback_api.py` for slow headers and body cancellation, and `test_fallback_service.py` for deadline, restart and non-replay checks.

## Worker 1.9 verification

For the follow-up signal check, `operations.account_activity.publisher_snapshot` identifies a collecting publisher. `operations.live_signals.ingest` creates deliveries only for enabled routes with running intent. `operations.fallback_service` records an independent interpretation result. A receipt, a successful interpretation and a delivery are separate observations. The latest live test verified receipt while both demos were stopped.

The owner process check uses `operations.server_health`. Check timestamps in `reporting.models.BrokerSnapshot` and `CollectionProgress` independently of the last successful login. `operations.account_configuration.reconcile` without activation asks the worker for a no-order check. `trading_app.p2.demo.run_control.recover_verified_broker` checks terminal Algo Trading separately from the broker permissions. The owner preparation button also runs `operations.trading_terminal_probe`. Full activation in `operations.automation._set_automation` connects the reviewed routes after successful reconciliation and requests a runtime start. Only a fresh runtime heartbeat and matching publisher can confirm listening. This verification pass changed no executable code.

## Managed MT5 full-update handoffs

`terminal_desktop.start` distinguishes the dedicated execution profile from ordinary enrollment. `terminal_update_recovery.guard_managed_start` owns profile and update evidence. Both `enrollment_probe` and `trading_terminal_probe` use it. `remote_agent` reports 1.9. The repair is shared across enrolled machines. Accounts, connection details and owner hosting consume existing results. Private per-build cache folders remain within the account profile and its normal cleanup. No migrations, changes to strategy, new background jobs or new trading grants. Tests in `test_terminal_liveupdate` include cross-account isolation, incomplete downloads, start races and repeat repair refusal.

## Activation response

`web/portal/views.py` scopes the current MT5 check to visible accounts. `account_setup.js` handles the account automation endpoint and reads activity on Accounts and connection details. The registration and setup templates share the asset version. Local Nginx and the production MT5 snippet give configuration and activation time for the existing checks. No order, billing, job or schema changes. Regression coverage lives in `portal.test_browser` and `portal.test_recovery_feedback`.

## Worker 1.8 provisioning and recovery

- Acceptance uses separate evidence. `server_health.py` and the release report identify the responding worker and its open processes. `reporting/remote.py` imports broker snapshots and keeps a history cursor. `automation._set_automation` checks the broker and calls `account_configuration.reconcile` before configuring routes and starting the controller. A successful login or snapshot cannot replace that check. See the 17 December VPS results in the [handoff](current_project_handoff.md).
- `deploy/windows/publish.py` checks an approved MT5 installation. `deploy/phase2/package_worker.py` includes only the editor and tester executables plus a manifest in the worker payload. `web/operations/provisioning_files.py` checks vendor identity and product metadata. Keep all executables outside Git.
- `web/operations/mt5_components.py` owns digest checks and installation of missing files. `remote_agent.py` checks the bundle before enrollment and release selection. Its `prepare_file` serves both account probes and host transfers. `terminal_desktop.start` calls `terminal_update_recovery.guard_managed_start` before a managed cold start. Existing running terminals stay untouched. A second interrupted cache requires evidence of both support downloads and no newer or unknown saved component. Both caches are preserved.
- The owner checks Windows hosting and Account setup requests. The customer checks Accounts and MT5 connection. The change affects terminal startup for verification, activation and later reporting. No screen edits, schema migrations, trading rules, existing account reassignment, billing or payment changes. Regression coverage lives in `web/operations/test_terminal_liveupdate.py` and `deploy/windows/test_worker_payload.py`.

## Windows MT5 support files

- `deploy/windows/Repair-MT5Components.ps1` is an operator tool for a stopped terminal after repeated LiveUpdate handoffs. It verifies account-specific profile ownership, nonredirected paths, matching terminal hashes, versioned signed components and copy integrity. It retains the previous download separately and leaves the current updater to the existing worker. No runtime callers, account changes, schema changes or trading rules. `deploy/windows/test_mt5_components.py` covers a foreign profile, unsigned binary, build floor, file conflicts, dry run, real signed copies, preservation and repeated use.
- `deploy/windows/Update-Worker.ps1` explains the difference between staging and starting the task. `deploy/windows/test_worker_update.py` tests its stage-only message and the separate idle restart. The change affects future kits built by `publish.py`. Existing releases and both dashboards remain unchanged. See [verification](project_commands.md#mt5-support-files-and-worker-staging).

## Worker 1.7

- `web/operations/terminal_update_recovery.py` recognizes a single stalled updater with a complete private startup and shutdown journal even when the executable copy succeeded. Verify image, process count, launch time and idle state again before stopping that updater. The existing guard still applies to login and activation in the two probes. The cache is preserved. No new callers, screens, background jobs, database migrations or strategy changes.
- `web/operations/remote_agent.py` reports 1.7 to the owner machine view. `web/operations/test_terminal_liveupdate.py` covers the exact event order, an incomplete or stale journal, active configuration, wrong process start time, duplicates, idle recovery and unrelated Windows processes. See [verification commands](project_commands.md#worker-17-checks).

## Worker 1.6

- `web/operations/terminal_update_recovery.py` checks the private image, origin, age, expired startup file and journal before stopping stale updater copies. It keeps the interrupted cache for review. A duplicate repair, incomplete scan or uncertain owner blocks startup. `terminal_desktop.py` applies this at one managed startup boundary used by login and activation probes.
- `web/operations/provisioning_files.py` sends a graceful close to the exact managed process and MT5 window class on the selected service desktop, including older hidden windows. It retains the exit deadline. `remote_agent.py` reports version 1.6. This reaches enrollment, terminal recovery and the paid-host connection check. No new screens, schedules, migrations, policy edits or changes to saved customer credentials.
- `web/operations/test_terminal_liveupdate.py` covers the journal, stale copies, peer isolation, missing or unsafe evidence, a hidden window and real Windows child processes. Existing desktop, profile, recovery, cleanup and paired-worker tests remain relevant. Verify actual broker reconnection and reporting on the updated host separately.

## 17 December · Broker report freshness

- `web/reporting/models.py` defines the grace period. `web/reporting/views.py` and `web/portal/templates/portal/controller_evidence.html` show the owner warning without altering saved results. `web/operations/readiness.py` counts overdue reports across accounts. `web/reporting/test_collection.py` checks the boundary, API, template and diagnostic together.

## 17 December · Paired Windows activation

- `web/operations/terminal_desktop.py`, `terminal_worker.py`, `trading_terminal_probe.py`, `transfer_agent.py` and `remote_agent.py` select the account desktop and verify the assigned manifest. `worker_diagnostics.py` and `account_configuration.py` preserve bounded failure codes for `web/portal/recovery_feedback.py`.
- `web/operations/enrollment.py` and `enrollment_probe.py` handle remote login timeouts and scoped restart. `runtime_observation.py` limits telemetry. `remote_runtime.py`, `models.py`, migration 0046, `services.py` and `account_activity.py` bind observations to the active lease and revision. `automation.py` distinguishes paired recovery from local supervisor recovery.
- `web/operations/readiness.py` and `management/commands/product_readiness.py` expose the owner diagnostic. `deploy/windows/publish.py` and `deploy/phase2/package_worker.py` build a private release in a separate staging area. See [checks and acceptance](paired_worker_recovery.md).

## 17 December · Phase 3 · Private configuration transfer

`deploy/transfer_trading.py` connects Docker and PuTTY without an export file. `web/operations/management/commands/product_trading_transfer.py` handles the private command pipes. `web/operations/trading_transfer.py` validates the schema, compares active owner-reviewed sources, validates the matching host and Telegram configuration, and inserts only missing data. `automation.validate_broker_policy` retains the original offline worker checks for owner uploads and the transfer. `worker_release.apply_reviewed_preset` preserves an explicit server scope on a dedicated template for later hosts. Rule selection, risk limits and order handling are unchanged.

Reviewed two owner screens, Terminal provisioning and Telegram connection. There are no new customer controls or scheduled jobs. The collector can detect the installed file and waits for a separate login, approved routes and publisher. See `deploy/test_transfer_trading.py`, `web/operations/test_trading_transfer.py`, the account configuration suite and worker release tests.

The installed `tradehum_signal_interpreter` uses the existing demo-only checks in `operations/live_signals.py` and the worker's `p2/demo/account_messages.py`. No interpreter enrollment is copied by the transfer. The running deployment scope and remaining acceptance work are recorded in the [handoff](current_project_handoff.md).

## 16 December · Phase 3 · Linux Telegram collector

`web/operations/publisher_setup.py` derives the publisher identity and checks the reviewed streams, publish-only credential, expiry, gateway origin and account isolation. Two consumers use this identity, the owner preparation action and the Linux collector. `web/operations/management/commands/product_signal_collector.py` checks prerequisites, passes only the publisher key and selected Telegram fields to the existing client, and stops it on revocation or route changes. `deploy/central.py` and `deploy/linux/tradehum_signal_collector.service` launch the supervisor. Existing static deployments retain their explicit publisher configuration. The owner page in `web/portal/telegram_login.py` and `web/portal/templates/portal/telegram_connection.html` describes automatic pickup. No new customer pages, migrations, order rules, account activation, Celery tasks or key issuance.

Coverage lives in `deploy/linux/test_service_units.py`, `web/operations/test_linux_collector.py`, `test_account_configuration.py`, `test_remote_hosts.py` and the portal browser tests. The existing family match in `operations/automation.py` remains unchanged. A server name containing Trial does not impose a demo-only policy.

## 16 December · Phase 3 · Telegram process launch

`web/operations/publisher_setup.py` owns interpreter selection and filtering of Telegram variables for two callers, `validate_collector` and `web/portal/telegram_login.py:run_step`. The single owner page in `web/portal/templates/portal/telegram_connection.html` shows the portable command. The local Windows publisher in `web/operations/managed_host.py` still supplies publisher settings dynamically. Linux's separate launcher is `deploy/central.py`. No schema, billing, approval, routing or customer screen changes. Regression coverage lives in `web/operations/test_linux_collector.py`, the portal browser journey and the account configuration suite. Actual Telegram login remains an external check.

## 16 December · Phase 3 · Windows process monitoring

Two owner screens use `web/operations/host_setup.py::slot_inventory_rows`. The callers are `web/portal/hosting_overview.py::server_detail` and `web/portal/views.py::host_setup` (terminals only). Their GETs read state. Their CSRF-protected `refresh-processes` POSTs refresh only the current filtered page. `web/operations/server_health.py` shares one pending challenge per host and rechecks freshness under a host lock. Only complete, current observations covering the assignment can establish a closed remote process.

In `web/portal/templates/portal/`, `hosting_server.html` and `hosting/terminals.html` provide HTML fragments. Both include `hosting/process_monitor.html`. `hosting_guide.html` explains the operator check. In `web/portal/static/portal/`, `terminal_status.js` updates the visible page and `worker_check.js` requests an immediate refresh after manual checks. Existing worker polling supplies the answer. The existing health row is replaced on demand. There is no new customer screen, job, broker action, schema or worker protocol.

Regression coverage lives in `web/portal/test_process_monitor.py`, `web/portal/test_browser.py` and the remote host and terminal discovery suites. `web/operations/test_worker_release.py` uses a sample archive with a broker template manifest for enrollment tests. See [operator checks](project_commands.md) and [acceptance results](current_project_handoff.md).

## 16 December · Phases 3 and 8.6g · Remote login and report scheduling

**Rule owners** · In `web/operations/remote_hosts.py`, `sync` locks the host before dispatching to `connection_job`, the sole remote caller of `web/operations/enrollment.py::_claim_with_reason`. Only that remote branch counts unexpired login leases against the host’s configured concurrent checks. The two local callers retain their existing rules. An idle response allows the observer to continue taking snapshots. A previously verified observer with a transient failure keeps one opportunity to retry, from 15 seconds before the next allowed attempt until 45 seconds after it. Backoff still applies. Removed or unassigned observers cannot hold that opportunity.

**Report timing** · In `web/reporting/remote.py`, `report_before_recheck` preserves an unexpired collection and lets a requested or due report precede an ordinary periodic recheck for up to 90 seconds. The single remote heartbeat caller of `offer` may advance a successful collector by at most 15 seconds when it competes with a recheck. Failed collection backoff, report signatures, identity checks and the freshness threshold are unchanged. A failed verification must succeed again before another report can be offered. Windows agent 1.4 continues to poll normally.

**Impact** · No consumer added or removed. The owner and customer Accounts, MT5 connection and Trades & reports screens consume existing states. The owner’s Windows terminal limits and account setup requests use the same existing configuration. No UI, schema, billing, trading permission or Celery schedule changes. No data rewrite. This changes scheduling on the Linux worker gateway. [Billing impact map](billing_change_impact.md) remains unchanged.

**Regression coverage** · `web/operations/test_remote_hosts.py` exercises concurrent transactions, slot budgets, expired leases, bounded deferral, first verification, retry priority, missing observers, spare capacity, in-flight reports and replay. The handoff separates these tests from the live demo checks below.

## 16 December · Phase 3 · Batch capacity checks

**Remote concurrency** · In the deployed revision, `web/operations/remote_agent.py` uses a shared four-thread pool for observations, health checks and login work. Its `process` method tracks active work per account. The `credentials` response can start a login check in place of the scheduled observation, and `observe` offers a reporting opportunity through the heartbeat. Inspect `web/operations/remote_hosts.py`, `web/operations/enrollment.py` and `web/reporting/remote.py` when comparing verification overlaps and report ages. The host concurrency field used by `web/operations/fleet_runtime.py` does not enforce a one-at-a-time limit here. Check events as well as the configuration. Overlapping check statuses alone do not measure simultaneous broker calls.

The existing `resize_host` function in `web/operations/host_setup.py` checks the previous limit and minimum occupancy, audits the change and signals extra capacity. The limit and concurrent check setting are separate. Check the assigned identities through `web/operations/server_health.py` and reconcile the subsequent reports through `web/reporting/reconciliation.py`. Signed health identifies open accounts and observation issues. It does not include host CPU utilization.

## 16 December · Phase 3 and 8.6g · Six-account reporting and recovery checks

**Test window** · Confirm the owner demo count and creation order in `web/trading/models.py` before each run. Use the latest demo's actual creation timestamp. Exclude its initial verification from the scheduled recheck count. Compare the worker observation timestamp in `web/operations/remote_hosts.py` and the successful report timestamp in `web/reporting/models.py` against the restart time. The account, slot and enrollment version must remain unchanged.

**Report scope** · Test single and combined selections with `scope`, `deal_query`, `reports`, `broker_snapshots` and `export` in `web/reporting/views.py`. Record query timings separately from browser checks. Use `web/reporting/reconciliation.py` for coverage. Two six-way query runs showed different maximum latencies, so record both the slowest request and the 95th percentile. The load tests use the Django report functions directly. Only interactive checks exercise the live browser session.

## 16 December · Phase 3 and 8.6g · Five-demo diagnostics

**Account state** · In `web/operations/remote_hosts.py`, a worker heartbeat checks the assigned login, path, server and environment. Its snapshot stores counts for positions and pending orders. In `web/reporting/models.py`, `BrokerSnapshot.positions` stores a list. When testing flat demos, expect zero for the worker position count and an empty list in the report. In `web/reporting/views.py`, compare `reports`, `broker_snapshots` and `export` for the same account selection. Check that funding stays separate from trades.

**Load** · In `web/operations/remote_agent.py`, the agent schedules observations on a 30-second cycle and has a four-thread pool. The machine's configured login check limit of one does not serialize every operation. Record both the Windows CPU graph and report arrival times as the account count grows. A coincident CPU peak alone does not establish its cause. The Windows-only local collector in `web/operations/terminal_resources.py` cannot measure a separate Windows host from Linux.

## 16 December · Phase 3 and 8.6g · Four-demo checks

The production test exercised `seat_for_registration` in `web/operations/capacity.py` at the full limit and inside a rolled-back five-slot trial. The committed change used `resize_host` in `web/operations/host_setup.py` with the previous limit of four. Check `machine_counts` for available seats and `web/operations/server_health.py` for matching open account identities before and after resizing. Changing the limit alone did not install a terminal.

For each demo, compare enrollment events in `web/operations/enrollment.py`, worker observations in `web/operations/remote_hosts.py`, report filters in `web/reporting/views.py` and coverage in `web/reporting/reconciliation.py`. Windows Task Manager's **Details** view filtered to `terminal64.exe` showed all four processes running. Verify continuing observations and advancing reports when the Processes tab displays a conflicting status. No application files changed.

## 16 December · Phase 3 · Overnight production evidence

The signed agent response in `web/operations/server_health.py` identifies the currently open terminals. `web/operations/enrollment.py` records scheduled login checks and worker-ready events. The heartbeat handler in `web/operations/remote_hosts.py` updates the last observation in place. The time between worker-ready events therefore measures login cadence, not the time between heartbeats. Use gateway sync timestamps, enrollment outcomes and `BrokerSnapshot.received_at` together to assess overnight continuity. Check both the accounting interval and snapshot freshness. No application code changed.

## 16 December · Phase 3 · Owner server access

- `web/portal/urls.py`, `hosting_overview.server_access` and `web/portal/navigation.py` add **Windows hosting → Server access** to owner navigation, mobile links and search. The GET-only view uses the existing session and MFA checks, requires a superuser and prevents caching. The customer/worker guide links to the new page for a returning operator.
- `web/config/settings.py` reads optional host references documented in `web/.env.example`. The guide validates IPv4 addresses, hostnames and fingerprints before creating commands. Unconfigured machines use manual instructions. `web/portal/templates/portal/server_access.html` reuses the connection guide layout. `web/portal/static/portal/server_access.js` copies the selected block or highlights it for manual copying. No remote operations, database writes, password inputs or pairing changes are introduced by the page.
- `web/portal/test_hosting_guide.py` and `web/portal/test_browser.py` cover permission boundaries, incomplete configuration, copy behavior, navigation and narrow viewports.

## 16 December · Phase 3 and 8.6g · Three connected demos

- `web/operations/enrollment.py` and `web/operations/remote_hosts.py` provide scheduled login checks and signed worker health. Rechecked owner cards and distinct terminal assignments across a controlled gateway restart. Windows Task Manager showed three MetaTrader 5 background processes.
- `web/reporting/remote.py` advances each account's collection window. Checked every stored window against the accounting data and used `web/reporting/reconciliation.py` for coverage. In `web/reporting/views.py`, exercised `scope`, `deal_query` and `deal_data` under simultaneous read-only requests. Compared rendered reports, broker snapshots and CSV contents for each demo, a pair, and the whole owner portfolio. Those in-process checks cover output formatting. Each owner Reports link was also checked separately in Chrome.
- `web/operations/capacity.py` rejected overflow at three. A temporary reservation after increasing the limit picked the same host and was rolled back. `web/operations/host_setup.py` then raised the persisted test limit from three to four. No schema, application code, account binding or automation changes.

## 16 December · Phase 3 and 8.6g · Two-demo production verification

The signed worker channel in `web/operations/remote_hosts.py`, periodic login checks in `web/operations/enrollment.py`, import in `web/reporting/remote.py` and accounting audit in `web/reporting/reconciliation.py` passed the two-demo read-only test. Verified the owner Accounts view and both filtered report views in Chrome. `web/operations/capacity.py` denied overflow and selected the expected machine in a rollback-only test. `web/operations/host_setup.py` raised the actual limit to three for the next demo. No application code or schema changes in this verification step.

## 16 December · Phase 3 and 8.6g · Follow-up checks on Windows

- `web/operations/terminal_desktop.py` selects the private desktop for a managed terminal. A single-use helper launches on the matching desktop before importing MT5. It sends input and output over inherited pipes and limits child runtime. Existing terminals without a dedicated desktop retain their original behavior.
- `web/operations/enrollment_probe.py` validates the requested account against the job and path. `web/operations/remote_agent.py` uses this helper for the three follow-up actions of verification, observation and report capture. An accepted heartbeat clears the previous observation error. The worker sends bounded diagnostic codes only when challenged.
- `web/operations/server_health.py` validates optional diagnostics against assignments for this host. Older agent replies are accepted. This changes the signed worker endpoint. It adds no fields to customer responses or trading authorization. The owner server check, account connection and report pages still read the existing database records. No schema, fee, scheduling or order rules changed.
- `web/operations/test_terminal_desktop.py` verifies real Windows desktop separation and private pipe handoff with synthetic input. `web/operations/test_remote_hosts.py` covers scoped diagnostics, rejection of arbitrary text and clearing after success. Production acceptance requires fresh observations and advancing reports from both authenticated demos.

## 16 December · Paired login retries and broker report collection

- `web/operations/enrollment.py` owns the account-level pause and resume transition, worker lease invalidation, permission checks and enrollment audit events. `web/operations/management/commands/product_enrollment.py` and `web/portal/views.py` call the same service. Existing verified, transferred, deleting and active trading accounts cannot enter the new retry state.
- `web/portal/account_status.py`, `templatetags/presentation.py`, the connection, steps, removal and fleet reports templates, and the account setup and removal scripts distinguish a connection retry, a stopped check and an early terminal exit. Owners and customers can manage their eligible account from the connection screen. Account deletion uses the original cleanup service and preserves other accounts.
- `web/operations/terminal_desktop.py` scopes Windows desktop creation to managed UUID directories. `enrollment_probe.py`, `trading_terminal_probe.py` and `provisioning_files.py` handle launch, access and shutdown. `deploy/phase2/package_worker.py` includes the helper in the private release.
- `remote_agent.py` handles read-only snapshots and captures in child processes. `remote_hosts.py` dispatches signed heartbeats and reports. `web/reporting/remote.py` binds each request to worker, account, slot, credential version, report window and cursor. `collection.py` requests remote collection for paired hosts. Existing local installations retain their local capture workflow. The gateway reuses the existing importer and progress tables. The paired agent initiates these reads on observations. There is no additional Celery service, migration or change to trading rules.
- Regression coverage includes `operations.test_remote_hosts`, `operations.test_terminal_desktop`, `portal.test_browser`, `reporting.test_broker_import` and `reporting.test_history_clock`. Live Windows acceptance requires the new agent, a recent signed inventory and advancing snapshots for each demo.

## 16 December · Phase 3 production pairing

- **Connected demo and reporting** · `web/operations/remote_agent.py` reads the open terminal through `native_snapshot`. `web/operations/remote_hosts.py` validates the account, terminal, mode and server before recording an observation. `web/portal/account_status.py` derives the login label. `web/operations/host_setup.py` owns the guarded limit change. Verified the first connected account and observed gateway recovery. [Test record](current_project_handoff.md).
- **Open remote reporting path** · `web/reporting/fleet_collection.py` calls `collect_worker_tick` in `web/reporting/collection.py`, which resolves the terminal on the collector machine. The installed Windows package built by `deploy/phase2/package_worker.py` includes the MT5 source helper. Its remote heartbeat does not transport full broker captures to `web/reporting/broker_import.py`. A future fix needs account-bound, retry-safe import and coverage tests before relying on broker history. No runtime code changed during this check.

- [Deployment and owner actions](project_commands.md#deployment-checks-after-the-standalone-run). The production service definition comes from `deploy/linux/tradehum_worker_gateway.service`. It runs `deploy/central.py gateway` on loopback. Nginx terminates TLS on the restricted listener and forwards the original hostname and HTTPS scheme. The firewall, certificate, runtime configuration, keys and published release remain outside Git.
- `web/operations/worker_release.py` builds the verified installer. `web/operations/Setup.ps1` and `worker_download.py` run the Windows bootstrap. `web/operations/remote_hosts.py` handles approval and authenticated sync. `web/operations/server_health.py` records the fresh challenge result. A configured release and an empty host record alone cannot establish a worker heartbeat or MT5 capacity.
- `web/operations/host_setup.py` calculates owner-visible usage and changes admission. `capacity.py` handles reservation decisions. `account_onboarding.py` stages the assigned login check. `remote_agent.py` reports the worker and managed terminal state. `terminal_cleanup.py` releases the disabled slot after the authenticated cleanup receipt. [Live evidence and remaining checks](current_project_handoff.md) separate the real empty-slot cleanup from the rollback-only account tests. No application code, schema or execution policy changed.

## 15 December · Windows sizing experiment

- The two local result folders under ignored `data/product_platform/capacity-test/vps-evidence-20261215` contain CSV evidence and standalone reports. The detailed report is `Results-20261215-181430/report.html`. The short-lived test fixture is recreated on each burst. CPU outside the monitored child processes is an aggregate. [Preflight and test interpretation](current_project_handoff.md).
- `deploy/windows/build_capacity_check.py` assembles an isolated portable Python runtime, the signed terminal from the locally selected archive, the profile helper and dependencies of the synthetic entry fixture. Output under `data/product_platform/capacity-test` stays outside Git.
- `deploy/windows/capacity_check.py` owns the stage limits, GUI, synchronized simulated sends, local CSV output and cleanup for its own processes. It uses the existing `AccountMessageTests` fixture and `web/operations/terminal_profile.py`. The follow-up samples process CPU from the handles it created and records cutoff and cleanup outcomes separately. See [usage and measurement limits](project_commands.md).
- `deploy/windows/test_capacity_check.py` checks cutoffs, messaging, timing aggregation and bridge isolation. The standalone operator kit has no caller in the deployed app, no customer or owner screen change, no database migration and no scheduler, billing, trading or capacity rule change.

## 15 December · Private MT5 profile cleanup

- **Ownership and files**. `web/operations/terminal_process.py` removes UUID-scoped installations and runtime files. `web/operations/terminal_profile.py` derives the single MT5 profile ID from the uppercase UTF-16LE installation path and checks the UTF-16 `origin.txt` before removing content. The ID is a locator. Ownership comes from the approved private terminal and its matching origin. A copied origin in a different directory never qualifies. The profile belongs to the Windows identity that ran MT5.
- **Two host callers**. `terminal_cleanup.clean_one` uses the local cleanup job. `remote_agent.Agent.cleanup` uses the gateway claim for removal or a private installation refresh. They share `remove_private_files`. Locked files retain the origin for a retry. Mismatched or redirected data blocks confirmation. Runtime-only cleanup for imported terminals skips profiles. Parking, ordinary stops and transfer archives have separate lifecycles. `web/scripts/check_paid_host_connection.py` also cleans its own temporary test profiles after the temporary installation disappears.
- **Screens and deployment**. Customer Accounts and owner Windows terminal limits continue using existing deletion and capacity state. Server details shows a pending cleanup and worker release. No new screen, database migration, billing rule or scheduler. `deploy/phase2/package_worker.py` ships the profile helper to Windows. Existing installs require a worker update. Previous orphaned folders are outside the cleanup job's scope.
- **Checks**. `test_terminal_profile.py`, `test_terminal_cleanup.py` and `test_remote_hosts.py` in `web/operations` cover ownership, linked paths, locks, recovery, real portable MT5 and remote acknowledgment. See [local commands](project_commands.md) and [results](current_project_handoff.md).

## 14 December · Add account verification status

**Related acceptance checks** · In `deploy/phase1/celery_acceptance.py`, the private SMTP fixture registers its four synthetic recipients in the temporary database so `operations.capacity_alerts.send_delivery` reaches the SMTP timeout path. It checks that all four attempts require review. External Exness settings stay empty. In `deploy/phase1/celery_load.py`, synthetic registrations include individual `PartnerAdmission` records before the capacity job dispatches them. This models admission only. Login and final affiliation stay unverified. Production recipient, admission and trading rules are unchanged.

- **Rule owner** · `web/portal/account_status.py` builds the shared login snapshot. A saved, enabled remote enrollment awaiting its first check is pending. Verification still requires the evidence checked in `operations/enrollment.py`. Partner status comes from `TradingAccount.partner_feedback`. Trading permission and activation remain separate decisions.
- **Callers** · Four consumers in `web/portal/views.py` use the snapshot for the initial account directory or details, the connection screen, the registration receipt and live activity. The registration POST and receipt recovery both identify results requiring follow-up. The owner and customer share these screens. The receipt remains scoped to the registering user.
- **Browser** · `web/portal/static/portal/account_setup.js` uses the returned account ID to update the open result and the matching card together. The short refresh interval is bounded. Normal polling continues until the result closes. `account_workspace.css` distinguishes the result heading. Under `web/portal/templates/portal/`, `account_steps.html` explains a queued check and `workspace.html`, `account_register.html`, `account_connection.html` and `setup_status.html` request the updated assets.
- **Impact** · No schema or record changes, new jobs, permission changes or worker deployment. The browser reads progress without resubmitting credentials, requesting another login or starting automation. `web/portal/test_browser.py` covers a delayed remote check, retry, partner confirmation, disabled trading and one submission. `web/portal/test_local_tunnel.py` covers recovery, privacy, a real rejection state and the queued connection screen.

## 14 December · Owner connection guide and customer trading access

The guide template loads `hosting_guide.js` and `hosting_guide.css` only on the owner page. The full-width layout tracks the current group and step on scroll, anchor jumps and resize. The existing superuser gate controls both navigation and direct access. No records or scheduled jobs change.

- **Owner guide** — `portal/urls.py` and `portal/navigation.py` expose the read-only `hosting-guide` view. `portal/hosting_overview.py` uses existing session, owner, heartbeat, enrollment and capacity checks for one machine ID. The lookup performs no pairing, job creation or admission changes. `hosting_guide.html` and `hosting_guide.css` provide numbered routes and local sandbox instructions. Server list, detail and pairing templates link to the guide. Recheck `portal.test_hosting_guide` and the guide browser test when changing server status or navigation.
- **Customer account controls** — `operations/mt5_permissions.py` supplies the MT5 explanation. `operations/account_access_status.py` presents known restrictions consistently for stopped and unselected accounts. `portal/account_status.py`, `account_steps.html`, `account_controls.html`, `account_workspace.css` and `account_setup.js` render the current state across Accounts, account detail and MT5 connection. The script version is updated on all four loaders. The check uses the existing connection action. Enabling an eligible account and cancelling pending activation remain separate actions.
- **Deferred activation** — `operations/automation.py` gives a pending remote check a validation code so normal selection rollback still runs. `portal/views.py` translates that outcome for the web client. Activation eligibility, enrollment evidence, billing and retry schedules are unchanged. No migration, backfill or new task. See [billing impact](billing_change_impact.md) and [test commands](project_commands.md) for paid account choices, remote enrollment and UI regression checks.

## 14 December · First login recovery and local sandbox reset

- `web/operations/enrollment.py` owns the unused, never-verified private installation check. A failed broker directory lookup schedules one rebuild. An explicit credentials replacement after a rejected initial login can also rebuild. Existing verified terminals, imported installations and active execution are excluded. A rejected sign-in alone causes no password retries.
- `web/operations/remote_hosts.py` withholds those account IDs from work and credential dispatch. `terminal_cleanup.py` checks the paired host, exact UUID path, slot ownership and claim before accepting the worker's confirmation. A rebuild retains the disabled slot and encrypted enrollment. Deletion continues to require the normal release acknowledgement. No new worker binary or schema. Regression coverage in `test_remote_hosts.py` and `test_terminal_cleanup.py`.
- `web/operations/capacity.py` closes remaining signup alerts on placement. The capacity job and owner waiting list are covered by `test_capacity_reservations.py`. The portal's account status, connection steps, registration forms, shared MT5 password field, presentation labels, setup script and workspace styles affect customer and owner Accounts, setup and connection pages. `web/portal/test_browser.py` tests updates, accessible reveal controls, enrollment, waiting and the signup link.
- `web/billing/management/commands/reset_sandbox_customer.py` is a development command only. It requires local Compose, DEBUG, the development database, one non-privileged sandbox tester and one owner-simulated invoice. It calls account removal, waits for cleanup, then removes the local tester and unshared claims. Activated accounts, imported installations, multi-account profiles and genuine payments are outside its scope. `test_customer_access_pilot.py` covers refusal, timeout and reset. No changes to live subscription or order rules. [Operator steps](project_commands.md#14-december--pc2-repeatable-customer-test).

**14 December · Add account dialog** · `web/portal/static/portal/account_setup.js` loads registration before opening the dialog. `account_workspace.css` styles the pending link. The Accounts, connection, setup status and registration templates use the revised assets. `web/portal/test_browser.py` checks delayed responses, duplicate clicks, cancellation, failed requests and fresh form keys. [Verification](project_commands.md#14-december--add-account-dialog). No changes to stored accounts, permissions, workers or billing.

**14 December · Checkout and owner queues** · `web/billing/customer_access.py` owns customer-bound sandbox enrollment, the simulation query and settlement. `customer_access_views.py`, `templates/billing/customer_access.html` and `management/commands/product_billing_operations.py` expose the controls. `models.py` and migration 0040 link registered testers to the customer and retire unmatched invitations. See [billing impact](billing_change_impact.md#14-december--checkout-and-owner-queues). The partner dialog and `checkout_partner.js` / `.css` cover the shared pay form, crypto checkout, first payments, renewal and monthly or profit package selection. `web/portal/navigation.py` and `urls.py` serve owner counts. The sidebar, `queue_badge.html`, `workspace_navigation.css`, `queue_badges.js` and `trials.js` render and refresh counts for the original trial and capacity queues. `test_queue_badges.py`, `test_crypto_browser.py`, `test_billing_navigation.py` and `test_customer_access_pilot.py` cover these changes. No new worker or background job.

**13 December · Windows account interruptions** · `web/reporting/mt5_source.py` owns exact terminal discovery for the fleet probe, login, terminal preparation, remote observation and report capture. `web/operations/remote_agent.py` uses the same evidence for inventory. An incomplete scan cannot certify absence. `web/scripts/product_host_recovery.ps1`, `web/scripts/product_fleet_task.ps1`, `web/scripts/product_reporting_task.ps1` and `deploy/phase2/install.ps1` set Windows task priority. `web/scripts/test_product.py` gives tests lower priority. `src/trading_app/p2/demo/account_runtime.py` bounds transport backoff and records slow steps. `src/trading_app/p2/storage/journal.py` keeps durable writes for ledgers and critical states with atomic replacement for regular status updates. Shared owner and customer Accounts, details and connection screens consume runtime status. In `web/reporting/`, `broker_import.py` and `attribution.py` share `deal_clock.py` and `services.py` for account-scoped history and digest checks. `outcomes.py` builds both projections under a per-account report lock. It revalidates the target and takes the account lock shared with renewal for the batch write. A clock correction requires this lock before its first write. The reporting task and owner/customer reports use the same existing data and permissions. `test_outcomes.py` checks query bounds, idempotence, conflicting amounts, changed identity and renewal lock availability from a second database session. `test_terminal_discovery.py`, `web/scripts/test_product_task_hidden.py`, `tests/test_p2_account_runtime.py` and `tests/test_p2_diagnostics.py` cover the other changes. No new screen, billing rule, migration, Celery job or compatibility change for existing ledgers. [Tests and status checks](project_commands.md#13-december--windows-account-interruptions).

**13 December · Live account status** · `web/portal/account_status.py` combines the scoped enrollment and setup state for four view functions in `web/portal/views.py` covering the registration receipt, Accounts and account details, connection, and activity reads. `web/operations/enrollment.py` supplies verification evidence. `account_activity.py` and `account_access_status.py` remain responsible for signal readiness and access. `web/portal/static/portal/account_setup.js` follows state changes on owner and customer screens, including newly added accounts. The connection page supplies the account’s current lease to the two read-only prerequisite checks. It never requests an execution grant. Account templates, presentation labels, recovery feedback and deletion messages describe customer actions. Infrastructure controls remain in owner operations. No new background task, trading rule, billing rule, migration or data rewrite. See [replay steps and test modules](project_commands.md#13-december--live-account-status-checks).

**13 December · MT5 observation and lease recovery** · `web/operations/services.py` checks the exact lease. `runtime_lease.py` and `web/worker_gateway/api.py` distinguish an expired lease from an unavailable MT5 observation. The native `account_authorization_client.py` and `account_runtime.py` in `src/trading_app/p2/demo` recognize only those two specific refusals on renewal. `web/operations/fleet.py` and `fleet_runtime.py` manage independent reads. `account_supervisor.py` requires read-only recovery before restarting. `account_activity.py` and `account_messages.py` provide shared owner and customer account status. This changes an existing client and endpoint, with no new screen, Celery task or stored data format. See [tests](project_commands.md#13-december--mt5-recovery-checks) and [observations](current_project_handoff.md#13-december--mt5-recovery-on-the-main-computer).

**Local startup** · [Startup commands](project_commands.md#13-december--start-the-main-site-or-the-docker-lab) use `compose.yaml`, `deploy/central.py`, `web/config/central_asgi.py` and `deploy/local/nginx.conf` for the main Linux site. `deploy/local/setup.py` generates private broker settings and an ignored override for read-only Windows telemetry and optional LAN publishing. The Windows web launcher was removed. `main_worker_gateway.py` owns TLS renewal, `deploy/local/check_gateway.py` checks the listener and `operations/gateway_tls.py` checks the served certificate for the owner view in `portal/views.py` and `portal/hosting/gateway.html`. `deploy/local/acceptance.py` exercises a disposable project. The original lab is separate in `compose.lab.yaml`.

**Native MT5 handoff** · Registration, connection and activation share the Accounts, Add account and View connection screens. `trading/services.py`, `operations/pending_setup.py` and `operations/enrollment.py` separate staging and read-only checks from Windows terminal operations. `billing_tick.py` processes native work. `operations/automation.py`, `account_access_status.py` and `managed_host.py` hand explicit activation to the assigned supervisor and report its progress. Existing account identities and credentials stay in place. See [billing impact](billing_change_impact.md), `operations.test_enrollment`, `operations.test_group_placement` and `operations.test_gateway_tls`.

**Local scheduler** · `web/config/settings.py` limits the development behavior to the local setup. `web/billing/background.py` selects the effective scheduler for the owner operations screen, CLI, job execution and event requests. `billing_tick` and `operations/pending_setup.py` route pending Windows-only setup separately from remote work. Customer account forms and stored scheduler selections are unchanged. See [billing impact](billing_change_impact.md), `billing.test_background` and `operations.test_group_placement`.

## 13 December · Single-server assignment and reviewed distribution

### Local PC · FIX-4.1, FIX-4.2 and FIX-5

- **Rule and persistence**. `web/operations/placement.py` selects whole packages, identifies transfers and computes the smallest feasible set of additional servers in registration order. `web/operations/models.py` and `web/operations/migrations/0044_fleet_registration_order.py` add a sequence-backed registration number, stored trial layout and durable distribution details. Pre-existing host ordering is reconstructed from the earliest available host audit, worker connection or approved template time. Missing and tied records use the configured host name. Existing seats and installations stay in place during migration.
- **Admission**. `web/operations/capacity.py` owns pool locking, reconciliation, shared-capacity calculations and registration. `booking_plan` has five production call sites in reconciliation, placement review, trial options, the capacity dashboard and owner registration preview. `fits` has four checks in reservation consumption, queued preparation, login template selection and automation preset selection. `web/operations/automation.py` uses registration order. `web/trading/services.py` is the sole registration seat consumer. `web/accounts/views.py`, `web/portal/views.py` and `web/portal/templates/portal/account_register_fields.html` carry the owner-only one-registration approval through the guarded form submission. The service verifies it again. Standard customer requests cannot authorize distribution. The owner dashboard template `web/portal/templates/portal/capacity.html` links each recorded distribution and distinguishes pending review from immediately available capacity.
- **Approval and delivery**. `web/operations/distribution.py` owns authenticated package preview, approval, the unmetered owner decision and the shared audit. `web/operations/capacity_alerts.py` feeds the existing per-recipient outbox. `web/billing/trials.py` records the approved trial machines and uses the same server policy. `web/operations/management/commands/product_host_setup.py` and `product_trial_review.py` expose operator equivalents for paid and trial requests.
- **Screens**. Reviewed six distinct surfaces including the shared Add account form, Servers & waiting customers, Review allocation, Free trials, Capacity alerts & reservations, and the existing server detail/transfer entry point. `web/portal/hosting_overview.py`, `urls.py`, `capacity.py`, `trials.py`, `static/portal/trials.js` and templates under `web/portal/templates/portal/` named `hosting_overview.html`, `placement_review.html` and `trials.html` expose paged, owner-only choices. The same existing transfer controls protect installation moves. No new trading controls.
- **Regression tests**. `web/operations/test_group_placement.py`, `web/operations/test_capacity_reservations.py`, `web/billing/test_trial_requests.py` and `web/portal/test_browser.py` cover eligibility, concurrent commitments, paged review, account dispatch and owner actions. See the [billing impact](billing_change_impact.md), [commands](project_commands.md) and [verified results](current_project_handoff.md).

- **Customer access browser test**. In `web/billing/test_customer_access_pilot.py` the browser now waits for the Select2 combobox when the page opens and after a removal refreshes the list. The full run exposed a race clicking the native dropdown during enhancement. This is a test-only change.

### Live server · Deployment Phases 3–5

This is a central Django change. No production worker was upgraded. Rehearse the migration and use physical machines to verify assignment, disconnect, transfer and cleanup separately.

### Payment + email · P1–P3

Checkout remains available. The existing capacity and capacity_mail jobs process committed changes and durable deliveries. No provider setting, billing amount or customer trading authorization changes here.

## 13 December · Slot counts during account deletion

- **Owner of the rule** · `web/operations/host_setup.py` reports usage, pending removals, customer reservations and available slots. Physical installations still count toward the resize floor and transfer limits until their host confirms deletion. Parked terminals are excluded. An unclaimed request overdue by 90 seconds raises a diagnostic. The diagnostic cannot release a slot.
- **Callers** · Three count consumers in `web/portal/views.py` cover initial limits, resize and rename. Two more in `web/portal/hosting_overview.py` cover server detail and fleet rows. The transfer selector still subtracts all unparked installations. The owner-only limits status request reuses the same pagination and machine filter. Inventory and server detail can find the label on a cleanup job.
- **Owner screens** · Four surfaces in `web/portal/templates/portal/` changed. They are `hosting/limits.html`, `hosting/terminals.html`, `hosting_overview.html` and `hosting_server.html`. `base.html` versions the visibility fix in `web/portal/static/portal/panel_review.css`. Adjacent `host_reload.js` refreshes visible pending counts in place. Customer screens are unchanged.
- **Data and jobs** · No migrations or backfill. Existing `TerminalCleanup` rows drive the display. The deletion service, Windows worker, authenticated gateway and capacity reconciler keep their existing responsibilities. No changes to account routing, release authorization or billing. See [billing impact](billing_change_impact.md).
- **Regression coverage** · `web/operations/test_remote_hosts.py`, `web/operations/test_host_setup.py`, and `web/portal/test_browser.py` cover worker confirmation, sibling files, parked slots, edit preservation, access and pagination. [Commands](project_commands.md#cleanup-regression-tests).

## 14 December · PC2 login and worker update

- **Customer status**. `web/trading/models.py` distinguishes an Exness report match from final proof. `web/portal/account_status.py`, `operations/account_access_status.py`, `portal/views.py`, the registration, connection, account cards and setup templates, presentation filters and `account_setup.js` render a single login state. An admission receipt never unlocks execution. No schema or billing changes.
- **Owner connection checks**. `web/portal/hosting_overview.py`, `templates/portal/hosting_server.html`, `worker_check.html`, `worker_release.html`, `worker_check.js` and `hosting_capacity.css` correlate the response with the requested challenge. The Windows server inventory shows stage-specific lookup problems. The existing heartbeat and release messages supply the data. No new scheduled job.
- **Install and update**. `operations/worker_release.py`, `Setup.ps1`, `worker_download.py`, `worker_gateway/api.py`, the pairing template, `remote_host.js`, and `product_host_setup.py` issue a deterministic, checksum-verified bootstrap. A ten-minute signed download authorization is restricted to the enrolled worker, host and digest. `deploy/windows/Update-Worker.ps1`, `operations/remote_agent.py` and `remote_hosts.py` check the Windows identity and revalidate the paused empty server before stopping its task. The staged restart and fallback path remains available for occupied machines.
- **Broker lookup**. `deploy/phase2/package_worker.py` and `deploy/windows/publish.py` include the clean server directory for the exact approved template. `operations/enrollment_probe.py` uses direct login first. `operations/mt5_directory.py` checks the terminal process, recognizes the paired search controls and reports distinct failure stages. `operations/enrollment.py` treats these lookup errors as retryable. Existing customer directories are untouched.
- **Verification**. See [PC2 connection check](project_commands.md#14-december--pc2-connection-check), `test_worker_update.py`, `test_worker_release.py`, `test_enrollment.py` and `portal/test_browser.py`. The remote update and queue placement were observed. Successful MT5 sign-in remains open.
- **Open presentation issues**. `web/portal/templates/portal/account_steps.html` hides the partner panel during the waiting state. `web/operations/capacity.py` can leave a signup notice open when the last slot fills, so `web/portal/hosting_overview.py` still lists the customer after the account badge clears.

## 12 December · MT5 verification and activation

- `web/operations/mt5_directory.py` owns the signed portable terminal search. Both paths in `enrollment_probe.connect` use it, on first launch and when attaching to an existing installation. The worker build allowlist already includes it. A directory lookup alone cannot verify identity.
- `web/operations/enrollment.py` owns login proof and retry status. The display check in `account_access_status.access_status` and three checks in `automation.py` cover manual selection, direct or payment activation, and resume. A first local verification can run synchronously. Remote activation cannot run a synchronous check. A transient failure retains the existing retry timer. Broker rejection has a separate correction action. Disable stays available to a running account.
- Four owner and customer surfaces were reviewed in `web/portal` — registration receipt, account directory, account details and connection. `views.py` reads proof for receipts, the workspace and both activity endpoints. `templatetags/presentation.py`, `static/portal/account_setup.js` and seven templates under `templates/portal` handle wording, badges, polling and asset versions. Existing polling updates the login badge and activation control together.
- No migration, new queue, slot limit or changes to strategy, order submission or billing. The gateway and worker use existing verification jobs and scoped credentials. Install the worker release on each affected remote machine. Local web changes alone cannot fix another PC’s MT5 process.
- Regressions in `web/operations/test_enrollment.py`, `test_remote_hosts.py`, `web/portal/test_browser.py` and `test_local_tunnel.py` cover wizard timing, PID isolation, failed and recovered remote verification, retry timing, permission checks and private receipts. See [commands](project_commands.md) and [acceptance status](current_project_handoff.md).

## 12 December · Workspace page finder

`web/portal/navigation.py` still supplies role-specific links and the current destination. The shared `panel_header.html` includes `web/portal/templates/portal/page_finder.html` in three layouts, `panel_base.html`, `workspace.html` and `web/templates/admin/base_site.html`. The admin layout and `web/portal/templates/portal/base.html` version the shared assets together. Under `web/portal/static/portal/`, `workspace_navigation.css` styles the dialog and results scrollbar. `page_finder.js` filters links and visible sections and handles keyboard navigation. No jobs, stored data, access rules or slot calculations change. Chromium coverage in `web/portal/test_browser.py` includes both roles, maintenance, small screens, same-page jumps, scrollbars and keyboard operation.

## 12 December · Account removal without broker access

* The portal and owner CLI call `confirm_removal` in `web/trading/account_removal.py`. The portal queues work after exact confirmation, while `web/operations/management/commands/product_account_delete.py` also attempts a first pass. Internal registration rollbacks remain a separate path. `web/trading/account_lock.py` and `web/operations/deletion_check.py` guard concurrent edits.
* In `web/operations/`, `models.py`, `migrations/0042_account_deletion_queue.py` and `migrations/0043_cleanup_external_worker_data.py` add the restart-safe request and key cleanup by slot. Existing jobs stay linked to their account. The same account may need acknowledgments from two machines after a transfer. `host_transfer.py`, `controls.py`, `services.py`, `account_supervisor.py`, `terminal_capacity.py`, `capacity.py` and `host_setup.py` prevent new work, stop the owned child, and stop counting retired broker checks. `enrollment.py`, `enrollment_probe.py` and `remote_runtime.py` no longer issue deletion logins.
* `web/billing/background.py` drains requests in the capacity pass. Standalone installations also use one background worker and the Windows host sweep. `web/operations/terminal_cleanup.py` and `terminal_process.py` remove exclusive files and retain locked or unverified slots. `remote_hosts.py` and `remote_agent.py` implement host-scoped claims and separate imported-worker cleanup. Account-level grants and bound seats go away. Shared services, templates, external terminals, unrelated reservations, invoices and identity safeguards remain.
* Four portal surfaces in `web/portal/` use `views.py`, `urls.py`, `templates/portal/{account_removal,accounts_table,workspace,hosting/limits}.html` and `static/portal/{account_setup.js,account_removal.js,account_workspace.css}`. They cover the owner and customer confirmation, directory, detail, and owner terminal limits. Progress endpoints are scoped to the viewer and bounded to 100 IDs.
* Tests in `web/operations/test_{terminal_cleanup,remote_hosts,account_supervisor,host_transfer}.py` and `web/portal/test_browser.py` cover local Windows processes, host claims, transfer cleanup, retries, authorization and in-place updates. See [commands](project_commands.md), [handoff](current_project_handoff.md) and [billing impact](billing_change_impact.md).

## 12 December · Accounts directory

`web/portal/views.py` distinguishes an empty directory from zero filter matches using the existing scoped page. Under `web/portal/templates/portal/`, `workspace.html` includes `accounts_heading.html` and `accounts_table.html`, which uses `accounts_empty.html` for the owner, customer and owner viewing a customer. The last view has no registration link. The owner’s personal directory keeps three setup shortcuts. `workspace.html` and `base.html` version the changed assets.

Under `web/portal/static/portal/`, `account_workspace.css` styles the layout and `account_setup.js` refreshes the banner and directory on first registration, reusing `panel.js` for row counts. Existing records, permissions, background jobs and registration rules are unchanged. See `web/portal/test_browser.py` and [regression commands](project_commands.md).

## 12 December · First deployment scheduler ownership

`web/billing/migrations/0039_fresh_celery_jobs.py` initializes the seven existing job groups on an empty database with a broker URL. Existing job choices, users or billing history prevent takeover. `deploy/compose.celery.yaml` supplies broker settings at migrate time for opted-in Compose installs. The processing page and CLI read the same stored decisions as the workers. No new customer controls or payment rules. Tests live in `web/billing/test_background.py` and `deploy/phase1/celery_acceptance.py`.

## 12 December · Private media storage

`web/config/settings.py` places default Django storage under the existing persistent data directory. File and directory modes apply only to uploads. Public assets still use staticfiles storage. The three existing import handlers in `web/portal/views.py` read submissions directly. No new public download route, customer screen, database migration or background job. `web/tests/test_media_storage.py` covers multipart storage, access boundaries and traversal. `deploy/compose.yaml` includes it in Linux checks. `deploy/linux/test_service_units.py` protects the web and Celery write path and umask.

## 12 December · Django 6.1.4 and mail delivery

- `web/requirements.in` limits the Django series. `web/requirements.txt` pins the Windows and Linux web, gateway and Celery builds. The native MT5 environment has its own dependencies.
- `web/config/settings.py` maps the existing SMTP environment variables to the default Django mailer. `accounts/identity.py` validates production TLS before account verification, password recovery and login codes. `accounts/recovery.py` sends security notifications. `billing/notifications.py` uses the same mailer for invoice notices. Trial and capacity alerts also share the default transport.
- `web/accounts/mail_check.py` checks authentication for the owner email screen and `product_email_check`. Its longer timeout only affects the probe. `test_mail_check.py` verifies SMTP negotiation, safe failures, timeout isolation and the production identity guard. Email, trial, capacity and portal tests use Django's in-memory test mailer.
- Django admin uses an inner checkbox wrapper in 6.1. `web/portal/static/portal/maintenance.css` and the cache version in `web/templates/admin/base_site.html` keep the user and billing policy forms aligned. `web/portal/test_browser.py` checks the calendar and clock button names and tests the computed accessible name of controls that lack a plain text label.
- No new schema or changes to billing rules, trade execution or customer data. See the [test commands](project_commands.md).

## 12 December · Celery job ownership and delivery

The seven job names and queue routing live in `web/billing/job_groups.py`. `web/billing/background.py` owns the PostgreSQL fence, scheduling and backend switch. Beat enters through `config/celery_app.py` and `billing/tasks.py`; the Windows task, Linux compatibility service and CLI enter through `billing/jobs.py`. The owner panel and `product_billing_operations` share permissions and control services. Eight former capacity callbacks in settlement, fleet configuration, host sync, release and transfer paths request the same durable capacity pass. Account registration and trial approval still validate and reserve synchronously under the pool lock. Customer trading and payment validation keep their existing entry points.

`web/operations/delivery.py` owns interrupted sends and reviewed retries. Migrations billing 0038 and operations 0041 add job state and nullable delivery claims. Existing schedules default to legacy. Tests are in `billing/test_background.py`, the existing billing/fleet suites and `deploy/phase1/celery_acceptance.py`. See [operator commands](celery_operations.md).

## 11 December · P1 PDF playbook review

[`p1_strategy_pdf_review.md`](p1_strategy_pdf_review.md) owns the five-PDF review:
source rules/page references, chart checks, research citations, P1 reuse audit and
a proposed bounded follow-up. Handoff, plan and reel notebook link it. No runtime
callers, screens, background jobs, settings or existing-data migration changed.
Source coverage, local links and documentation diffs were checked; no ML/backtest
or software regression run is implied. No new command is introduced.

## 11 December · P1 saved-reel evidence catalogue

[`p1_instagram_strategy_ideas.md`](p1_instagram_strategy_ideas.md) records seven
public reel sources, verified caption/visual details, missing spoken rules and
overlap with existing research. It is not executable strategy code. The shared
handoff and research plan link it. No runtime callers, screens, background jobs,
data migrations or trading-rule consumers changed. Documentation links and scope
are the applicable checks; no new CLI or software regression tests are needed.

## 11 December · Terminal handover and cleanup

The rule owner is operations/host_transfer.py. The owner transfer view and product_host_setup command request transfers. The authenticated host sync handles enrolled workers. Operations/local_transfer.py is the native Windows source. Transfer_agent.py and transfer_files.py scope the filesystem work to one account and ticket. Grants, leases, reporting, observer claims, configuration changes, account removal and native supervision consult the same in-progress state. Remote runtime receives only the account-specific proof needed to retain the original journal. Database migration 0039 adds transfer receipts, temporary encrypted parts, worker capability reporting and the per-account ledger origin. Existing rows retain their original behavior.

Owner pages are hosting_server.html and hosting_transfer.html. The customer uses the existing account and invoice screens throughout. Account-level business permissions still come from billing. Capacity.py reconciles expired paid waits, and terminal_capacity.py, terminal_process.py and remote_hosts.py verify imported terminal absence. Test_host_transfer, test_remote_hosts, test_capacity_reservations, test_fleet_scale, the portal browser journey and the native account adapter/TLS tests cover these paths. See the [fleet acceptance register](windows_fleet_fix_register.md).

## 11 December · Worker release and downgrade lifecycle

Worker packaging uses deploy/windows/publish.py, Update-Worker.ps1 and worker_boot.py. The owner download and product_host_setup CLI share operations/worker_release.py. The enrolled agent and gateway use remote_agent.py and remote_hosts.py to exchange startup evidence. WorkerReleaseReport feeds the fleet directory and server detail. Fresh installs carry the release digest through worker_download.py and Install-Worker.ps1. Existing installations report their digest after they run a release with reporting support.

Billing/downgrade.py owns preferred accounts, the stable fallback and retention at the effective date. The change form and operator CLI use the same subscription lock. Transitions.apply_change and restore_prepaid apply reductions. Account_choices.allocate restores additional places when coverage expands. Pending setup, reservation, enrollment and activation all consume retained-account state. Trial_release.py and terminal_capacity.py handle lifecycle receipts, authenticated host claims and local terminal reclamation. Operations migration 0038 and billing migration 0036 are additive. Accounts and invoice histories survive migration. Tests are in test_prepaid_cycles, test_capacity_reservations, test_worker_release, test_remote_hosts, test_browser and deploy/windows/test_worker_update.py. See [fleet register](windows_fleet_fix_register.md).

## December 11 · Trial approvals and signal repairs

Owner trial requests and capacity decisions live in `web/billing/trials.py`. The queue is available under Customer management → Free trials. Shared parser, fallback, broker binding and collector changes are documented in the [December signal audit](signal_audit_20261210_11.md#december-11-repairs). See [verification commands](project_commands.md#free-trial-review-and-december-signal-verification) and the [fleet acceptance checklist](windows_fleet_fix_register.md#free-trial-requests-and-owner-approval).

## 10 December · Paid MT5 setup and Windows capacity

The account API and HTTPS customer form call trading/services.py. operations/capacity.py owns allocation. operations/pending_setup.py handles encrypted waiting credentials, retries, enrollment and customer messages. operations/trial_release.py fences expired trials. operations/terminal_process.py owns scoped shutdown. operations/server_health.py, remote_hosts.py and remote_agent.py exchange worker-bound health and cleanup messages. billing/jobs.py runs reconciliation and dispatch. The four primary screens are customer Accounts, account connection, the owner's setup-request directory and server detail. test_capacity_reservations.py, test_fleet_scale.py, test_remote_hosts.py and portal/test_browser.py cover these paths. See [Windows fleet implementation and verification](windows_fleet_fix_register.md).

## December 9 | Windows fleet capacity audit

The [Windows fleet fix register](windows_fleet_fix_register.md) maps allocation, billing transitions, worker identity, owner monitoring and trial expiry to their implementation and tests. FIX-1 through FIX-5 are open independently of deployment Phase 3. The [fleet implementation plan](windows_fleet_fix_register.md#implementation-plan) lists request persistence, account-bound provisioning, status transitions, cleanup and acceptance cases.

## December 9 | Windows hosting navigation

Hosting routes are in `web/portal/urls.py`. The owner view in `web/portal/views.py` loads data for the selected task. `web/portal/templates/portal/host_setup.html` contains the common heading and notices. The six task templates are under `web/portal/templates/portal/hosting/`. Sidebar destinations come from `web/portal/navigation.py`. Old fragment links are handled by `web/portal/static/portal/hosting_bookmarks.js`.

## December 8 | Windows worker rollout

Worker delivery spans the publisher and installer in deploy/windows, the worker_release and worker_download modules, the host installer gateway route, and two owner entry points (Windows hosting and product_host_setup). Both use the same release metadata and existing host invitations. Remote enrollment and per-account provisioning keep their existing records. Regression coverage lives in operations/test_worker_release.py and operations/test_remote_hosts.py. See the [worker rollout runbook](lan_worker_phase3.md).

## December 7 | Close here around entry

December 8 signal audit impact: `signals/reviewed_language.py` and `signals/workflow.py` interpret full entry and basket-stop clauses for both gateway and worker. `demo/provisional.py` retains the verified reply target when a price batch is rejected. `web/operations/fallback_service.py` identifies identical edits for the interpreter and delivery gate. Existing ledgers require no migration. See the [repair and tests](signal_audit_20261207_08.md#december-8-repair).

`src/trading_app/p2/signals/workflow_phrases.py` owns the entry-relative close clause. Two consumers use the shared interpretation, the gateway fallback router and the account worker. Existing group binding, expiry and broker quote checks apply. No screen, database or historical record changes. Regressions cover routing, price waiting, deduplication and an unthreaded three-position group in `test_p2_fallback_route`, `test_p2_entry_exits` and `test_p2_trade_group_mode`.

## December 7 | Verified MT5 terminal updates

`operations/provisioning_files.py` verifies both executable hashes, Authenticode signatures, terminal product metadata, matching signing certificate and forward version relative to the approved template. The account-scoped rule feeds two local job paths (enrollment recheck and terminal preparation) and two remote paths (credential check and runtime). Initial enrollment uses the exact template. The existing account recovery control and its broker evidence remain authoritative. Tests are in `operations/test_enrollment.py` and `tests/test_p2_account_terminal_startup.py`. No database migration.

## December 7 | Phase 3 LAN gateway address

`deploy/phase3/Enable-LanFirewall.ps1` also updates the existing lab rule after an address change. The LAN Compose binding, certificate, PC2 kit origin and CA, main host identity origin, and broker preset must agree. Verification covered the active firewall scope, the kit’s HTTPS probe and the main heartbeat. See the [LAN test runbook](lan_worker_phase3.md).

## December 7 | Channel management and flat-account recovery

Numeric stops and context closes pass through `signals/reviewed_language.py` and `signals/workflow.py`. A directional limit cancellation uses `signals/parser.py`, `demo/controller.py`, `demo/pending_replacement.py` and `demo/engine.py`. The reversal also uses `demo/provisional.py`. Changes to protection lifetime and retry need `demo/workflow_binding.py`, `demo/workflow_execution.py`, `demo/exit_conditions.py` and the native preflight. Updating evidence affects `demo/account_messages.py`, the acknowledgment limits in `web/operations/live_signals.py` and `web/portal/activity_copy.py`. Flat recovery freshness lives in `demo/native_groups.py`. See the [regression and broker evidence](signal_loss_review_20261203_04.md#december-7-fixes-and-verification).

## December 7 | Local gateway renewal

`web/operations/gateway_tls.py` owns local issuance, trust publication and TLS context rotation. Check the serve command, managed-host startup check, publisher and policy status checks, and the Windows hosting screen when changing this rule. Existing installations use the same encrypted key and managed CA path. Remote-worker enrollment has a separate trust configuration. See the [local TLS runbook](product_platform_commands.md#local-gateway-certificate-renewal).

## December 7 | Weekend interpretation policy

`src/trading_app/p2/signals/fallback.py` owns routing, masking and weekly hours. Two runtime callers in `web/operations/fallback_service.py` check routing at reservation and delivery. The sender checks the clock again before dispatch. One owner signal-history screen uses `SignalFallbackReview.explanation`. Stored historical decisions retain their original status. `fallback_api.py` exposes response usage to `web/scripts/replay_fallback_usage.py`. See the [fallback runbook](openai_signal_fallback_plan.md#december-7--open-session-routing-and-measured-cost) for tests.

## December 5 | P1 chart-concept forecasting files

- `decision_episodes/concept_features.py`: `ConceptState.push()` calculates
  causal chart-pattern proxies; `ConceptStream.push()` enforces candle timing.
- `decision_episodes/concept_research.py`: `assemble()` builds exact-aligned
  feature sidecars; `run()` fits the fixed comparison; `summarize()` evaluates;
  `inspect()` verifies saved artifacts without loading model pickle objects.
- `services/market_prediction_concepts.py`: offline `run` / `inspect` CLI.
- `decision_episodes/concept_artifacts.py`: same cell format/scoring with bounded
  PermissionError-only directory publication retry; never overwrite targets.
- `tests/test_market_prediction_concepts.py`: pattern math, causality, family
  isolation and artifact integrity tests. Python paths above are below
  `src/trading_app/`; see [the full guide](p1_chart_concept_screen.md).

## December 5 | Remote Windows worker

Remote machine enrollment, account-specific broker checks and Windows runtime supervision are mapped in the [Phase 2 worker runbook](remote_windows_phase2.md#change-map).

## December 4 | Signal and worker audit

The [December 4 audit](signal_audit_20261204.md) covers reviewed_language and workflow parsing, provisional entry and details handling, workflow binding and execution, and live_signals delivery during permission expiry.

## December 3 | Entry latency and explanatory close text

Rule owners: signals/reviewed_language.py for the exact close phrase and signals/workflow.py for interpretation. demo/workflow_execution.py and workflow_binding.py reconstruct causal context and bind the owned positions. Publishing and dispatch flow through demo/account_publisher.py, web/operations/live_signals.py, web/worker_gateway/signal_wakeup.py and api.py. Group grants flow through demo/account_authorization_client.py, account_adapter.py and web/operations/native_authorization.py. Native evidence and snapshot reuse are owned by demo/native_broker.py, native_groups.py and account_movements.py. demo/controller.py records native starts per allocation. demo/linked_entries.py checks the preceding five-minute source window for potential HEDGE/ADD markers before reconstructing a workflow. web/scripts/product_host_reload.ps1 coordinates the shared collector lock as well as the scheduled process tree. Both demo and live workers use the same account path. No screen, model migration or new configuration variable is required. Old ledgers stay readable. Existing sources keep their original timestamps. Tests cover publisher, gateway, native authorization, snapshot race, workflow, account messages and the entry latency benchmark.

## December 3 | OPEN EXTRA GOLD BUYS and the 3767 follow-up

The two callers affected are provisional.handle/detail_target and controller.persist_ready/execute_entry. Only an independently classified, fully unsent standalone EXTRA lets the new complete signal proceed without inferring another parent. NativeBroker.snapshot/evidence shares one positions observation for prior verified closures within a consistent snapshot. No screens, data migrations or configuration changes. Tests in test_p2_trade_group_mode and test_p2_snapshot_race.

## December 3 | Missed OPEN GOLD BUYS at 19:35 Dhaka

Provisional detail ownership is in src/trading_app/p2/demo/provisional.py. The standalone full-contract path reads the frozen layout, all-unsent marker and native journal. entry_dependencies.py checks eligible channel close instructions. NativeBroker and AccountNativeBroker supply coherent closed-trade proof only to the engine's monitoring reconciliation. Controller decision diagnostics cover the pre-engine stages. These changes affect both account types; current and historical evidence continues to appear on account signal history. Tests are listed in project_commands.md.

## December 3 | Global two- or three-trade signal groups

web/operations/entry_control.py owns the setting shared by two writers (owner Trade controls and the operator CLI). runtime_lease.py delivers it with the worker snapshot. p2/demo/group_sizing.py owns volume distribution. engine.py builds the group plan and persists the physical legs. The native order, provisional amendment, entry-stop recovery and management paths use that layout. Workflow binding maps provider TP labels onto live positions after a two-target update. Two reporting surfaces affected are take-profit outcomes and trade attribution/export. Account lot rules describe the total that will be split. Historical two-leg groups use their existing allocation numbers.

Regression entry points include test_p2_trade_group_mode, operations.test_trade_group_settings, portal.test_browser, reporting.test_product_attribution and reporting.test_outcomes. Connected demo acceptance uses web/scripts/demo_pair_acceptance.py. No environment variable is required.

## December 3 | Missed short call and fresh 3679 signal

The product adapter dispatch in native_broker.py reads one pair snapshot and validates both orders. NativeGroups.admit checks both reservations at the pair boundary. The controller decision and provisional.detail_target are the two consumers updated for expired entries. The message history consumes their existing outcomes. No schema or screen changes. Historical settled precursors need both allocations explicitly unsent and no native attempt before independently complete details can qualify.

## December 3 | Product paired entry dispatch

One engine branch calls the native pair submission method for both account modes and both entry types. The product account adapter selects this path, and the controller heartbeat exposes `entry_dispatch`. The supervisor no longer forwards a demo-only switch. The native reservation adapter handles pre-send quote refreshes. Existing journals and the entry grant API retain their contracts. No panel or schema edits are required. Regression coverage lives in the account adapter, controller, account modes, product pending sequences, lost-pending and recorder isolation tests.

## Linux central services · Deployment Phase 1

`deploy/central.py` owns the launch commands consumed by local Compose and native systemd. `web/config/central_asgi.py` serves collected panel assets. `operations.publisher_setup.validate_collector` validates reviewed routes through the platform's trading-capable Python interpreter. The existing owner publisher setup is its caller. Customer billing screens, schema and entitlement rules use the existing Django code. `deploy/phase1/bootstrap.py` provisions development databases and `acceptance.py` verifies persistence across container replacement. The [Phase 1 runbook](linux_central_phase1.md) maps each process to its state, configuration and tests.

## OpenAI interpreter · December 3

`managed_host._serve_locked` supervises the interpreter. `runtime_lease.renew` and `close_all.pending_commands` supply the signed close-work hint consumed by `AccountRuntime.step`. The account loop measures its entire idle cycle, and `account_messages.process_once` records gateway and local timings in the controller decision journal. Two runtime consumers (gateway and worker) enforce execution scope. Signal history is the existing owner-facing evidence screen. Historic decisions do not acquire timing data retroactively.

The [change map and operating limits](openai_signal_fallback_plan.md) cover two consumers of `p2/signals/fallback.py`: the shared Django interpretation service and the enrolled-account delivery path. The standalone observer reads committed channel receipts, and `operations/fallback_api.py` owns the only production HTTP call. The gateway attaches an approved proposal to a first eligible demo or real claim; the account session revalidates the original text and the controller passes the scoped intent through the existing workflow ledger, binding, broker permissions and per-leg evidence. Migration 0030 adds two tables. Existing receipts are not backfilled. One owner-facing screen, account Signal history, displays the result. Regression coverage is in `test_fallback_api`, `test_fallback_service`, `test_p2_fallback_route`, `test_p2_fallback_demo` and the owner Signal history browser test.

## Two-target execution

The [December 2 change map](trade_controls_and_signal_dispatch_20261202.md) covers the independent demo dispatch option, worker-to-panel evidence and scoped owner controls. The following sequential path applies with the pilot disabled.

`src/trading_app/p2/demo/engine.py` prepares TP2 from verified TP1 evidence, using the same read for the protection check and actual fill price. `native_broker.py` owns final broker validation and submission. The worker uses this path for new signals. Existing ledger and panel formats are unaffected. See `tests/test_p2_demo.py`, `tests/test_p2_native_broker.py` and the [December 1 trace](signal_review_20261201.md#follow-up).

## Panel sidebar

`.sidebar-children a::before` in `workspace_navigation.css` draws the child-link lights and their glow. The desktop/mobile active-submenu regression in `portal/test_browser.py` checks their size, border and shadow in both states.

`web/portal/navigation.py` defines the role-specific destinations, their menu groups and the active page. The sidebar and page finder use the same destinations. `sidebar.html` renders the active submenu open. `workspace_navigation.css` styles the menu, `motion.css` animates its disclosures, and `panel.js` brings the current link into view on navigation and mobile drawer opening. Update the browser journeys in `portal/test_browser.py` when changing these controls.

## Exness partner notice at checkout

`portal/panel_base.html` mounts `billing/checkout_partner_dialog.html` for customers. The shared pay button, network selection form and existing hosted checkout link opt in through `data-partner-payment`. The two `billing/checkout_partner` static assets handle appearance and interaction. Payment status refresh, settlement and account verification use their existing paths.

## Shorter package cards · November 30

Card copy is saved in PackageVersion.description or BillingPolicy trial/enterprise descriptions via the existing owner services. docs/packages.md and docs/packages-copy.html hold the editable short copy. The Markdown also retains the unused points. profit_offer.css and offer_palette.css control desktop catalogue columns, and festival_card.html owns the discounted fact rows.

## Package-card export v4

The active-offer renderer uses v4 of the owner-specified TradeHum design folder. The six Django scene templates, festival_card.html and seasonal_cards.css must move together when the export changes. Creepster and Fredoka join the existing locally hosted faces. The ordinary card branch and quote service keep their existing contracts.

## Festival package-card presentation

`PackageVersion.discount` remains the source of eligibility, original amount, savings and total. The `package_price` template tag prepares the display fields and chooses one of six fixed scene templates. The public monthly, panel monthly and shared profit-sharing templates include `billing/festival_card.html` only for an active discount. Their action partials still own the package links, disabled states and CSRF-protected posts. `billing/seasonal_cards.css` and `billing/occasion-fonts/` supply the exported design. This change needs no migration, job or price update. Browser regression coverage is in `billing.test_package_discounts`.

## Customer email verification and login

`web/accounts/identity.py` owns signup, reset and email links. `verification.py` and the shared `accounts/identity_email.html` template provide mail delivery and content. `web/portal/views.py`, its URL routes and the public auth templates handle signup confirmation, the inbox screen, expired links, password confirmation and the second-step UI. `web/accounts/web_login.py` creates the password challenge and preserves the destination. `email_login.py` issues and consumes customer codes. `mfa.py` checks the resulting session proof. The staff and owner login path retains its authenticator requirement. Migration `accounts/0006_email_login_code.py` adds a table without backfilling or changing existing customer authentication data. Email delivery is synchronous. For verification coverage see `web/accounts/test_customer_email_flow.py`, `web/portal/test_customer_verification_browser.py` and the customer identity command in the command index.

## Owner trading permission

The ownership rule lives in `billing.services.owner_plan_exempt`. Three execution paths maintain an owner's already approved configuration through `operations.approval_renewal`: the authenticated worker lease, an explicit runtime control, and supervisor preparation after downtime. Each successor preserves the reviewed account identity, slot and risk settings. The account card uses `operations.account_access_status` for initial display and polling. The owner configuration page labels the technical worker deadline separately. Existing enabled records qualify by ownership. Review the worker-key, configuration, runtime-control, supervisor and customer expiry tests when changing this rule.

## Payment result and registration capacity

- `web/billing/nowpayments.py` supplies the completion and cancellation URLs. `crypto_views.py` serves the invoice-specific result, `portal.py` handles return to My billing after handoff, and `catalogue.after_login` restores the destination after login or MFA.
- `web/billing/presentation.py` maps stored invoice and receipt evidence to the result heading and explanation. `payment_result.html`, `payment_result_card.html`, and the billing result CSS and JavaScript render and refresh the result.
- `web/portal/views.py` supplies both account-directory screens with the customer's total and remaining capacity. `accounts_heading.html`, `account_workspace.css`, and `account_setup.js` present those values. The trading registration service and both screens use `billing.customer_access.trading_access` and the same eligible states.
- See [billing change impact](billing_change_impact.md) for existing-invoice treatment, settlement boundaries, and affected screens.

## Monthly renewal

The [billing change map](billing_change_impact.md#monthly-renewal-and-active-package-selection) identifies the catalogue rule, scheduled invoice job, panel notice and payment paths. Existing paid subscriptions use their stored paid-through date and invoice terms.

## Owner package removal

Catalogue deletion is owned by web/billing/commercial.py. The package list API and owner register implement the Removed filter. See the [billing change map](billing_change_impact.md) for affected views, commands and existing-data behavior.

## Billing acceptance · November 27

The invoice detail view calls `web/billing/presentation.py::confirmed_receipts` for the visible receipt table. `templates/billing/invoice_charges.html` supplies the payment or sandbox-credit label on invoice and checkout. See the [billing change map](billing_change_impact.md) and [three-session browser coverage](billing_acceptance_20261127.md).

## Monthly upgrade and renewal

`billing/migrations/0030_initial_manual_receipt_terms.py` recovers missing purchase terms on documented legacy first payments. `billing/test_legacy_upgrade_terms.py` covers conflicting payment evidence and an original one-seat receipt followed by a two-seat allowance.

See [monthly upgrade invoice](billing_change_impact.md#monthly-upgrade-invoice) for calculation inputs, payment gates, displayed line items and boundary behavior. The customer and owner layouts share the invoice breakdown. Migration `0029_invoice_upgrade_terms` is additive for invoice data and changes the uniqueness rule for withdrawn charges. `operations/entry_access.py` and `billing/account_choices.py` enforce the effective account count while a prepaid change awaits the next tick.

## Broker registration confirmation

The form in `account_register_fields.html` serves two entry points, the Accounts dialog and the standalone Add account page. The registration key originates in `portal/forms.py`. A changed submission with an existing key is classified in `trading/services.py`, passed through `accounts/views.py` and handled by `portal/views.py`. The owner-scoped receipt is a GET in `portal/urls.py` and `portal/views.py`. It reads the existing account and enrollment independently of billing. `account_setup.js` handles ambiguous replies and refreshes the directory. Four templates load that script (workspace, account register, account connection and setup status). The receipt only reads existing rows. It starts no jobs. Tunnel exception presentation lives in `config/local_tunnel.py`. Regressions are in `portal/test_local_tunnel.py` and `portal/test_browser.py`.

## USDT checkout

Package descriptions live on `PackageVersion` and the trial and Enterprise descriptions on `BillingPolicy` (migration 0028). Monthly creation goes through `portal/forms.py` and `billing/views.py`; published edits and trial/profit forms use `billing/portal.py` and `billing/commercial.py`. The shared Quill setup is in `portal/static/portal/policy_editor.js`. The three catalogue screens use `billing/card_copy.html` with the rich-text allowlist in `billing/rich_text.py`. See [copy for every package](packages.md#card-copy-to-paste).

`web/portal/static/portal/number-fields.css` controls native number-field appearance across public pages, the panel and Django maintenance through `portal/motion_assets.html`. Numeric constraints still come from the individual forms. Browser coverage is in `BillingBrowserTests.test_number_fields_keep_native_entry_without_visible_steppers`.

Package editing uses Django's model choice field in `web/billing/portal.py` and the shared Select2 single-choice interaction in `web/portal/static/portal/panel.js`. The panel base template versions the script. When changing picker interactions, test both clicking the widget and clicking its label in `BillingBrowserTests.test_package_editor_pricing_model_opens_one_picker`.

The two owner lists on the Customer access page share the Select2 initializer in `portal/static/portal/panel.js`. The picker route and submitted customer ID validation are in `billing/customer_access_views.py`; `billing/templates/billing/customer_access.html` and `billing/static/billing/customer-access.css` control the layout. `billing/static/billing/billing.js` refreshes the edited list and sandbox controls. Memberships still use `customer_access.set_membership`. This UI change has no migration or background-job consumer.

The [pilot runbook](billing_customer_access_pilot.md) maps owner membership, signed email eligibility, expiry and simulated settlement to `web/billing/customer_access.py`. The customer and owner views call these rules. The NOWPayments adapter retains its existing signature and receipt checks. Trade registration, account operations and per-entry permission checks consult the one-account fallback. Run `billing.test_customer_access_pilot` when changing any consumer.

`web/billing/test_nowpayments.py::CryptoTests.test_signed_notification_refetches_and_settles` checks the IPN handler, verified settlement, subscription entitlement and rendered customer checkout together, including repeat delivery. External sandbox results are in the [handoff](current_project_handoff.md).

`web/scripts/audit_change_impact.py` reads the production source trees and reports direct calls and file counts for named rules. It runs without Django, broker credentials or the database.

The [trading and billing audit](trading_billing_audit_20261126.md) maps five change types to their consumers. Manual quotes use `billing/payment_models.py`, `payments.py`, `payment_views.py` and migration 0026. Broker close attribution is shared by `demo/native_broker.py`, `management_execution.py` and `workflow_execution.py`.

Use the [billing change impact map](billing_change_impact.md) to trace a billing change from issue and cancellation through account entry checks, payment channels, notifications and panel screens. Migration 0025 closes untouched future renewals where cancellation preceded the next period.

`web/billing/migrations/0024_invoice_pricing_terms.py` preserves invoice pricing evidence. `web/billing/services.py` and `transitions.py` record the issued package version and quantity. `templates/billing/invoice_charges.html` renders the same calculation on the statement and checkout. The panel identity comes from `web/accounts/models.py`; the self-service name editor lives in the portal profile.

`web/billing/nowpayments.py` validates configured networks and requests the provider minimum. `web/billing/crypto.py` reserves the invoice and matches the receipt network. `web/billing/migrations/0023_checkout_pay_currency.py` stores the selected network. `web/billing/templates/billing/crypto.html` presents network selection and manual payment instructions.

## Trades & reports navigation

`web/portal/templates/portal/report_tabs.html` shares the report links across accounting, target outcomes and signal outcomes. Its layout is in `web/portal/static/portal/panel_review.css`. Desktop and phone test screenshots are under `data/product_platform/browser/report-filters/report-navigation-*.png`.

## Checkbox captions

`web/portal/static/portal/checkboxes.css` aligns captions and hanging indents for wrapped checkbox labels. `web/portal/templates/portal/form.html` uses that same label structure for generated panel forms. `checkbox_alignment_issues` in `web/portal/test_browser.py` measures visible caption text in the browser.

## Lot-table button sizing

`web/portal/static/portal/page_layouts.css` reserves the width of the full Remove label. `web/portal/static/portal/panel.css` allows multiword panel actions to wrap at word boundaries. `web/portal/test_browser.py` checks rendered label bounds and captures the desktop and mobile lot-table rows. The worker account column in `web/portal/static/portal/operations.css` also reserves space for its controls link.

## Checkbox styling

The website, panel and maintenance admin load `portal/checkboxes.css` through `portal/motion_assets.html`. The stylesheet also aligns Django-generated billing checkbox labels. The existing homepage and trial switch templates continue to draw their own tracks.

## Local panel design audit

- `web/billing/templates/billing/notice.html` groups the payment action, account guidance, amount and deadline in the shared subscription banner.
- `web/portal/static/portal/panel_review.css` sets responsive banner layout, focused task widths and confirmation action placement.
- `web/portal/test_browser.py` generates the role-based screenshot index and tests billing and destructive controls. `web/portal/test_mfa_recovery_browser.py` captures backup-code entry after a successful first login step.

## Exness partner onboarding guide

- `web/billing/policy_defaults/exness-partner.html` supplies the initial guide, referral link and partner code.
- `web/billing/website_policies.py` publishes the owner-edited guide and reads its first paragraph for signup and package pages.
- `web/billing/templates/billing/partner_notice.html` and `web/portal/static/portal/partner_notice.css` provide the shared notice.

## November 24 — public website redesign files

- `web/portal/templates/portal/public_base.html`: shared public navigation, theme and Gunmetal footer for marketing and account-access pages. `portal/auth_shell.html` extends it with responsive forms styled by `portal/auth.css`.
- `web/portal/templates/portal/home.html`: homepage (hero with background-image slot and illustrative signal flow, how it works, packages, controls, statuses, FAQ).
- `web/portal/templates/portal/public_cta.html`: closing call to action shared by `/` and `/pricing/`.
- `web/billing/templates/billing/pricing.html`: public package cards, profit-share calculator and billing FAQ.
- `web/billing/templates/billing/public_packages.html`: catalogue-driven trial, monthly, profit-share and Enterprise cards for the public pages only.
- `web/billing/public_offers.py`: turns published packages and trial policy into card prices, account allowances and fee examples; checks whether the homepage hero image exists.
- `web/billing/catalogue.py`: `public_context(request)` merges that data into the existing public context.
- `web/portal/static/portal/public/`: `site.css`, `site.js`, `theme-init.js`, `favicon.svg` from the Claude Design export plus small integration additions; `hero.jpg` goes here.
- `web/billing/test_public_pages.py`: catalogue terms, trial limits, empty catalogue, signed-in header, direct card selection, fee calculator and theme tests.
- `docs/signaldesk/`: original Claude Design export, kept as the design reference.

November 18 — [TP1 closure race repair](product_tp1_closure_race_20261118.md): management_execution.py defines verified-closure preflight rejection; entry_stop_recovery.py checks exact closing history; native_broker.py safely retires unsent management intent; signals/workflow.py recognizes standalone Now on explicit calls; protection_drift.py and engine.py observe verified manual SL tightening without sending. Tests: test_p2_entry_stop_recovery.py, test_p2_entry_linking.py, test_p2_open_recovery.py.

November 18 — [Closed-trade SL instruction repair](product_closed_entry_stop_link_20261118.md): workflow_binding.py retains verified complete-pair closure separately from open targets; workflow_execution.py resolves and reports a closed latest idea without sending; entry_dependencies.py accepts that closure proof; activity_copy.py explains no update needed. Tests extended in test_p2_explicit_entry_stop.py and portal/test_activity_copy.py.

November 17 — `src/trading_app/p2/demo/entry_stop_recovery.py` defines the approved crossed-entry exit decision, final quote guard and unsent preflight evidence; shared management execution/retry/workflow and account-message reporting call it. `tests/test_p2_entry_stop_recovery.py` covers fake demo/live execution and failure cases. Details: [repair report](product_entry_stop_fallback_20261117.md).

November 17 — MT5 update recovery: `web/operations/trading_terminal_probe.py` now routes managed cold starts through the journal-aware handover wait; `account_supervisor.py` retries startup exits through read-only reconciliation; `account_messages.py` explains them. `tests/test_p2_account_terminal_startup.py` exercises the combined startup path, `tests/test_p2_account_controller.py` verifies skipped backlogs, and `web/operations/test_account_supervisor.py` covers paced retry and safety gates. [Results and commands](product_mt5_update_recovery_20261117.md).

November 17 — Supersedes the PC-restart instruction: owner panel now provides Operations → Reload trading services with scoped Windows task/Python-tree checks, confirmation and inline feedback. Account recovery is a prominent red alert; progress/listening have distinct states. 25 isolated tests and the harmless Windows task reload/preservation test passed. No operational trading reload, orders, risk or ML changes; owner executes next. [Panel steps and results](product_panel_service_reload_20261117.md). No new environment variables.

New host_reload.py and product_host_reload.ps1 provide scoped owner service reload; host_reload.js supplies confirmation/progress; verify_host_reload_windows.py/.ps1 test a dummy Windows task. account_controls.html/account_setup.js/account_workspace.css render prominent account alerts. Unit and browser tests cover both flows.

November 17 — Recovery warnings now explain stopped trading, the Resume trading action and conditional success. Resume acknowledgement survives the immediate status poll. 15 isolated tests passed, plus the expanded progress/failure browser regression. No trading reload/resume, orders, risk or ML changes. Owner steps and tests: [recovery UI repair](product_recovery_message_ui_20261117.md). No new environment variables.

Changed: operations/account_messages.py and account_activity.py provide recovery copy/actions; portal/static/portal/account_setup.js preserves resume feedback; matching unit/browser tests cover state transitions and responsive roles.

## November 16 — zero-margin and recovery repair (existing 8.6c / 8.6e–f / 8.8c)

- `src/trading_app/p2/demo/account_funds.py`: finite positive equity / nonnegative free-margin gates for new entries; signed observations remain available for monitoring/reconciliation.
- `native_groups.py`, `group_reservations.py`: accept verified zero required margin, retain stop-risk reservation and all identity/funding checks.
- `native_checks.py`, `native_broker.py`, `engine.py`, `equity_sizing.py`: observe signed account funds and reject unfunded new entries explicitly.
- `web/operations/account_supervisor.py`: paced retry after read-only timeouts and temporary postchecks; bounded recovery diagnostics without secrets.
- `web/portal/activity_copy.py`: readable funding rejection reasons.
- `tests/test_p2_zero_margin_recovery.py`, `web/operations/test_account_supervisor.py`, `web/portal/test_activity_copy.py`: injected demo/live orders, recovery/peer isolation and presentation checks.
- [Repair report and commands](product_zero_margin_recovery_20261116.md): evidence, limitations and no-real-order testing.

## November 16 — billing navigation/access files

- `web/billing/presentation.py`: read-only subscription notice, currency-separated outstanding totals and invoice states; confirmed manual/provider aggregates avoid multiplied joins.
- `web/billing/portal.py`, `templates/billing/{summary,notice,invoice,customer,day}.html`, `static/billing/billing.css`: role-scoped bill pages, customer notices, responsive payment navigation and server filters.
- `web/billing/commercial.py::request_renewal_invoice` and `management/commands/product_billing.py`: idempotent missing monthly bill fallback shared by screen/owner CLI.
- `web/portal/navigation.py`, header/sidebar templates, panel styles and URL: persistent customer Pay now and Subscription navigation.
- `web/operations/account_access_status.py`: role-appropriate direct invoice links on overdue account cards.
- `web/billing/test_billing_navigation.py`, `test_customer_access_cycle.py`, commercial/crypto browser tests: privacy, receipt accounting, renewal fallback, customer-wide authorization and payment restoration.
- `docs/product_billing_access_plan_20261116.md`, `docs/product_billing_access_completion_20261116.md`: bounded plan and final evidence; responsive screenshots stay in ignored `data/product_platform/browser/billing-access-20261116/`.

## November 16 — account expiry and payment notices (existing 8.2b–c / 8.4f / 8.6e–f / 8.8c)

Account cards now distinguish expired app permission, expired trial/subscription, overdue payment, payment review and inactive customer access, with readable UTC deadlines and role-appropriate actions. Explicit **Renew permission & resume** preserves the exact approved risk policy and queues reconciliation; it cannot renew revoked permission or bypass billing. Existing automatic-renewal opt-ins remain unchanged (both saved broker presets currently have renewal off). No operational account activation, orders, payment mutation, worker restart, risk or ML changes.

128 final combined isolated tests passed (earlier focused follow-ups overlap), including Chromium owner/customer Demo/Real at desktop/tablet/mobile sizes and inline recovery-error feedback. [Implementation, verification, UI steps, commands and remaining categories](product_account_expiry_ui_20261116.md). Actual demo permission recovery/trial restoration remain explicit operator actions, not claimed complete by UI tests. No migration or new environment variables.

Files: `web/operations/account_access_status.py` translates authoritative billing/approval state; `account_activity.py` combines it with worker observations; `approval_renewal.py`/`runtime_controls.py` handle explicit same-policy renewal. Portal views, account controls/cards, account setup JS and workspace CSS render/poll notices. `test_account_access_status.py` covers access states/isolation; existing configuration/browser tests cover renewal and responsive navigation.

## November 15 - crypto provider portability (existing 8.4b-d/g, 8.8a,c)

NOWPayments remains selected; Cryptomus is a future candidate awaiting confirmation; Whop is deferred. Shared crypto checkout/settlement now uses provider adapters. Existing checkouts retain their provider/environment, external IDs are scoped by both, old receipts keep working after new-checkout routing changes, and cross-provider callbacks are rejected. Only NOWPayments is implemented. Optional new `WEB_CRYPTO_PROVIDER=nowpayments` is documented in `web/.env.example`; no actual `.env` change required.

Full isolated billing suite: 135 passed; final 7 focused provider/backfill tests passed (overlap). Django checks clean. Billing migration 0016 applied after a 104-table database backup. Trading processes, risk settings and ML unchanged; no external payment was sent. [Implementation, tests, commands and remaining categories](product_crypto_provider_portability_20261115.md). Local provider-separation code is complete; provider credentials/domain and external acceptance remain. Cryptomus implementation is not claimed complete.

New `web/billing/crypto.py` owns common billing orchestration; `payment_providers.py` defines the adapter contract/registry; `nowpayments.py` implements API/signature translation. Migration 0016 preserves provider/environment references; `test_payment_providers.py` proves isolation and migration backfill.

## November 14 — NOWPayments and local billing completion

Owner priority: **NOWPayments now; Whop/cards deferred**. Existing phases 8.3b–g / 8.4b–d,f,g / 8.5d–e / 8.2b–c / 8.8a,c. Implemented crypto checkout and independently verified callbacks, duplicate/timeout handling, daily billing catch-up, statement corrections, refund evidence, package changes/lifetime rejoining, billing scheduler and email controls, and explicit paid-account activation. Trading processes, risk settings and ML unchanged. See [implementation, screens, commands and configuration](product_nowpayments_billing_20261114.md).

Final isolated regression: **211 tests passed in 116.653 seconds**, including PostgreSQL concurrency and Chromium desktop/tablet/mobile flows. Django checks and migration consistency passed. Billing migrations 0011-0015 were applied after a database backup. The separate windowless Windows task `SignalDesk-Product-Billing` is installed/enabled and verified with LastTaskResult 0; no orders, payment transfers or emails were sent in actual acceptance. External NOWPayments testing is blocked by missing merchant keys and public HTTPS origin; Whop is deferred. This entry supersedes older billing “planning only” or “Whop first” statuses below, not historical test evidence.

New billing modules: `nowpayments.py`/`gateway_models.py`/`crypto_views.py` (receipt adapter and screens); `jobs.py`/`scheduler.py`/`notifications.py` (independent automation); `transitions.py`/`adjustments.py`/`activation.py`/`operations_views.py` (scoped audited workflows); migrations 0011–0015; `product_billing_task.ps1` and windowless `product_billing_hidden.py`; focused service/concurrency/browser tests.

## November 14 — billing extension files

- `web/billing/commercial.py`: audited plan selection, signup fulfillment, policy/package publication, scheduled customer rates, receipts/partial voids/cancellation and evidence-backed day calculation. No broker sends or process control.
- `web/billing/models.py`, migrations `0007`–`0010`: invoice kinds, daily evidence, manual receipt provenance/voids, signup choice and future rate changes. Existing subscription/calendar service is extended, not replaced.
- `web/billing/forms.py`, `portal.py`, `templates/billing/`, `static/billing/`: scoped owner/customer billing screens, inline feedback and responsive tables/forms.
- `web/billing/management/commands/product_billing.py`: owner command equivalents using the same service functions as screens.
- `web/billing/test_commercial.py`, `test_commercial_browser.py`: accounting/access/privacy assertions and real Chromium journeys using synthetic records.
- `web/accounts/identity.py`, portal signup/navigation/templates: selected trial/package fulfillment after email verification.
- `web/operations/entry_access.py`, `runtime_controls.py`: one active trial slot with owner locking; preserve root management recovery when billing expires. Risk formulas/ML untouched.
- `docs/product_billing_core_20261114.md`: verified results, operating steps, limitations and remaining work; `docs/product_billing_profit_sharing_plan.md`: existing phase IDs and explicit component status.

## November 13 — billing requirements approved for planning, not implemented

`docs/product_billing_profit_sharing_plan.md`: confirmed trial/monthly/profit-sharing/manual-payment rules, existing-phase implementation order, UI navigation, reconciliation safeguards and acceptance cases. Planning document only; runtime files unchanged.

## November 13 — activation recovery mode and first-start handling

- `src/trading_app/p2/demo/run_control.py`: shared account-mode recovery and guarded first initialization with manual exposure.
- `tests/test_p2_account_runtime.py`, `tests/test_p2_account_modes.py`: launcher recovery in demo/real modes, manual positions/pending orders, missing history and permissions.
- `web/portal/views.py`, `web/portal/recovery_feedback.py`: human-readable activation failures.
- `web/portal/test_recovery_feedback.py`, `web/portal/test_browser.py`: isolated demo/real error, retry and screen tests.
- `docs/product_real_activation_recovery_20261113.md`: root cause, evidence, commands and remaining scope.

## November 13 — account verification feedback and action visibility

- `web/portal/templates/portal/account_steps.html`, `web/portal/views.py`: distinguish recorded successful verification from unsuccessful retry feedback, including non-JavaScript responses.
- `web/portal/templates/portal/account_controls.html`, `web/portal/static/portal/account_workspace.css`, `web/portal/static/portal/account_setup.js`: keep Resume hidden/disabled before activation and synchronize controls after responses/polling. Account templates carry refreshed asset versions.
- `web/operations/test_enrollment.py`, `web/portal/test_browser.py`: demo/real, customer/owner, preserved cooldown, no activation, responsive and recovery regressions.
- `docs/product_verification_feedback_20261113.md`: results, scope and exact test commands.

## November 12 — conditional-sizing verification

- `web/scripts/check_channel_sizing_evidence.py`: read-only demo evidence check; includes broker balance/equity and sizing previews using the account-specific lot overrides. Never sends orders.
- `docs/product_channel_sizing_check_20261112.md`: automated test results, exact-equity examples, deployed gateway flag verification, recovery evidence and remaining actual-fill limitation.

## Customer verification repair — November 12

- web/accounts/verification.py: verification summaries and serialized owner send/resend; no activation or trading permissions.
- web/accounts/identity.py: verification/reset send evidence without tokens or passwords in audit records.
- web/accounts/backends.py, web_login.py, views.py: explain a pending signup only after the correct password.
- web/accounts/management/commands/product_customer_verification.py: owner command equivalent to status/send controls.
- web/portal/customer_verification.py: owner/MFA/CSRF-protected POST, JSON feedback and non-JavaScript fallback.
- web/portal/templates/portal/customer_verification.html and customers_table.html: customer verification state and action.
- web/portal/static/portal/customer_verification.js and .css: async feedback and responsive customer cards.
- web/accounts/test_verification_controls.py: authorization, delivery failure, status, cooldown and concurrent send checks.
- web/portal/test_customer_verification_browser.py: isolated signup, resend, verification and MFA browser flow.
- docs/product_customer_verification_20261112.md: repair results, limits and UI instructions.

## Conditional channel sizing — November 12

- `src/trading_app/p2/demo/channel_sizing.py`: reviewed size request extraction, account-local open-loss and last-three-closed-position evidence, deterministic multiplier decision. Includes manual exposure, excludes unfinished partial closes; submits no orders.
- `equity_sizing.py`, `engine.py`, `provisional.py`, `context_entry.py`, `native_broker.py`, `account_adapter.py`, `account_runtime.py` in that directory: frozen account-bound sizing across both allocations/retries, account option transport and unchanged native guards. Pair preparation now validates against the actual account's tier overrides too.
- `web/trading/models.py`, migration `0008_tradingaccount_channel_lot_increases.py`, `lot_rules.py`: default-off database field and confirmed/revision-protected settings service.
- `web/operations/runtime_lease.py`: authenticated per-account option. `management/commands/product_account_lots.py`: owner CLI using the same settings service, no orders.
- `web/portal/templates/portal/account_lots.html`, `views.py`, `static/portal/account_lots.js`, `static/portal/page_layouts.css`: checkbox/help, reset behavior, usable full-width sizing editor and mobile/tablet field cards.
- `tests/test_p2_channel_sizing.py`, `tests/test_p2_account_runtime.py`, `web/trading/test_account_lifecycle.py`, `web/operations/test_credential_rollover.py`, `web/portal/test_browser.py`: sizing thresholds/history, full controller sequences, pending fill, fake demo/real adapter, lease isolation, setting confirmation and responsive browser regression.
- `web/scripts/check_channel_sizing_evidence.py`: read-only existing-demo-terminal evidence diagnostic; protected identity verification, no account/worker changes and no sends. Actual eligibility checked on three accounts. Screenshots stay ignored in `data/product_platform/browser/channel-sizing`.

November 12 audit/capacity follow-through — `src/trading_app/p2/signals/evidence_audit.py` distinguishes both exact targets already fully closed before details from an unconfirmed amendment, and renders UTC under its UTC heading. `tests/test_p2_message_evidence_audit.py` validates both-leg proof, wrong/partial/malformed/late evidence rejection and timestamp rendering. [Evidence report](product_audit_capacity_followthrough_20261112.md) records 85 tests, three private report browser checks and the bounded three-terminal measurement. Private files stay under ignored data/product_platform/acceptance; no runtime trading/risk/ML change.

November 12 journal follow-through — `web/operations/terminal_update_recovery.py` reads bounded today/yesterday journal tails and validates chronological evidence without crashing on malformed timestamps. `web/operations/test_terminal_update_recovery.py` covers midnight/stale/invalid/successful-login cases. `tests/test_p2_account_terminal_startup.py` integrates the real reader with mocked cold preparation in demo/live modes and verifies no repeat restart or order call. [Acceptance report](product_midnight_recovery_followthrough_20261112.md); private frozen messages and broker proof stay ignored under data/product_platform/acceptance. No ML or policy edits.

November 12 recovery follow-through — `web/operations/terminal_activation.py` now preserves the outer subprocess timeout as the existing retryable terminal-probe code. `web/operations/test_account_auto_recovery.py` covers the approved wrapper, private-error sanitization and unrelated OS failure. [Full acceptance record](product_automatic_terminal_recovery_20261112.md) distinguishes the new bug fix from the original 8.6e–f recovery tests. Private per-account interruption traces, independent broker-history captures and message audits remain ignored under `data/product_platform/acceptance/`; no risk or ML files changed.

November 12 file map — [Fleet/update-recovery result](product_fleet_update_recovery_20261112.md): `web/operations/terminal_update_recovery.py` recognizes a proved abandoned updater restart and permits one scoped recovery; `trading_terminal_probe.py` applies it under the existing lock/identity checks. `account_supervisor.py` distinguishes retryable setup timeouts; `fleet.py`/`fleet_probe.py` and `web/reporting/mt5_source.py`/`management/commands/product_report_collect.py` bind managed reads to portable mode. `terminal_resources.py` and its portal template disclose sampling limits; `account_messages.py` provides readable new states. Associated queue, recovery, reporting and browser tests cover these changes. Private broker/channel evidence remains ignored under `data/product_platform/acceptance/`.

November 12, 01:05 Dhaka — **8.6c.3c / 8.6e–f / 8.8c: stale later-detail preview fixed, tested and loaded.** [Full results, commands and exact remaining work](product_normal_channel_20261112.md). 122 checks passed, including simulated real-account mode. Actual retained channel evidence: two OPEN groups per account (12 allocations total), six confirmed SL-to-entry updates; one customer margin rejection retained, one IC Markets stale-preview defect repaired. All three workers Listening after sequential reload; six positions/protection, risk/lot rules and native entry-attempt keys unchanged. 8.5e report refresh still leaves 21 older Exness rows/four pairs evidence-limited. 8.6g observation completed 60/60 samples with three terminals; no large-fleet capacity claim. No new .env variables or migrations; ML untouched. **Local left:** 8.8c natural follow-through, 2.1–2.2 historical evidence limits, 8.5e missing proof, 8.6g representative capacity. **Live server:** 8.7c–f / 8.8d–e. **Payment + email:** 8.4d/g / 8.3g after host/domain. Existing phases only; older dated notes below are historical.

November 12 — `web/portal/activity_copy.py` supplies safe display-only labels/guidance; signal/incident/controller-evidence templates retain owner diagnostics separately. `web/operations/trading_terminal_probe.py` identifies held terminal locks; `account_supervisor.py` retries read-only recovery; `terminal_activation.py` validates no-order evidence and retains bounded diagnostic metadata. `portal/test_activity_copy.py`, `operations/test_terminal_activation.py` and extended browser/supervisor/startup tests verify these paths. [Full report](product_activity_recovery_20261112.md).

November 12 — **Account-card recovery (8.2 / 8.6e–f / 8.8c):** `operations/automation.py` authorizes Resume; `runtime_controls.py` records idempotent requests; `account_supervisor.py` waits for old-worker exit and reconciles before replacement; `managed_host.py` advertises support. `portal/account_controls.html`, `account_setup.js` and `views.py` provide same-page customer-safe progress. `product_account_automation` exposes the operator equivalent. Supervisor/runtime/browser regressions verify isolation, recovery and command-page denial. [Detailed results and file purpose](product_account_resume_20261112.md).

November 12 — **Startup recovery and readable account status:** `web/operations/enrollment_probe.py` bounds exact-config update handoff; `account_supervisor.py` requeues only verified transient startup/connection failures; `account_messages.py` and `account_activity.py` provide readable current-state feedback. Account workspace CSS/JS wrap and render the message; account runtime template explains retries. New `test_startup_handoff.py`, `test_account_messages.py`, supervisor and browser regressions verify delays, stops, no duplicate launches and responsive cards. [Report](product_startup_recovery_20261112.md).

November 11 — **Recovery feedback/navigation repair.** `web/portal/recovery_feedback.py` maps service outcomes to readable owner feedback; `static/portal/account_recovery.js` submits recovery in place with progress/errors; `views.py` distinguishes failed recovery from success; account configuration/runtime templates add recovery navigation. `test_recovery_feedback.py` and `test_browser.py` cover authorization, feedback and responsive navigation. [Evidence and handoff](product_recovery_ui_20261111.md).

November 11, 02:56 Dhaka — **Historical audit and loaded management/reporting repairs.** [Findings, actual broker results, tests and remaining evidence limits](product_historical_audit_20261111.md). Reviewed 1,643 legacy messages/2,322 revisions on nine dates plus three-account publisher/delivery evidence. Missing entry proof no longer prevents authorized existing-position management. Actual owner demo test: 4 expected = 4 actual entries, zero duplicates; all closed (Exness +$0.15, IC -$0.10); unfavorable-price SL-to-entry correctly blocked without stopping subsequent closes. All three workers Listening, customer positions/protection preserved, risk/lot rules unchanged. 216 runtime regressions, 8 focused management checks, 11 audit checks, 190 reporting/lifecycle/browser checks and 32 follow-up checks passed (overlapping). 183 test-deal rows identified; 13 verified partial pairs corrected; 21 older unknown-origin rows and four older pairs remain evidence-limited. Fifteen-minute observation: 60/60 samples, three terminals, peak 301 MiB terminal RSS; no large-fleet capacity claim. Migration reporting.0010 applied; no new .env variables; ML untouched. Existing phases 2.1–2.2 / 8.5e / 8.6c,e,f,g / 8.8c; no new phases. Earlier snapshots below are historical.

Historical-audit repair files:
- `src/trading_app/p2/demo/controller.py`, `account_controller.py`, `account_session.py`, `native_broker.py`: separate entry proof from active authorized management; retain account/session guards.
- `management_execution.py`, `workflow_execution.py`, `provisional.py`: apply management authorization to existing-position actions, including later details and runner protection.
- `src/trading_app/p2/signals/evidence_audit.py` / `services/p2_message_evidence_audit.py`: UTC-normalized frozen legacy/product audits with exact account/revision delivery evidence and deletion notes.
- `web/reporting/attribution.py`, `outcomes.py`, `models.py`, `migrations/0010_demo_test_provenance.py`: signed test provenance and explicit unsent-target partial summaries without rewriting broker facts.
- `web/reporting/views.py`, `outcome_views.py`, `web/portal/templates/portal/reports.html`: Demo test origin and Partial outcome filters/exports.
- `web/trading/account_removal.py`: remove the new provenance rows during existing authorized account deletion.
- `tests/test_p2_management_without_entry_proof.py`, `tests/test_p2_message_evidence_audit.py`, `web/reporting/test_outcomes.py`, `test_test_provenance.py`, `web/portal/test_outcomes_browser.py`: authorization, chronology, attribution, report and responsive browser regression tests.
- `web/scripts/demo_pair_acceptance.py`: bounded isolated demo sequence now also withholds test entry proof before TP1/TP2 management.
- `docs/product_historical_audit_20261111.md`: audit findings, actual test results, limitations, commands and unchanged phase mapping.

November 11, 02:11:35 Dhaka — **8.6e–f / 8.8c actual network-outage acceptance verified.** [Results, limitations and commands](product_network_outage_20261111.md). Real per-terminal four-minute Windows Firewall blocks: Exness 242.3 seconds observed offline, original pending tickets retained after automatic recovery, subsequent pair and exact cancellations passed. Independent history across both attempts: 6 expected = 6 actual pending orders, zero duplicates/fills. IC Markets 242.2 seconds observed offline; installed worker recovered automatically without restart commands; read-only follow-up confirmed zero new attempts/deals and unchanged flat exposure. Initial test-monitor failures are documented; persistent IPC observation and stable post-recovery quote checks were repaired. 18 focused tests passed. All three workers Listening; customer positions/protection and process preserved; risk/lot rules and ML unchanged; all temporary firewall rules/tasks removed. No new environment variables or migrations. Historical audit and sustained capacity remain; no new phases.

Network acceptance files:
- `web/scripts/demo_network_block.ps1`: single-program four-minute firewall block, independent timed/startup cleanup and scoped removal.
- `web/scripts/demo_network_outage.py`: persistent read-only connection observer and minimum offline-evidence requirement.
- `web/scripts/demo_network_existing.py`: no-order test of an already-running owner demo worker, stable fresh-quote recovery and independent history check.
- `web/scripts/demo_pair_acceptance.py` / `demo_pending_reply_acceptance.py`: opt-in actual-network scenario with exact pending-ticket and subsequent-signal verification.
- `tests/test_demo_network_outage.py`: disconnect continuity, unchanged exposure and stable recovery predicates.
- `docs/product_network_outage_20261111.md`: actual results, initial failures, final verification, commands and remaining work.

November 11 — `web/scripts/demo_partial_acceptance.py` tests a real demo manual reduction, durable duplicate-request rejection, worker restart preserving remainder, wrong-target closes and a subsequent pair. `demo_pair_acceptance.py` exposes its single-broker opt-in mode. `demo_history_check.py` handles several closing deals without assuming one aggregate close timestamp. `tests/test_demo_manual_reduction.py` and `test_demo_history_check.py` verify remainder integrity and partial-history audit predicates. Results/commands: `docs/product_icmarkets_partial_reduction_20261111.md`. Runtime risk/lot/ML code unchanged.

November 11 — lost pending response recovery (8.6e–f / 8.8c):
- `src/trading_app/p2/demo/lost_pending.py`: uniquely correlates the saved pending contract with current/history orders; never resends.
- `native_broker.py`, `engine.py`: persist pending send proof and reconcile accepted/terminal results; settle fill/expiry/cancellation races without false halts.
- `tests/test_p2_lost_pending.py`, `tests/test_p2_product_lost_pending.py`: native and full product recovery, targeting, restart, demo/real identity regressions.
- `web/scripts/demo_pending_reply_acceptance.py`, `demo_response_fault_worker.py`, `demo_pair_acceptance.py`: isolated opt-in demo reply suppression and exact-ticket restart/consecutive-pair acceptance.
- `web/scripts/demo_history_check.py`, `tests/test_demo_history_check.py`, `tests/test_demo_pending_acceptance.py`: independent broker-history duplicate/fill audit and acceptance validation.
- `docs/product_pending_response_recovery_20261111.md`: results, limitations, operator commands and remaining work.

November 11 recovery continuation:
- `src/trading_app/p2/demo/lost_entry.py`: exact, read-only market-entry correlation after a lost native reply.
- `src/trading_app/p2/demo/native_broker.py`: persists the contract before sending, reconciles lost responses without resend.
- `web/scripts/demo_response_fault_worker.py`: isolated demo-only reply/read loss; never used by normal workers.
- `web/scripts/demo_pair_acceptance.py`: three-minute read-outage and complete lost-reply coverage scenarios.
- `web/scripts/demo_history_check.py`: independent broker-history order/deal count and cost audit.
- `tests/test_p2_lost_entry.py`, `tests/test_p2_product_failure_sequences.py`, `web/operations/test_account_supervisor.py`, `tests/test_demo_history_check.py`: recovery, long-outage and duplicate-proof regression cases.
- `docs/product_lost_response_recovery_20261110.md`: actual results, costs, commands and limits.

Final check November 10, 23:44:31 Dhaka: all three demo workers are Listening for signals with the tested fixes loaded; publisher alive. Broker check at 23:43 showed all accounts flat with zero pending orders. Risk-policy hashes and per-account lot overrides/revisions match the pre-test snapshot. Entry-attempt counts stayed 24 Exness, 16 IC Markets, 32 customer: no duplicate entries. No new environment variables or migrations. ML unchanged.

November 10 partial-reduction repair: `src/trading_app/p2/demo/partial_reduction.py` validates a history-proven remainder and final broker-TP completion. Native evidence, workflow binding, management retries/execution and group reservations consume it without changing the original request. `tests/test_p2_partial_manual.py` exercises the complete demo/simulated-real sequence. `web/scripts/demo_manual_reduction.py` is an explicit demo-only, one-send external partial-close acceptance helper; `tests/test_demo_manual_reduction.py` validates broker-sized remainders. Reporting outcomes/views/tests recognize a verified partial/open allocation. Details: [repair and actual results](product_partial_manual_reduction_20261110.md). No ML files changed.

November 10 — broker-disconnect recovery and actual entry-stop acceptance:
- `src/trading_app/p2/demo/product_source.py`: reject cached account identity when terminal disconnected.
- `src/trading_app/p2/demo/account_runtime.py`: sustained broker-read failure releases the session for read-only host recovery.
- `web/operations/account_supervisor.py`: paced retry for known terminal/IPC/account-info failures; unchanged identity, authorization and uncertain-effect gates.
- `web/operations/account_activity.py`: show Waiting for MT5 during broker recovery.
- `web/scripts/demo_pair_acceptance.py`: isolated terminal shutdown/reconnect and bounded entry-stop-only scenarios.
- `web/scripts/demo_pending_acceptance.py`: bounded market-pair evidence and exact-reference cleanup; optional BUY/SELL test direction.
- `tests/test_p2_account_runtime.py`, `tests/test_p2_account_adapter.py`, `tests/test_demo_pending_acceptance.py`, `web/operations/test_account_supervisor.py`, `web/operations/test_activity_clock.py`: runtime, recovery, status and acceptance regressions.
- `docs/product_broker_disconnect_entry_stop_20261110.md`: actual broker outcomes, costs, commands and remaining work.

## November 10 — extended recovery files

- `web/operations/account_supervisor.py`: paced read-only recovery for known gateway outages, separate from the bounded unknown-crash budget.
- `web/operations/account_activity.py`: honest gateway/MT5 waiting states instead of false listening readiness.
- `web/operations/test_account_supervisor.py`, `web/operations/test_activity_clock.py`: long outage, stop precedence, uncertain effects and account-status regressions.
- `web/scripts/demo_gateway_recovery.py`: exact-account/epoch/freshness and no-order acceptance evidence predicates.
- `web/scripts/demo_pair_acceptance.py`: explicit 90/180-second no-order isolated gateway acceptance option.
- `tests/test_demo_gateway_recovery.py`: invalid recovery proofs and forbidden order-test combinations.
- `tests/test_p2_product_failure_sequences.py`: full product lost-response, long read-outage and manual-close sequences in both simulated account modes.
- `docs/product_extended_recovery_20261110.md`: actual failed reproduction, repaired acceptance, limitations, commands and remaining phases.

## November 10 — cashflow and natural recovery files

- `src/trading_app/p2/demo/account_movements.py`: verified product balance cashflows and zero-net manual-history loss accounting.
- `src/trading_app/services/p2_account_worker_profile.py`: optional profiling that preserves worker failure exit codes for recovery.
- `web/operations/enrollment_probe.py`: one identity-checked retry after initial terminal IPC timeout.
- `web/operations/account_supervisor.py`: uses the correct profiling launcher; normal worker launch remains the same.
- `web/scripts/demo_natural_pending_acceptance.py`: bounded real-demo natural-fill, entry-stop observation, gateway outage and exact-target cleanup.
- `web/scripts/demo_pair_acceptance.py`: opt-in natural-pending orchestration and authenticated post-outage readiness check.
- `tests/test_p2_product_cashflow.py`: deposits/withdrawals and manual-close lifecycle with both simulated account modes.
- `tests/test_p2_product_pending_sequences.py`: stale versus fresh management after pending-fill restart in both modes.
- `tests/test_p2_worker_profile.py`, `tests/test_demo_natural_pending_acceptance.py`: failure exit status, actual-fill stop proof and cleanup invariants.
- `docs/product_cashflow_natural_acceptance_20261110.md`: actual outcomes, limitations, commands and remaining phases; private broker evidence stays ignored locally.

## November 10 — ordinal and replacement acceptance files

- `src/trading_app/p2/demo/ordinal_targets.py`: verified overlap/source-order ordinal binding; preserves skipped/closed/deleted reference barriers and exact replies.
- `tests/test_p2_ordinal_targets.py`: complete account-worker sequences, immutable deal chronology, both identity modes, partial closes, wrong replies, details, expiry and flat boundaries.
- `web/scripts/demo_pending_replacement_acceptance.py`: opt-in isolated two-broker pending replacement, old/new reply isolation and exact cancellation; no planned market entry.
- `tests/test_demo_pending_replacement_acceptance.py`: rejects wrong-target mutation and unexpected fills instead of reporting successful pending acceptance.
- `docs/product_ordinal_replacement_20261110.md`: results, controls, test commands and remaining work.

## November 10 — pending recovery and compound close files

- `tests/test_p2_compound_exit_sequence.py`: side SL then conditional close, exact entry-band/fill checks, expiry, wrong-target and TP1/break-even typo sequences.
- `tests/test_p2_test_deal_proof.py`: mixed canceled-pending/closed-market proof import and rejection of uncertain or conflicting evidence.
- `tests/test_p2_pending_native.py` and `test_p2_product_pending_sequences.py`: native expiry clock, definitive rejection and surviving-allocation cancellation through account-worker message processing.
- `docs/product_recovery_pending_acceptance_20261110.md`: actual broker outcomes, limitations, recovery steps, commands and remaining original phases.

## November 10 — pending/targeting and recovery files

- `src/trading_app/p2/demo/pending_replacement.py`: routes explicit pending replacement to one exact owned pending pair, preserves revision/target barriers and records outcomes.
- `tests/test_p2_pending_replacement.py`: cancellation/replacement, fill races, ambiguity, overlap and restart tests in injected demo/real modes.
- `tests/test_p2_price_target_sequences.py`: named-price management and compound/priced OPEN/EXTRA sequences, including wrong-target and rejected-amendment cases.
- `tests/test_p2_monitor_transient_recovery.py`: read-outage retry versus uncertain-send halt, preserving positions and skipping stale outage messages.
- `docs/product_pending_target_recovery_20261110.md`: implementation, test evidence, observed runtime blockers and panel/CLI recovery guidance.

## November 10 — broker reporting and loaded native recovery

- `web/reporting/execution_proof.py`: validates existing native open-history evidence separately from closed-history evidence; not execution authority.
- `web/reporting/history_clock.py`: approved UTC/server-clock conversion and bounded query windows; rejects ambiguous timestamps.
- `web/reporting/deal_clock.py`: verified separate timestamp corrections, immutable original deal evidence and effective report-time query.
- `web/reporting/migrations/0008_broker_history_clock.py`, `0009_broker_correction_rows.py`: clock provenance/corrections and distinct broker adjustment type.
- `web/reporting/test_history_clock.py`: capture/query bounds, DST, old-row preservation, rollback, corrected date filters/CSV and account configuration.
- Existing reporting collector/import/attribution/outcome/views/audit now use these paths. Existing native-proof and correction-row regression extended.
- `src/trading_app/p2/signals/evidence_audit.py`: offline audit no longer asserts a worker deployment state it cannot observe.
- `docs/product_reload_reporting_20261110.md`: loaded fix, actual account results, report recovery, retained audit, exact tests and remaining work.

November 10 / pending recovery continuation:
- `src/trading_app/p2/demo/native_broker.py`: lost cancellation responses reconcile exact broker evidence; no repeated REMOVE.
- `tests/test_p2_pending_native.py`: confirmed cancellation, uncertain response and racing fill outcomes.
- `tests/test_p2_product_pending_sequences.py`: full product receipt/session pending sequences including reconstructed sessions and lost response.
- `web/scripts/demo_pending_acceptance.py`: bounded isolated pending/cancel/recovery and conditional break-even broker acceptance.
- `web/scripts/demo_pair_acceptance.py`: opt-in --pending-sequence plumbing and terminal-state evidence.
- `web/scripts/demo_acceptance_probe.py`: optional exact exposure and executable quote inspection, retaining nonflat status.
- `tests/test_demo_pending_acceptance.py`, `tests/test_demo_acceptance_probe.py`, `web/operations/test_demo_pending_acceptance.py`: predicate, no-send and orchestration/cleanup verification.
- `docs/product_pending_acceptance_20261110.md`: tests, actual runtime/resource observations, commands and remaining evidence.

November 10 / shared trading integration:
- `src/trading_app/p2/demo/manual_exposure.py`: verified product-account manual coexistence and exposure accounting.
- `src/trading_app/p2/demo/provisional.py`: rejected explicit entries cannot alias parent trade targets.
- `src/trading_app/p2/demo/entry_dependencies.py`: standalone unresolved closes release only after broker-verified flatness/history.
- `web/worker_gateway/models.py`, `security.py`, `migrations/0004_requestbudget.py`: transaction-serialized per-scope request budgets.
- `web/operations/account_activity.py`: actual integer publisher route readiness.
- `web/scripts/demo_pair_acceptance.py`: isolated gateway and full two-broker signal sequence with recorded decisions.
- `web/scripts/demo_acceptance_probe.py`, `close_demo_acceptance_positions.py`: no implicit terminal startup; exact test-account cleanup scope.
- `tests/test_p2_product_fix_parity.py`: product receipt/controller/native replay of historical fix families and wrong-target cases.
- `tests/test_p2_demo_cleanup_scope.py`, `tests/test_demo_acceptance_probe.py`, `web/operations/test_demo_acceptance_isolation.py`, `test_activity_clock.py`, `web/worker_gateway/tests.py`: helper isolation, readiness and concurrent budget regression.
- `docs/product_integration_fixes_20261110.md`: actual successes/failures, cleanup, limitations, unchanged settings and commands.

November 10 / 8.6g timed observation:
- `web/operations/resource_observation.py`: bounded persisted windows, per-slot idempotence/locks, probe retry and coverage summaries.
- `web/operations/models.py` / `migrations/0026_terminalresourcesample_observation_slot_and_more.py`: observation records and nullable links to OS samples.
- `web/operations/management/commands/product_resource_observation.py`: matching start/tick/status/stop and bounded observe CLI.
- `web/portal/resource_observation.py`: owner-only CSRF-protected JSON endpoint.
- `web/portal/templates/portal/resource_observation.html`, `static/portal/resource_observation.js` and `.css`: no-navigation progress/stop/results in existing colours.
- `web/operations/test_resource_observation.py`, `web/portal/test_resource_observation_browser.py`: isolated database concurrency/failure and responsive navigation tests.
- `docs/product_resource_observation_20261110.md`: panel instructions, results, operator equivalents and acceptance limits.

November 9–10 / 8.5e report outcomes:
- `web/reporting/outcomes.py`: account-bound allocation/paired-signal projections; full volume/cost/closed-position evidence, incomplete history, no broker calls.
- `web/reporting/models.py`, `migrations/0007_allocationoutcome_signaloutcome.py`: separate report projections, leaving broker accounting rows immutable.
- `web/reporting/outcome_views.py`: scoped database pagination, filters and CSV export; `attribution.py` invokes projection only after ledger verification.
- `web/portal/templates/portal/report_tabs.html`, `outcomes.html`: accounting/allocation/signal navigation and evidence explanations in existing panel styling.
- `web/reporting/test_outcomes.py`, `web/portal/test_outcomes_browser.py`: sequence/evidence/isolation regressions and owner/customer responsive browser tests.
- `docs/product_execution_outcomes_20261109.md`: implementation, command reference, test and private saved-data audit results. Current original-phase status remains `docs/product_remaining_work.md`.

November 9 MFA/local repairs:
- `web/accounts/recovery.py`, `accounts/migrations/0004_mfarecoverycode.py`: hashed single-use codes, replacement enrollment, session version revocation, audited notifications; `accounts/management/commands/product_mfa_codes.py`: optional same-service CLI; `accounts/test_recovery.py`: concurrency/security tests.
- `web/portal/security.py`, `templates/portal/security.html`, `templates/portal/recovery.html`, `static/portal/security.css`, `test_mfa_recovery_browser.py`: owner/customer recovery screens and responsive browser coverage.
- `web/trading/identity_claims.py`, migration `0007_account_identity_claim.py`, `test_identity_claims.py`: expiring global server/login reservation and verified proof arbitration.
- `web/operations/account_activity.py`, `account_supervisor.py`: evidence-based status and bounded background reconciliation with launch-gate rechecks. `test_account_supervisor.py` tests pending jobs, peer progress, stop/revocation and unknown outcomes.
- `web/reporting/collection.py`, `fleet_collection.py`, `attribution.py`: mode-bound Demo/Real reporting parity. `views.py`, `test_fleet_state_pages.py`, `web/portal/test_repair_pages_browser.py`: state pagination, kind filters, export coverage and browser tests. `web/billing/admin.py`, `test_admin_lists.py`: searchable maintenance accounting lists.
- `docs/product_local_repairs_20261109.md`: test evidence and limits. `docs/product_remaining_work.md`: current categorized checklist.

November 9 additional repairs: `web/trading/workspace_scope.py` carries personal/customer/fleet report scope; `web/portal/test_customer_workspaces.py` tests tenant/owner boundaries; `web/accounts/admin_forms.py` requires unique normalized maintenance email, tested by `accounts/test_admin_forms.py`. Shared commands and policy files remain unchanged.

Broker-name onboarding (November 9): trading/models.py Broker/BrokerEvent and migration 0006 store/administer broker names; trading/catalogue.py enforces admin changes; operations/account_onboarding.py composes existing no-order preparation/enrollment; portal/broker_editor.html and broker_management.js implement the Accounts modal. Existing operations/onboarding.py host loop is unchanged. Tests: trading/test_catalogue.py, operations/test_account_onboarding.py and portal/test_browser.py. See product_broker_onboarding_20261109.md.

Audit documentation: `docs/product_full_audit_20261109.md` records verified defects, evidence limits and phased repairs; `docs/product_audit_page_coverage_20261109.md` records the page inventory. Ignored `data/product_platform/audit_20261109/` holds disposable-DB audit scripts, screenshots, manifests and private read-only evidence. These are audit artifacts, not runtime application code.

Authentication UI: `web/portal/templates/portal/auth_shell.html`, `auth.html`,
`verify_login.html` and static `auth.css` / `auth.js` provide the responsive forms.
`web/accounts/web_login.py` manages expiring password-validated MFA challenges and
encrypted pending enrollment. `test_web_login.py` and `portal/test_auth_design.py`
verify session security and real-browser interaction for both roles.

Email login: `web/accounts/backends.py` resolves normalized email to the existing
custom User; `web/accounts/test_email_login.py` covers email identity preservation
and rejection cases. `web/config/admin_site.py` applies email authentication plus
owner MFA to Django admin. Public forms are configured in `web/portal/views.py`.

Current product8.6f: `account_emergency.py` closure-only pump; `account_close_all.py`
strict journal/history resolution; `recovery_evidence.py` cross-checks outstanding
server grants; launcher/runtime/services/native authorization/supervisor fence
closure leases from normal execution and prove same-host recovery. Migration0019
adds lease purpose/command, runtime close command and process mode. Tests:
test_p2_account_emergency.py, test_close_only.py, test_recovery_evidence.py plus
existing account/supervisor/gateway/browser suites.
Product8.6g: `terminal_resources.py`, `product_terminal_resources.py`, resource
view/route/template, TerminalResourceSample migration0020 and tests collect
bounded local process metrics without broker IPC or capacity changes.
Guides: product_emergency_recovery.md, product_terminal_resources.md;
categorized status: product_remaining_work.md. No ML file purposes changed.

Product8.6e: `web/operations/close_all.py`, CloseAllPlan/CloseAllGrant migration0017,
`product_close_all.py`, portal close-all page and signed gateway endpoints connect
owner intent to `src/trading_app/p2/demo/account_close_all.py` with history proof.
Product8.6f subset: `web/operations/account_auto_recovery.py`, supervisor integration,
AccountProcess recovery fields/AccountRecoveryEvent migration0018, runtime status
screen and tests implement bounded recovery of observed gateway-loss exits.
Guides:product_close_all.md,product_automatic_recovery.md. ML files remain separate.

Current continuation result:475 product tests,94 account/runtime/recovery tests,192 existing recovery regressions passed (overlap). See product_remaining_work.md and product_account_configuration.md for current phase status, commands and limitations.

Product8.5e: `web/reporting/attribution.py` validates product-account ledger provenance; `product_report_attribute --product-account` reads the fixed private workspace; `collection.py` attempts product attribution for managed workers; `test_product_attribution.py` covers identity/ticket/account isolation. `docs/product_remaining_work.md` is the current three-category status checklist.

November4 product files: `web/operations/account_configuration.py` implements immutable policy review and bounded read-only preparation/recovery; `web/operations/management/commands/product_account_configuration.py` is the matching CLI; `web/portal/templates/portal/account_configuration.html` is the owner screen; migrations0015/0016 add configuration/audit/recovery storage; `web/operations/test_account_configuration.py` verifies permissions, scope, staleness and outcomes. `account_launcher.py` adds read-only recovery with an MT5 send-denying wrapper; `run_control.py` shares evidence reconciliation while retaining the legacy consent wrapper. `docs/product_account_configuration.md` documents commands and limitations.

# Project file map

The [trial approval plan](windows_fleet_fix_register.md#free-trial-requests-and-owner-approval) maps the planned billing, allocation, owner queue and notification changes. The [stop-loss plan](openai_signal_fallback_plan.md#december-11--phase-5-follow-up-for-missed-stop-loss-instructions) maps the parser, model schema, gateway and worker changes.

December 10–11 signal audit. Channel message IDs, receipt coverage, worker decisions, protection deadlines and broker outcomes. [Signal audit](signal_audit_20261210_11.md)

## November 4 account runtime and supervisor files

[product_account_runtime.md](product_account_runtime.md#files-added-and-changed)
lists the purpose of every new runtime/launcher/publisher, owner control service,
supervisor, management command, migration, template and test file. The execution
supervisor is distinct from the existing read-only `fleet_runtime.py`; neither
the legacy owner controller nor ML modules were edited in this work.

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
New file purposes: src/trading_app/p2/demo/account_adapter.py isolates native
account identity, workspace and authorization. account_authorization_client.py
implements the private TLS/HMAC grant callback. web/operations/native_authorization.py
checks exact durable approvals and writes grant audit; migration0010 creates those
tables. product_dispatch_access.py and product_native_authorization.py are read-only
operator CLI equivalents. Adapter/client, native authorization and gateway tests
exercise synthetic broker/account failures. docs/product_account_adapter.md is the
operator/acceptance guide. Existing entry_access.py, connection/recovery templates
and browser tests now expose separate entry/management and authorization status.
<!-- account-adapter-20261103-end -->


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

Files added/updated for this subset:

| File | Purpose |
|---|---|
| web/operations/interpretation.py | Account-scoped interpretation, atomic context/result commit, retry and fair tick |
| web/operations/interpretation_probe.py | Bounded hidden subprocess reusing existing channel grammar; no broker access |
| web/operations/models.py; migrations/0007,0008 | Binding, account context, immutable result history and attempt records |
| web/operations/management/commands/product_interpretation.py | Owner bind/step/tick/status/retry commands |
| web/operations/test_interpretation.py | Real interpreter sequence, isolation, wrong-link, failure and concurrency tests |
| web/accounts/mail_check.py; management/commands/product_email_check.py | SMTP authentication check without sending email |
| web/accounts/test_mail_check.py | No-send, error, permission, CSRF and MFA-status tests |
| web/accounts/management/commands/root_mfa.py | Nonsecret enrollment-status option |
| web/portal/views.py, urls.py, templates/portal/signal_inbox.html, email_check.html, fleet.html | Owner screens and shared-service actions |
| web/portal/static/portal/site.css; test_browser.py | Responsive diagnostics and actual Chromium journeys |
| docs/product_account_interpretation.md | Exact commands, capabilities, failure meanings, evidence and categorized remainder |
| web/.env.example | Gmail App Password source instructions; root broker presets untouched |

<!-- interpretation-20261103-end -->


<!-- signal-inbox-20261103-start -->
## November3 message inbox continuation

operations/signal_inbox.py: atomic ingestion, stable event keys, per-stream arrival
order, future-only routes, per-account replay claims/acknowledgements and fencing.
models.py + migrations/0006_signal_inbox.py: streams, immutable envelope evidence,
routes/audit changes, deliveries. product_signal_inbox command shares services
with portal/signal_inbox.html owner forms. test_signal_inbox.py exercises failure,
duplicate, wrong-target, edit/delete, sequence and300-account transport behavior.
This does not yet implement language interpretation or broker execution.
<!-- signal-inbox-20261103-end -->

<!-- enrollment-20261103-start -->
## November3 product continuation files

web/operations/windows_secrets.py: current-user DPAPI protection.
enrollment.py/enrollment_probe.py/provisioning_files.py/onboarding.py: scoped
credential enrollment, isolated login, file trust and bounded recovery.
entry_access.py: fresh subscription/worker/lease prerequisites, never risk approval.
operations/migrations/0005_broker_enrollment.py: encrypted enrollment/event tables.
portal/account_connection.html: customer enrollment and owner verification.
reporting/fleet_collection.py: fair multi-account read-only report ticks.
portal/fleet_reports.html: owner collection/status and CLI parity.
product_fleet_reports command and updated hidden reporting task: automatic
collection without trading. Focused tests plus351 full product tests passed.
<!-- enrollment-20261103-end -->

<!-- terminal-preparation-20261103-start -->
November3 Phase8.4e.1 additions:
- `web/operations/provisioning.py`: local template snapshot, safe file publication,
  durable capacity reservation, idempotent preparation and bounded queue selection.
- `web/operations/models.py` / migration0004: BrokerTerminalTemplate,
  TerminalPreparation and actor/source/cause event history.
- `web/operations/management/commands/product_provision.py`: owner CLI for the
  same preparation service used by the browser; never launches MT5.
- `web/portal/views.py::provisioning`, `urls.py`, `templates/portal/provisioning.html`
  and fleet navigation: responsive owner setup/status/command screen.
- `web/operations/test_provisioning.py` and new portal browser journey: file
  isolation, concurrency, capacity, failure/retry, access and responsive navigation.
- `web/config/settings.py::PROVISIONING_ROOT`: ignored local storage root, no
  new environment variable. `docs/product_terminal_preparation.md`: owner guide.
<!-- terminal-preparation-20261103-end -->

November3 terminal replacement: operations/controls.py::relocate_observer performs
fresh demo-identity verification and locked observer-path replacement;
operations/management/commands/product_fleet_relocate.py and portal owner form use
the same service. Tests cover wrong identity, active reads, repeat binding,
authorization and browser submission. No broker-order or login call is added.


November3: `web/operations/controls.py` shares active-root authorization,
idempotent account-observer operations and status/history between owner pages and
`management/commands/product_account_control.py`. Operations migration0003 adds
the enabled scheduling switch and immutable control receipts. `portal/views.py`,
`portal/urls.py`, `portal/templates/portal/account_operations.html`, `fleet.html`
and scoped CSS provide the responsive owner screen with server commands.
`operations/test_controls.py` and `portal/test_browser.py` cover commands,
concurrency/permissions and actual browser actions. `reporting/collection.py`
persists missing-executable waits; test_collection.py verifies recovery.
Run guide: docs/product_account_operations.md. No trading execution is added.


November 2 windowless task fix: `web/scripts/product_task_hidden.py` is the
pythonw entry point for read-only fleet/reporting tasks, with console-free child
execution and separate UTF-8 logs. `test_product_task_hidden.py` checks allowed
commands, no-window flags and exit-code propagation. Both product task installer
PowerShell scripts now register pythonw instead of PowerShell as the task action.


November 2, 21:24 Dhaka diagnostic note: inspected
`web/scripts/product_reporting_task.ps1` and `web/scripts/product_fleet_task.ps1`.
Both register interactive minute-based PowerShell tasks with `-WindowStyle Hidden`
and invoke console Python. Runtime traces correlated their starts with
OpenConsole/WindowsTerminal launches. No runtime files changed. Evidence and
limitations: `docs/current_project_handoff.md`, console-flash investigation.

<!-- product-reporting-final-20261102-start -->
8.5d/e additions: web/reporting/collection.py (bounded locked reporting/cursors), attribution.py (account-bound execution provenance), reconciliation.py (coverage/accounting audit), models and migrations0005/0006 (CollectionProgress/DealAttribution), product_reporting_tick/product_report_attribute/product_report_audit commands, web/scripts/product_reporting_task.ps1 (independent Windows task), owner collector-status and trade/CSV allocation UI plus tests. Evidence: docs/product_reporting_automation_20261102.md.262product tests including15browser journeys;107+275simulated controller tests passed. Customer broker workers remain unimplemented.
<!-- product-reporting-final-20261102-end -->

<!-- whop-plan-20261102-start -->
docs/product_whop_payment_plan.md defines Whop selection, 8.4g.1–g.5 gates, calendar billing compatibility, verified events, tests and fee assumptions. docs/p2_product_platform_plan.md now marks manual USDT as optional and Whop as planned, not implemented. No runtime files changed.
<!-- whop-plan-20261102-end -->

<!-- product-controller-reports-20261102-start -->
web/reporting/controller_import.py: bounded stable source reads, sanitization, collect/import_workspace and atomic content-derived deduplication. reporting/management/commands/product_controller_collect.py: owner-only local CLI. reporting/models.py ControllerEvidence and migration 0004: append-only workspace evidence. reporting/views.py controller_workspace and config/urls.py: owner-private paginated API. portal/templates/portal/controller_evidence.html and portal/views.py/workspace.html: saved status/halt/recovery/history panel. reporting/test_controller_import.py and portal/test_browser.py: source/privacy/staleness/replay and browser tests. docs/product_controller_reporting_20261102.md: evidence, limits, commands and phase status.
Final product regression: 239 tests passed in 164.608 seconds, including 14 browser journeys.
<!-- product-controller-reports-20261102-end -->

<!-- product-broker-reports-20261102-start -->
New reporting files: web/reporting/mt 5_source.py (allowlisted MT5 read client, existing-terminal check, private capture); broker_import.py (strict validation/account binding/atomic import/owner reporting registration); models.py BrokerSnapshot + migrations 0002/0003; management/commands/product_report_collect.py (bounded subprocess + import) and product_report_import.py (trusted local import); test_broker_import.py (25 tests). Read-only API broker-snapshots in reporting/views.py/config/urls.py; portal broker_snapshots.html/views and browser test display captured balances/positions/history with stale labels. docs/product_broker_reporting_20261102.md contains actual capture/test evidence. No model/trading/risk code changed.
<!-- product-broker-reports-20261102-end -->


<!-- native-android-roadmap-20261102-start -->
docs/p2_product_platform_plan.md section10 now contains full lettered Phase8 status roadmap and native Android Studio direction (8.2e–g planned,8.8f device acceptance pending). No Android implementation files exist yet. Django website and HMAC worker files unchanged; docs/product_django_migration_20261102.md remains historical implementation/test evidence.
<!-- native-android-roadmap-20261102-end -->


<!-- product-django-final-20261102-start -->
## Django product migration files — 2026-11-02

- web/portal/views.py and forms.py: public/auth/workspace pages, strict form action map, existing API/service permission reuse; identity tokens held purpose-specifically in server sessions.
- web/portal/templates/portal/ and static/portal/: responsive server-rendered customer/root UI, homepage and CSS; no React runtime.
- web/portal/test_home.py, test_workspace.py, test_browser.py: backend and actual browser acceptance.
- web/worker_gateway/models.py and migrations/: worker assignments, encrypted credential records, durable nonces, security audit.
- web/worker_gateway/security.py: canonical HMAC signing, key lifecycle, scope/replay/expiry/rate checks.
- web/worker_gateway/api.py: optional private FastAPI GET commands and POST simulation; no real order endpoint.
- web/worker_gateway/management/commands/: trusted key provisioning/revocation/list and bounded nonce cleanup.
- web/worker_gateway/tests.py:19 tamper/replay/scope/fault/concurrency tests.
- web/scripts/test_product.py: product-only isolated PostgreSQL test execution.
- docs/product_django_migration_20261102.md:196-test acceptance and remaining gates; docs/product_worker_security.md: protocol/setup; docs/product_platform_commands.md: one-Django startup guide.
- frontend/ tracked source and old React browser suite retired; existing ignored build/dependency remnants are unused.
<!-- product-django-final-20261102-end -->


<!-- django-pages-20261101-start -->
Django customer/owner template migration passed43 tests, including11 browser journeys with no Vite server. All previous real product workflows are available: accounts, reports/CSV, trials/extensions, manual Binance/USDT receipts, MFA/recovery and incident/command history. Deleted tracked React source and obsolete Vite-only tests after parity. Application PostgreSQL5432 schema check passed; settings untouched. Next: HMAC private FastAPI contract, cumulative acceptance and new command guide. Trading/risk/ML untouched. Files: web/portal/forms.py, views.py, templates and test_workspace.py/test_browser.py. Run website with web/manage.py runserver; no npm.
<!-- django-pages-20261101-end -->

<!-- django-migration-20261101-start -->
Django-template replacement is authorized. Phase8.2a homepage, published pricing, navigation and identity forms are implemented; five isolated PostgreSQL/unit/browser checks passed, including390/768/1440 widths. Phone screenshot inspected. Existing React remains temporarily until all screens have parity. User configuration5432 is preserved; test_product.py uses isolated55438/test_product_templates without editing web/.env. Next: customer and owner template screens, then internal HMAC interface. No trading/risk/ML changes.
Commands: product database start as documented, then `.\web\.venv\Scripts\python.exe web/manage.py runserver 127.0.0.1:8018 --noreload`; homepage at http://localhost:8018/. Test: `.\web\.venv\Scripts\python.exe web/scripts/test_product.py portal.test_home`. New files: web/portal views/urls/templates/static/test_home.py and web/scripts/test_product.py. Schema/data unchanged.
<!-- django-migration-20261101-end -->

<!-- product-payments-20261101-start -->
## Manual Binance Pay / USDT checkpoint (November 1)

Phase 8.4 now includes owner-verified Binance Pay and USDT wallet payments: immutable receiving routes and expiring quotes, customer reference claims, root receipt review, atomic invoice settlement and duplicate-receipt protection. Native USDT packages are supported; old USD terms stay unchanged and require an explicit USDT quote. TEC20 is interpreted as TRC20. Six network presets are available, but none is activated without owner-confirmed receiving details.

The local checkpoint includes 167 tests (150 backend/integration and 17 browser journeys), five frontend tests, production build and Android asset sync. Final rerun details are in docs/product_platform_acceptance_20261101.md. A fresh isolated backup/restore matched 31 tables and 31 migrations. Phone customer/owner payment screenshots were inspected after fixing a long selector overflow. Synthetic tests are not real Binance payment or wallet-scan acceptance.

See docs/product_manual_payments.md for setup, review and limitations; docs/product_platform_commands.md for start/stop/test commands. No real routes/payments, automatic chain verification, provider credentials or production deployment were configured. Broker worker enforcement remains disconnected. Demo trading, risk settings and ML were untouched. Next: owner receiving-details/QR/receipt acceptance, SMTP delivery and production worker/deployment integration; automated card/provider integration is deferred to the later business setup.

New files: web/billing/payment_models.py (immutable route/quote/claim evidence); payments.py (validation, locks, receipt settlement); payment_views.py (tenant/MFA/CSRF API and private QR); test_payments.py (19 backend/concurrency cases); migrations 0005/0006 (payments and USDT currency); frontend/src/PaymentWorkspace.tsx (owner/customer payment UI); docs/product_manual_payments.md (operator guide). Existing browser suite adds a full receipt journey.
<!-- product-payments-20261101-end -->

<!-- product-final-20261101-start -->
## Final Phase 8 local checkpoint (November 1)

Final local product checkpoint: 147 tests passed in 198.762 seconds (131 backend/integration + 16 Chromium journeys); five frontend tests, build, dependency checks and Capacitor asset sync passed. Fresh backup/restore matched 28 tables and 29 migrations. Renewal command completed with zero due records/payments/orders. Fixed admin referrer/CSRF regression found by full browser coverage, then reran all tests. Full Phase 8 release remains incomplete: real payment, mail, broker workers, hosting/alerts and native acceptance are open. Demo trading, risk settings and ML were untouched.

Current phase statuses/results: docs/product_platform_acceptance_20261101.md and docs/p2_product_platform_plan.md. All product start/stop/owner/MFA/test/backup/renewal commands: docs/product_platform_commands.md. Product code lives only under web/ and frontend/; web/config/settings.py preserves Django admin CSRF-compatible same-origin referrers, while the frontend suppresses token-page referrers. Next dependent implementation: verified payment adapter after merchant country/currency/provider selection; mail and hosting setup remain external gates. No actual owner was enrolled, no email sent, and no paid resource or broker connection was activated.
Product web/frontend servers and its isolated PostgreSQL cluster are left stopped after tests. Use product_platform_commands.md to start them; this does not concern the demo controller.
<!-- product-final-20261101-end -->


<!-- product-renewals-20261101-start -->
## Product renewal maintenance (November 1)

Added bounded, repeatable billing_tick renewal processing, with subscription locks and payment-period rechecks. Fixed delayed invoice creation retroactively consuming grace days that were never available. All 41 billing/backend/browser checks passed, including concurrent jobs, late payment accounting and customer invoice display. Five frontend tests, production build and Android asset sync also passed. No payment, message or order is sent; no scheduler was installed. Browser identity pages now explicitly suppress referrers.

Files: web/billing/maintenance.py, management/commands/billing_tick.py, test_maintenance.py; services.py grace chronology. Commands: docs/product_platform_commands.md. Next: final cumulative local acceptance; payment/provider and production integration remain open.
<!-- product-renewals-20261101-end -->


<!-- product-identity-20261101-start -->
## Product identity checkpoint (November 1)

Customer registration, email verification/resend and password recovery now work locally with CSRF, expiry, single-use tokens, throttling and fixed-origin links. Verification requires the registration password; reset invalidates old sessions. Neither flow grants a subscription or trading access. Sixteen backend tests and one complete Chromium registration/recovery journey passed (17 total). Real email delivery remains disabled pending SMTP setup and delivery acceptance. Demo trading, risk settings and ML were not changed.

Files: web/accounts/identity.py, test_identity.py, migration0003; frontend/src/IdentityFlow.tsx. Commands and SMTP setup: docs/product_platform_commands.md. Next: bounded invoice maintenance and cumulative product acceptance.
<!-- product-identity-20261101-end -->


<!-- product-mfa-20261101-start -->
## November 1: owner MFA hardening verified

Encrypted owner TOTP, replay prevention, persistent throttling, version-bound
sessions and audited local reset are implemented in web/accounts/mfa.py and
admin_throttle.py. Both web login and Django admin require owner MFA by default;
production cannot disable it. No real owner authenticator has been enrolled.
121 cumulative tests passed, including 14 browser journeys; build and five
frontend tests passed. Fresh restore matched 28 tables and 28 migration records.
See product_platform_commands.md for createsuperuser/root_mfa setup and recovery.
Keep WEB_MFA_ENCRYPTION_KEY private/stable. New identity files, migrations and
root_mfa command are separate from trading. Customer email verification/recovery
and all real payment/worker/native/deployment gates remain open.
Demo trading, risk settings and ML remain untouched.
<!-- product-mfa-20261101-end -->


<!-- product-acceptance-20261101-start -->
## November 1: local product acceptance checkpoint

107 PostgreSQL-backed tests passed (94 backend/integration + 13 browser journeys),
plus five frontend tests, production build, npm audit (zero), pip check, migration
drift check and Capacitor asset sync. Actual local restore verified 26 tables and
27 migrations. Readiness correctly remains false. Full report:
product_platform_acceptance_20261101.md; commands: product_platform_commands.md.
Implemented foundations across 8.1-8.7 and a local 8.8 checkpoint. Real payments,
identity hardening, broker workers/acceptance, native devices and production
hosting/security remain open. No demo controller, risk, ledger or ML changes.
New files include web/tests/test_product_acceptance.py and the acceptance report;
frontend test screenshots/traces are synthetic and ignored.
<!-- product-acceptance-20261101-end -->


<!-- product-recovery-20261101-start -->
## November 1: Phase 8.7 local recovery drill verified

Implemented web/operations/backup.py, readiness.py and product_backup /
product_readiness management commands; frontend ReleaseReadiness owner page.
Actual local restore drill matched 26 table counts and 27 migration records;
only its disposable restore database was removed. Nine targeted tests passed,
including root browser navigation. Frontend build and five unit tests passed.
Private signed backup remains ignored under data/product_platform/backups.
No production deployment/off-site backup claim. Payments, native testing, identity
security and actual execution integration remain blockers. See product_platform_
progress.md and product_platform_commands.md for exact evidence and commands.
Demo trading, risk settings and ML remain untouched.
<!-- product-recovery-20261101-end -->


<!-- product-operations-20261101-start -->
## November 1: Phase 8.6 operation contracts tested in isolation

web/operations implements durable root simulation batches, per-account leases,
fencing epochs, dispatch/acknowledgement history and uncertain-result handling.
Fake close-all covers manual/bot positions plus pending orders. No actual adapter,
public command submission or existing-controller connection is enabled.
14 operation tests passed; owner-history browser check passed after narrowing a
locator to one expanded account. Frontend build and five unit tests passed.
See product_platform_progress.md, product_platform_api.md and commands.md.
Next: independent product DB backup/restore and readiness diagnostics (8.7).
Demo trading, risk settings and ML remain untouched.
<!-- product-operations-20261101-end -->


<!-- product-reports-20261101-start -->
## November 1: Phase 8.5 reports and diagnostics

web/reporting provides typed immutable service records, deduplicated ingestion,
private filtered totals/CSV and chronological controller observations. Frontend
ReportingWorkspace shows accounting records and marks stale state unknown.
81 PostgreSQL-backed tests passed, including ten browser journeys; frontend build
and five unit tests passed. All evidence was synthetic, in the isolated product
DB. No broker/ledger ingestion, production reconciliation or operations enabled.
See product_platform_api.md, product_platform_commands.md and progress.md for
contracts, commands and limits. Next: Phase 8.6 fake-adapter command/lease contracts.
Demo trading, risk settings and ML remain untouched.
<!-- product-reports-20261101-end -->


<!-- product-capacity-20261101-start -->
## November 1: Phase 8.4 account capacity verified

Draft account registration now checks own active entitlement and subscription
slots, serializes concurrent requests and deduplicates request/account identity.
No credentials/raw account numbers are stored; broker connection is still absent.
Implemented in web/trading/services.py and frontend/src/AccountSetup.tsx.
Full regression: 63 tests passed, including nine browser journeys; frontend build,
five unit tests and npm audit passed. Read product_platform_progress.md and
product_platform_commands.md for evidence and commands. Real payments and worker
entitlement integration remain open. Next independent step: Phase 8.5 reports and
incidents, using synthetic ingestion only. Demo, risk settings and ML untouched.
<!-- product-capacity-20261101-end -->


<!-- product-layout-20261101-start -->
## November 1: Phase 8.2 web layout refinements verified

Completed phone trade-filter sheet (focus/Escape/return handling) and tablet
account list/detail panes in frontend/src/TradeFilters.tsx and AccountDetail.tsx.
Build and7Chromium workspace journeys passed, including360/390/768/1024/1440px,
no horizontal overflow, real billing/root workflows and customer isolation.
Overview screenshots saved under frontend/test-results (fictional data, ignored).
Remaining8.2 gate: actual native execution/auth/back/keyboard/device checks;
Android SDK/JDK and macOS/iOS tooling are unavailable. Next independent step8.4
account-slot/entitlement enforcement; external payments remain unconfigured.
No demo trading, risk or ML changes. Commands remain in product_platform_commands.md.
<!-- product-layout-20261101-end -->

<!-- product-billing-20261101-start -->
## November 1: Phase 8.3 billing core and browser workflows

Implemented web/billing(models, calendar dates, transactional services, tenant API,
root-only admin); frontend/BillingWorkspace and RootCustomers. Versioned prices,
trials, grace intervals, exact calendar renewals, remaining-service late payment,
owner approvals/direct extensions with retry protection and audit records.
Final combined suite52tests passed, including8Chromium journeys; frontend build
and5unit tests passed. No external payments, invoice scheduler, trading/ML or risk
changes. Root MFA/email/reset remain release blockers; no production-ready claim.
Evidence/commands/contracts: docs/product_platform_progress.md,
product_platform_commands.md, product_platform_api.md. manage.py now scopes test
execution to web/ to avoid repository test discovery. Framework admin is root-only.
Next finish8.2 web layout refinements, then independent8.4 account-capacity tests;
payment-provider integration and native-device acceptance remain blocked.
<!-- product-billing-20261101-end -->

<!-- product-ui-20261101-start -->
## November 1: Phase 8.2 responsive web shell

Implemented frontend/ React/TypeScript/Vite/Tailwind customer/root views, mobile
bottom navigation/tablet rail/desktop sidebar, real session + scoped metadata,
explicit fictional previews, account details/trade filters/pricing calculator.
5unit tests and4Chromium journeys across5widths passed; integrated browser verified
navigation and5slots=$200. Fixed tablet accessible labels. Build and dependency
audit(0findings) passed. Android scaffold/sync passed, but no SDK/JDK/emulator:
native checks, native auth and remaining adaptive layout refinements stay open.
Phase8.2 PARTIAL. Independent8.3 billing can proceed. No trading/risk/ML changes.
Commands/evidence: docs/product_platform_commands.md and product_platform_progress.md.
New files: frontend/src(App/UI, domain fixtures/calculation/tests, API client, CSS),
frontend/capacitor.config.ts, package lock; web/tests/test_browser_workspace.py.
<!-- product-ui-20261101-end -->

<!-- product-foundation-20261101-start -->
## November 1: Phase 8.1 local foundation

Implemented isolated `web/` Django/PostgreSQL app with custom `accounts.User`,
session/CSRF/login throttle and tenant-scoped read-only account API. No broker or
ML imports, controller operations or risk changes. Separate web/.env/environment;
existing ICMarkets/Exness root presets unchanged. 12 PostgreSQL tests and1 actual
Chromium login/navigation/denial test passed; migrations/checks passed. First
browser attempt preceded browser installation completion; rerun passed.
Details/status: `docs/product_platform_progress.md`. Exact setup/start/stop/test:
`docs/product_platform_commands.md`. Files: web/config (settings/URLs), accounts
(identity/API), trading (metadata only), scripts/local_postgres.py (isolated DB),
web/tests (browser journeys). Next8.2 responsive React UI. Root MFA, signup/reset,
payments and execution are not implemented or production-ready.
<!-- product-foundation-20261101-end -->

<!-- product-mobile-20261101-start -->
## November 1: app-style responsive UI and Capacitor plan

Updated `docs/p2_product_platform_plan.md` sections 2, 9–11 for the owner's
phone/tablet app requirement. Shared React/TypeScript/Vite frontend with Tailwind
supersedes the earlier Django-template/HTMX customer UI proposal; Django API,
custom `User` and PostgreSQL remain. Defined navy/teal/light color tokens, phone
bottom navigation, tablet rail/list-detail, desktop sidebar, accessibility,
safe areas, offline/stale states and native lifecycle/security checks.

Next: Phase 8.1 backend/API foundation, then 8.2 adaptive UI and early Capacitor
fixture smoke test; 8.8 browser plus native acceptance, Phase 9 distribution.
The existing HTML concept remains a desktop-oriented reference, not verified
mobile/native UI. No new runtime files, runnable commands, dependencies or tests
were added; no controller, trading, risk or ML changes. Documentation consistency
checks only. Proposed `frontend/` paths are listed in the product plan, not created.
<!-- product-mobile-20261101-end -->

<!-- product-decisions-20261101-start -->
## November 1: confirmed billing and stop-all decisions

Owner confirmed: post-suspension payment resumes unused service time. Fifteen
remaining days resumed Dec1 08:00 end Dec16 08:00. Payment during active grace
keeps the existing calendar anchor. No repeated trial or double grant from
payment retries. The product plan proposes the resumed expiry as the subsequent
renewal anchor and labels that follow-on detail as a planning default.

Root STOP ALL TRADES closes all open positions across connected accounts,
including manual positions in the displayed emergency scope; cancel pending
entries and block new entries until root re-enables them. Routine signal
management still does not touch manual trades. Show broker-confirmed completion
or explicit partial/failure states. Customer cannot invoke the control.
Subscription expiry is separate and does not automatically invoke liquidation.

Updated docs/p2_product_platform_plan.md and its static UI button. This is a
specification update only: no actual closes, orders, risk changes, runtime edits,
controller operations or billing implementation. Previous pending-question text
is historical and superseded here. Next implementation remains Phase8.1.
<!-- product-decisions-20261101-end -->

<!-- product-platform-20261101-start -->
## November 1: product-platform planning artifacts

- docs/p2_product_platform_plan.md: owner requirements, Django User/tenant/data
  architecture, packages/calendar/trials/extensions, root controls, phased gates,
  detailed browser/integration/failure test matrix and pending decisions.
- docs/ui/p2_product_dashboard_concept.html: self-contained static customer/root
  design preview with fictional data, role/navigation examples and inert action
  dialogs. Not authentication, reporting or trading runtime. Browser inspection
  blocked; basic static checks passed.

web/ paths in the plan are proposed only, not implemented source modules. P2
runtime and the other chat's ML files are unchanged by this planning task.
<!-- product-platform-20261101-end -->

## October 30: P1 S2 sequence training runner and CPU-budget evidence

- `src/trading_app/decision_episodes/sequence_models.py`: `make_tcn()` builds the
  frozen70,988parametercausal network; `train_tcn()`/`masked_loss()` perform FIT-only
  masked joint training; `predict_tcn()` batches forecasts; `LinearSequence` fits
  the simpler ordered comparator; `Calibration` fits CAL-only bands/probabilities;
  `runtime_smoke()` checks synthetic learning speed without market labels.
- `src/trading_app/decision_episodes/sequence_research.py`: `lock_experiment()`
  freezes sources/code/versions; `fold_inputs()` sharesFITpool/scales/masks;
  `run_experiment()` coordinates ninefits/72cells and persistence; `summarize()`/
  `checked_gate()` judge matched references; `inspect_experiment()` verifies final
  artifacts without unpickling; `experiment_status()` explains incomplete runs.
- `src/trading_app/services/market_prediction_sequence_research.py`: CLI `main()`
  exposes run,inspect,status,smoke. No broker/P2 functions or settings.
- `tests/test_market_prediction_sequence_research.py`:18offline tests, including
  real synthetic learning and fake-estimator end-to-end persistence; not gold results.
- `requirements-p1-sequence-cpu.txt`: nine pinned optional CPUdependencies, already
  installed without upgrading existing sharedpackages. No pyproject/.env changes.
- `docs/p1_sequence_forecast_training.md`: implementation, measuredpreflightstop,
  exact start/status/test commands and proposed budget-only next step. Activeplan,
  S1guide, sharedhandoff/commands/researchplan updated for S2.1done/S2.2incomplete.

Saved record under`data/research/xauusd/sequence_forecasts/icmarkets-xauusd-sequence-forecast-20261030-01`
contains request,state,runtime_preflight; no completedreport or market-trainedmodels.
Projection9448.43s exceeds7200s; no real outcomes opened. P2 untouched.

## October 30: P1 S1 ordered-candle inputs and frozen sequence experiment

- `src/trading_app/decision_episodes/sequence_windows.py`: `CandleIndex.push()`
  validates/deduplicates complete M5/H1 candles with past-only availability;
  `batch_windows()` creates bounded normalized OHLC/age/gap/mask tensors from
  compact banks. No fake price filling. `CONTRACT`/`EXPERIMENT` freeze inputs and
  S2 comparison/settings/limits before training, not an implemented neural model.
- `src/trading_app/decision_episodes/sequence_dataset.py`: `build_sequence_dataset()`
  binds audited parent/chart sources, joins exact timestamps and atomically saves
  monthly banks. `inspect_sequence_dataset()` checks manifest/hash/array semantics;
  `load_sequence_dataset()` loads compact banks without source/outcome access;
  `environment_preflight()` reads version/platform metadata without Torch import,
  installation, broker access or process management.
- `src/trading_app/services/market_prediction_sequences.py`: `main()` exposes
  `build`, `inspect`, `preflight`; safe failures and explicit NOT_TRAINED status.
- `tests/test_market_prediction_sequences.py`:31tests of normalization/order,
  gaps/masks/continuity, future exclusion, integrity, forbidden reads and failures.
- `docs/p1_sequence_forecast_experiment.md`: S1 measured outcome, boundedS1–S3,
  example, files/functions, instructions, limits and S2 next action.
- `docs/p1_market_prediction_plan.md`: adds approvedS follow-up; S1done,S2/S3left;
  preserves C3negative and conditionalPhase3–5. Shared handoff/commands/research
  plan updated too. No `.env.example`, P2, execution, collector or package changes.

Actual artifact:`data/features/xauusd/candle_sequences/icmarkets-xauusd-candle-sequences-20261030-01`
(ignored):35monthly indexedsequence NPZfiles plusrequest/report/manifest;199,353
rows,4.82MB. No targets/admission payloads or fitted model in this output.

## October 30: P1 C3 paired forecast comparison

- `src/trading_app/decision_episodes/context_research.py`: `lock_comparison`
  freezes source/code/experiment bindings; `append_context` joins34columns at
  identical parent timestamps; `configuration_schema` enables them only forWITH.
  `run_comparison` runs/resumes the fixed paired fits and simple baselines;
  `summarize_comparison` verifies the old control and measures/gates the results;
  `paired_delta` reports paired changes; `inspect_comparison` verifies saved
  hashes without source reload, model unpickling, training, MT5 or P2 access.
- `src/trading_app/services/market_prediction_context_research.py`: `main`
  exposes `run`/`inspect`, frozen input defaults and readable primary results.
- `tests/test_market_prediction_context_research.py`:24new tests for exact
  comparison scope, encoder exclusion/FIT isolation, a real synthetic tree fit,
  paired math/joining, reserved-path rejection, bindings, concurrent lock,
  incomplete budget state, resume, original-control parity and corruption.
- `docs/p1_context_forecast_comparison.md`: complete method, real results,
  metric explanations, phases, commands, stopping decision and failure meanings.
- Updated `p1_market_prediction_plan.md`, `p1_observed_context_dataset.md`, shared
  handoff/research plan/commands/file map; no environment or execution edits.
- Reused unchanged: `forecast_research.cell_inputs/save_cell/load_predictions`,
  `forecast_models.fit_model/Encoder`, `forecast_metrics.score/development_gate`,
  `forecast_recency.recent_baselines` (references only, not recency windows).
- Ignored output `data/research/xauusd/market_prediction_context/<research-id>/`:
  frozen request, run-state, per-cell predictions/metrics/models/FIT timestamps,
  hash manifests and aggregate report. Real90fits/63cells completed; no nominee.

## October 30: P1 C2 observed-candle context

- `src/trading_app/decision_episodes/observed_context.py`: `ObservedContext.push`
  accumulates real complete buckets across gaps; `values` calculates ten fields
  plus seven gap/span measures. `ContextStream.push` handles M5 checkpoint joins,
  complete-candle deduplication and missing/future/stale snapshot protection.
- `src/trading_app/decision_episodes/context_dataset.py`: `bind_inputs` ties the
  C1 audit to the exact parent/chart sources; `build_context_dataset` publishes
  immutable month-partitioned additional features; `inspect_context_dataset`
  checks hashes, counts and optionally all output arrays without reopening inputs.
- `src/trading_app/services/market_prediction_context.py`: build/inspect CLI.
- `tests/test_market_prediction_context.py`:30offline math, chronology, leakage,
  gap, immutable-output and no-outcome-access tests.
- `docs/p1_observed_context_dataset.md`: actual build/results, field semantics,
  functions, commands, limitations and C3 next step. Audit guide links forward.
- Active prediction plan and shared handoff/command/research docs: C2 complete,
  C3 paired experiment next. Original model, chart, P2 and `.env` code unchanged.

## Eight-day Telegram audit additions (October 29)

- `p2/signals/reviewed_language.py`: reviewed whole-clause normalization and scoped
  operations; preserves conditions/unknown text; provider sizing remains annotation.
- `p2/signals/evidence_audit.py`: compares all retained revisions with saved native,
  management and detail evidence; never treats a channel claim as a fill.
- `services/p2_message_evidence_audit.py`: offline frozen-snapshot report CLI and
  input hashes; no controller/broker imports or account operations.
- `tests/test_p2_reviewed_eight_days.py`: consecutive OPEN/EXTRA/details, hedge,
  exact close/stop/TP targeting, dependency boundaries and pending removal.
- `tests/test_p2_message_evidence_audit.py`: receipt coverage, revision accounting,
  explicit reply joins and safe HTML rendering.
- `tests/replay_p2_eight_day_smoke.py`: full retained daily text streams on synthetic
  quotes with fake accounts; no real-order or profitability evidence.
- `docs/p2_eight_day_message_audit.md`: findings, evidence limitations, remaining
  cases, phase mapping and reproducible commands.

Existing `entry_dependencies.check` recognizes independent short entries as
boundaries without releasing unconfirmed compound closes. `provisional.short_call`
routes additional+hedge clauses. `Engine.cancel_pending` checks explicit side,
and controller cancellation uses existing revision/delivery checks.

<!-- eight-day-audit-update-end -->

## October 29: P1 C1 context availability audit

- `src/trading_app/decision_episodes/context_audit.py`: `FrameAudit.push/report`
  count current/missing M30/H1 context and reconcile complete buckets/resets;
  `audit_context` verifies bound chart/matrix availability and atomically saves
  feature-only evidence; `inspect_audit` checks the small report without inputs.
- `src/trading_app/services/chart_context_audit.py`: `main` exposes run/inspect.
- `tests/test_chart_context_audit.py`:26synthetic/offline tests; no broker access.
- `docs/p1_chart_context_audit.md`: actual results, interpretation, file/function
  ownership, exact commands, failures and the bounded C1/C2/C3 follow-up.
- `docs/p1_market_prediction_plan.md`: closed Phase2 retained; C1 complete,
  C2 observed-bar context next, C3 one paired experiment, Phases3–5 conditional.
- Shared handoff/commands/research plan: synchronized P1 status, P2 notices preserved.

Relevant UNCHANGED functions: `chart_features.ChartState.push/snapshot` reset and
calculate indicators; `GraphFeatureStream` only exposes complete expected frames;
`forecast_features.chart_inputs` supplies the model feature mapping. No production
feature policy, forecasting experiment, P2 code or environment setting was changed.

## October 29: execution isolation and first-edited delivery

- `src/trading_app/p2/demo/protection_drift.py`: prior protection proof and exact TP-only warning contract; preserves original intent and SL risk.
- `native_broker.py` / `engine.py`: persist initial protection verification and carry explicit drift evidence through reconciliation.
- `controller.py` / `run_control.py`: pause execution without canceling the recorder; mark every failed-burst receipt; expose collection and warning status.
- `delivery.py`: first NEW events carrying an edit timestamp use the existing edit chronology and prior-snapshot checks.
- `health_timeline.py` / `acceptance.py`: report execution pause distinctly and exclude it from healthy acceptance.
- `tests/test_p2_execution_isolation.py`: drift, bad initial protection, fault continuation, burst duplicates, storage failure and actual delivery-shape sequences.
- `docs/p2_execution_isolation.md`: behavior, test scope, real read-only evidence and remaining limits.

<!-- execution-isolation-update-end -->

## October 29: rejected SLTP retry repair

- `src/trading_app/p2/demo/management_retry.py`: unchanged-position proof, explicit rejection allowlist and durable backoff.
- `management_execution.py` / `native_broker.py` in that directory: capture pre-send state, repeat full preflight, bounded native retry and automatic runner continuation.
- `workflow_execution.py` / `exit_conditions.py`: revisit rejected channel amendments within the original deadline, without reviving expired instructions.
- `tests/test_p2_management_retry.py`: fake rejection, confirmation, expiry and supersession regression tests.
- `tests/test_p2_controller_stream.py`: complete receive-loop continuation after SLTP failure.
- `docs/p2_management_retry.md`: incident explanation, behavior, tests, limits and operational handoff.


## October 25: P1 Phase 2.5 recency revision

- `src/trading_app/decision_episodes/forecast_recency.py`: `subtract_months` and
  `window_bounds` define UTC calendar windows; `recent_inputs` restricts FIT only;
  `recent_baselines` adds fair/recent-prevalence probability controls;
  `lock_revision` binds the existing dataset and original experiment;
  `run_revision` fits four fixed tree/window combinations and saves checkpoints;
  `assert_paired` checks identical validation timestamps/answers;
  `summarize_revision` compares references/original models and decides promotion
  or bounded-family closure; `inspect_revision` checks all saved artifacts.
- `src/trading_app/services/market_prediction_recency.py`: run/inspect CLI with
  explicit existing P1 sources; no Telegram, MT5, config or execution imports.
- `tests/test_market_prediction_recency.py`: 21 new offline tests covering
  calendar subtraction, purged admission, immutable CAL/VAL, scale leakage,
  reference arithmetic, source binding, budget/concurrency and no-refit reuse.
- `docs/p1_market_prediction_recency.md`: exact protocol, commands, functions,
  interpretation and real-result evidence. Original forecast files/artifacts are
  unchanged; their fitted model/math functions are reused, not silently revised.

## October 25: P1 forecast training and evaluation

- `decision_episodes/forecast_models.py`: `Encoder.fit/transform` learn FIT-only
  input transforms; `fit_model` fits Ridge/logistic or boosted regressors/classifier
  and CAL-only adjustment; `ForecastModel.predict` returns direction probability
  and endpoint/up/down quantiles; `baseline_forecasts` makes simple comparisons.
- `decision_episodes/forecast_metrics.py`: `score` computes direction/error/band
  metrics; `conditions` defines past-only subgroups; `weekly_difference_ci`
  resamples calendar-week blocks; `development_gate` applies frozen criteria.
- `decision_episodes/forecast_research.py`: `lock_request` freezes input/code/spec;
  `load_data` verifies development-only matrices; `cell_inputs` defines FIT/CAL/VAL
  slices; `run_research` runs bounded resumable comparisons; `save_cell` persists
  predictions/models; `summarize` reports all candidates; `inspect_research`
  verifies saved evidence without fitting or unpickling models.
- `services/market_prediction_research.py`: run/inspect command; no MT5/P2 access.
  The above module paths are relative to `src/trading_app/`.
- `tests/test_market_prediction_research.py`:25 offline tests for arithmetic,
  training/calibration isolation, encodings, chronology, frozen settings, file
  integrity, concurrency and completed-run no-refit behavior.
- `docs/p1_market_prediction_research.md`: teaching guide, frozen criteria,
  exact commands, verified real scores, limitations and proposed Phase2.5.
- `docs/p1_market_prediction_plan.md`: Phase1 and2.1–2.4 complete; one bounded
  recency revision next; final evaluation/rolling forecasts/trading still pending.
  Shared handoff/commands/research plan record this evidence. No .env change.

## October 25: P1 prediction-first data assembly

- `src/trading_app/decision_episodes/forecast_features.py`: `feature_schema`,
  `chart_inputs`, `setup_inputs` define969 inputs and causal as-of joins; labels
  have no route into these input-building functions.
- `src/trading_app/decision_episodes/forecast_dataset.py`: `checked_rows` validates
  bound component payloads; `targets` converts price-only answers; `admit` prevents
  horizon overlap across roles; `build_forecast_dataset` publishes separate
  monthly feature/target/admission matrices; `inspect_forecast_dataset` verifies.
- `src/trading_app/services/market_prediction_dataset.py`: build/inspect CLI;
  explicit defaults for existing P1 components, never a terminal/Telegram reader.
- `tests/test_market_prediction_dataset.py`: synthetic/manual math, source
  isolation, missingness, leakage/chronology, corruption, persistence and CLI tests.
- `docs/p1_market_prediction_plan.md`: active finite prediction-first phases,
  relation to September roadmap, experiment budget and final-test limitations.
- `docs/p1_market_prediction_dataset.md`: data schema, commands, teaching/results.

## October 24: Windows Task Scheduler integration

- `services/p2_exit_holdout_task.py`: project-specific task name/XML, current-user
  least-privilege installation, ownership verification, lifecycle commands and
  hidden worker with two rotating local logs.
- `services/p2_exit_holdout_auto.py`: research scheduler metadata supports Windows
  tasks and clears the former Codex automation id.
- `services/p2_exit_holdout.py`: Windows-aware status/presentation only; sealed
  research evaluator remains unchanged.
- `tests/test_p2_exit_holdout_task.py`: 14 task-definition/ownership/lifecycle tests.
- `docs/p2_exit_holdout_auto.md`: canonical Windows collector instructions.
- Ignored holdout workspace `windows_task.xml`, `windows_task.log`,
  `windows_task.previous.log`: local definition and bounded console logs.
- `data/p2/holdout_windows_task_tests.log`: 194-test regression result.

## October 24: automatic holdout collection

- `src/trading_app/services/p2_exit_holdout_auto.py`: exact-path MT5 process check,
  bounded singleton tick and separate research enable/disable/status controls.
- `src/trading_app/services/p2_exit_holdout.py`: optional worker process-presence
  recheck; scheduler status and presentation overlay preserving frozen evaluator.
- `tests/test_p2_exit_holdout_auto.py`: 14 offline auto-collection/isolation tests.
- `docs/p2_exit_holdout_auto.md`: schedule requirements, status/disable commands,
  actual collection results and phase placement.
- Ignored holdout workspace `automation.json` and `automation_status.json`: local
  research-only control and last tick. `data/p2/holdout_auto_tests.log`: 180 tests.

## October 24: Phase 4.2 collection operations

- `src/trading_app/services/p2_exit_holdout.py`: `operational_status` reports
  backlog/readiness without native calls; `save_attempt` persists sanitized
  diagnostics; `download` checks demo health before spawning and preserves worker
  causes, checkpoints and isolation on failure/interrupt/timeout.
- `tests/test_p2_exit_holdout_operations.py`: 13 offline orchestration scenarios,
  including failed launch, retry, timeout, interrupt, changing demo health, budget
  exhaustion and no evaluation/native call from status.
- `docs/p2_exit_holdout_operations.md`: result, limitations and operator commands.
- Ignored `data/p2/research/exit_holdout_v2/collection_attempt.json`: last operational
  attempt, separate from sealed research inputs. `data/p2/holdout_operations_tests.log`
  records the 166-test regression result. Report remains under reports/exit_holdout.

## October 23: finite three-group capacity

`p2/demo/group_capacity.py` now stages a finite count and refuses to replace an
adopted policy under a running controller. `services/p2_group_capacity.py` accepts
`--max-groups` (default 3). `native_groups.py`, `group_reservations.py`, and
`controller.py` enforce/report that count while retaining existing funding checks.
`tests/test_p2_three_groups.py` tests three groups, fourth rejection, slot release,
partial groups, repeated EXTRA and safe replacement of an unadopted policy.


## October 23: capacity and deleted-source binding

- `p2/demo/group_capacity.py`: signed count-only policy staging and idempotent
  next-session reservation generation, preserving active/pending/unknown exposure.
- `services/p2_group_capacity.py`: no-order staging command.
- `p2/demo/group_reservations.py`, `native_groups.py`, `concurrency.py`: optional
  no-count-cap mode while preserving risk/margin/ownership controls.
- `p2/demo/workflow_binding.py`, `workflow_execution.py`: native-owned deleted
  source identity, exact replies/baskets and conditional exits without deleted text.
- `p2/demo/entry_context.py`, `provisional.py`, `linked_entries.py`: deletion
  chronology barriers and separation of management identity from entry inference.
- `p2/demo/controller.py`: deletion-safe executed validation proof and capacity status.
- `tests/test_p2_group_capacity_deleted.py`: full sequence, migration, manual
  exclusion, ambiguity, funding and staging tests.
- `docs/p2_group_capacity_deleted_linking.md`: scope, results, commands and limits.


`p2/demo/engine.py::verified_unsent_partial` verifies known partial ownership and
unsent proof before concurrent admission; it does not change the group cap.
`tests/test_p2_partial_admission.py` tests consecutive/EXTRA entries, group limits,
restart, targeted closes, uncertain first fills and hidden second attempts.
`docs/p2_partial_admission.md` documents behavior and remaining linking limitations.


`p2/demo/engine.py` now retains confirmed slippage as a warning and continues
second-allocation validation. `tests/test_p2_slippage_continuation.py` covers the
observed 0.119 case, full controller lifecycle, funding changes, acknowledgement
loss and legacy partial records. `docs/p2_slippage_continuation.md` records behavior,
testing and restart requirements. No risk-setting file changed.


`data/p2/reports/open_new_sell_20261023.json` is an ignored private read-only incident
summary: recognized OPEN, first fill, skipped second leg, and later source-binding
block. No runtime source files changed during this inspection.


## Manual coexistence additions

- `p2/demo/manual_exposure.py`: signed policy validation; classify manual tickets
  without adopting them; broker-derived gross risk and margin observations.
- `services/p2_manual_trades.py`: no-order, locked, account-bound policy enablement.
- `p2/demo/account_movements.py`: reconcile verified manual trade events during runs.
- `p2/demo/native_groups.py`, `group_reservations.py`, `equity_stop.py`,
  `amendment_risk.py`: include manual exposure in existing funding/stop checks.
- `p2/demo/native_broker.py`, `engine.py`, `run_control.py`, `controller.py`:
  pre-send funding rechecks, recovery isolation and manual exposure status.
- `tests/test_p2_manual_exposure.py`: controller, pending, ownership, funding,
  manual history and no-order activation regression tests.
- `docs/p2_manual_trade_coexistence.md`: behavior, limits, commands and results.


## Owned-exposure restart recovery

- `src/trading_app/p2/demo/run_control.py`: recover_owned_exposure verifies
  existing positions/pending orders before clearing a halt without submitting.
- `tests/test_p2_open_recovery.py`: overlap, management after recovery, pending
  activation, duplicate prevention, ownership/protection and uncertainty checks.
- `docs/p2_open_position_recovery.md`: failure explanation, commands and results.
- `docs/p2_project_start_commands.md`: revised recovery instructions.


## Stale-quote recovery files

- `p2/demo/quote_guard.py`: read-only bounded retry and snapshot-age validation.
- `p2/demo/provisional.py`: refresh after parent/context resolution before OPEN/EXTRA preview.
- `p2/demo/engine.py`: preflight and unsent-allocation retry with original deadlines.
- `p2/demo/controller.py`: persist preflight rejection evidence in decision diagnostics.
- `tests/test_p2_stale_preflight.py`: full streams, overlap, management and failure cases.
- `docs/p2_stale_quote_retry.md`: behaviour, test commands/results and activation limits.


## October 23: explicit EXTRA independent-entry repair (Phase 2.3b/c/f)

Standalone OPEN EXTRA BUY/SELL can proceed through ordinary independent-group
admission when the latest previous signal did not open. Valid parents retain
ADDON lineage. Later details and management remain bound to the new allocations;
unknown explicit replies, ownership/approval faults and hedge-without-parent
cases do not inherit this fallback. Risk settings and running controller unchanged.
See [p2_extra_independent_entry.md](p2_extra_independent_entry.md) for behaviour,
regressions, commands and operator-controlled activation. The old process must
be deliberately restarted later to load this code; no restart was performed.
Ten-day acceptance and the Phase 3/4 research/holdout plan remain unchanged.

Verification: 243 passing regression tests plus a private 16-message sequence
replay with simulated external adapters. No real/demo broker orders were sent.


## October 23: reserved holdout acquisition/evaluator (Phase 4.2)

- `src/trading_app/p2/exit_holdout.py`: frozen source/model binding, isolated
  register/inspect/collect, fixed label assembly, criteria verdict, single-use
  evaluate and report publishing. No model refits or order adapters.
- `src/trading_app/services/p2_exit_holdout.py`: CLI, finite read-only MT5 child,
  demo-health guard, timeout limited to its own process.
- `tests/test_p2_exit_holdout.py`: 23 synthetic collection/integrity/evaluation tests.
- `docs/p2_exit_holdout.md`: measured results, commands, limitations, phase map.
- Ignored `data/p2/research/exit_holdout_v2/`: fixed registration, collection
  checkpoints/pages, eventual evaluation receipt/result.
- Ignored `data/p2/reports/exit_holdout/`: local HTML/JSON status/result.

Tooling complete; actual future acquisition/evaluation pending. No new fits, risk
changes, environment variables or scheduler. Existing runtime files unchanged.

## October 23: bounded offline model fitting (Phase4.1)

- `src/trading_app/p2/exit_training.py`: durable fixed-slot `build`, `fit_one`,
  JSON-state `predict`, validation `choose`, first-close `compare`, paired
  date-cluster summaries and `publish`. No trading adapter imported.
- `src/trading_app/services/p2_exit_training.py`: offline run/status and diagnostics.
- `tests/test_p2_exit_training.py`:18synthetic budget, interrupt, cache, leakage,
  shared-cohort, cost/runner arithmetic and artifact-integrity tests.
- `docs/p2_exit_training.md`: actual fit results, limitations, commands/phase map.
- Ignored `data/p2/research/exit_training_v2/`: fit ledger, JSON model states,
  selection seal, predictions, policy decisions and final report.
- Ignored `data/p2/reports/exit_training/`: HTML/JSON owner report.

Twelve fits completed; no model promoted. Phase4.2 future acquisition/evaluation
is next. Runtime/risk/broker presets unchanged; original frozen registration
files are preserved. No additional dependencies or environment variables.

## October 23: frozen exit experiment (Phase 3.2)

- `docs/p2_exit_experiment_protocol.json`: fixed features, two families/twelve fit
  slots, selection, cost stresses and future evaluation rules.
- `src/trading_app/p2/exit_experiment.py`: source/hash/chronology audits, copied
  split-preserving dataset (`assemble`), immutable `register`/`verify`, report
  `publish`; no broker/Telegram/fitting clients.
- `src/trading_app/services/p2_exit_experiment.py`: register/status CLI.
- `tests/test_p2_exit_experiment.py`:17 synthetic integrity/leakage/isolation tests.
- `docs/p2_exit_experiment.md`: measured results, limitations, commands, phase map.
- Ignored `data/p2/research/exit_experiment_v2/`: frozen manifest/digest, protocol,
  fit plan and row copies. Ignored `data/p2/reports/exit_experiment/`: HTML/JSON.

Phase3.2 registration complete; Phase4.1 bounded training is next. New experiment
has zero fits and no execution eligibility. Existing demo code/settings unchanged.

## Quick start/stop instructions

Use [p2_project_start_commands.md](p2_project_start_commands.md) for the concise
VS Code/PowerShell guide: setup, one continuous controller, status in a second
terminal, graceful stop, normal restart, saved-halt recovery and flat-account
shutdown. This is the primary daily command reference; longer historical notes
below remain implementation history. Commands were checked against the CLI;
no trading commands were executed and no runtime/settings changes were made.


## October 23: balance/history snapshot race repair (Phase 2.3 reliability)

The native adapter now retries an inconsistent full read-only account snapshot
up to three times and compares balance plus structural position/pending state
before returning. This covers TP/SL/break-even closures and pending fills between
reads; it never retries order submission. Persistent discrepancies, uncertain
execution and account identity faults remain blocked. Local numeric mismatch
records are saved in ignored native.snapshot-check.json; diagnostic write failure
does not halt a recovered read. Signed risk settings and broker presets are unchanged.

Implementation, tests, file responsibilities and exact owner-controlled recovery/
restart commands: [p2_balance_snapshot_recovery.md](p2_balance_snapshot_recovery.md).
No trading was started/stopped/restarted and no actual orders or ledger recovery
were performed. Existing saved halts are not automatically removed. A running
process needs an owner-controlled reload. Ten-day Phase 2.1-2.2 acceptance remains;
Phase 3.2 ML protocol work is still next, with MetaApi after the agreed observation
period and separate migration tests. This repair does not reset collected days.


Validation completed: 14/14 snapshot-race tests, 16/16 full controller-stream
checks, 104/104 related broker/accounting/pending/recovery/report-tooling checks,
and 202/202 fixed acceptance cases (workflow-acceptance-13). Final-source saved
week replay: 780 messages, 160/160 reviewed expectations passed, 620 unlabelled,
zero halts. The replay uses synthetic quotes/fills and is not profit evidence.
Startup acceptance/source-digest validation passed. All orders were simulated.
Operational acceptance and real runtime observation remain pending.


## October 22: executable-quote refresh and contextual re-entry repair (Phase 2.3b/c/f)

New market entries validate the refreshed executable quote against the original
channel entry bounds (existing 2-unit limit), protection, sizing and funding.
The 0.10 intermediate-quote movement rejection no longer blocks these requests;
the signed broker execution/slippage tolerance remains unchanged. Persisted
submitted prices distinguish pre-send movement from actual fill slippage.
Proven-unsent quote refreshes use the existing receipt/publication deadline,
not a three-attempt cutoff; uncertain sends are never repeated. Exact ENTER AGAIN
uses a unique recent complete source and its own trade identity, with reply-bound
management and duplicate protection. Missing, changed, old or wrong-channel
context is blocked explicitly. No risk setting, approval, ledger migration or
.env broker preset change is needed. No trading was stopped, started or restarted.

See [p2_entry_refresh.md](p2_entry_refresh.md) for implementation, tests, limitations
and exact owner-controlled reload/status/recovery commands. The running process
must be deliberately reloaded by its owner to use this code; old skipped messages
are not replayed. Private incident wording and reports remain under ignored data/p2.

This is Phase 2.3b/c/f maintenance. Phase 2.1-2.2 ten-trading-day acceptance remains.
Phase 3.2 ML experiment protocol and later bounded Phase 4 fitting remain next;
no predictive model is enabled. MetaApi follows the ten-day run with separate
migration validation. Do not label the complete product or all possible failures
as verified by these regression tests.


Final-source acceptance: 187/187 matrix cases passed (workflow-acceptance-12),
780-message week replay passed all 160 reviewed expectations with zero halts.
The startup acceptance/source-digest check passed. Operational acceptance remains
pending; this is not an assertion that the owner-run process has loaded the fix.


## October 22: explicit entry-stop repair (Phase 2.3b/c/f)

An explicit move-SL-to-entry command following a TP1 claim now protects the linked
still-open allocations without inventing a TP1-closed prerequisite. An actual
close-TP1-then-protect command still requires confirmed closure first. Missing
reply references and rejected newer entries cannot retarget an older open trade;
frozen operations now retain the precise source_reason diagnostic.

See [p2_explicit_entry_stop.md](p2_explicit_entry_stop.md) for behavior, source/test
files, verification results, private replay command and owner-controlled reload
instructions. Risk policy, sizing, approvals and broker presets are unchanged.
No trading stop/start/restart or real orders were performed. The existing running
process is not claimed to have loaded this repair; a deliberate owner reload is
needed. No old instruction is replayed on open positions.

Phase 2.1-2.2 ten-day operational acceptance remains; next research is Phase 3.2's
frozen ML protocol, then bounded Phase 4 fits. MetaApi stays after the ten-day run
with separate migration validation. This repair is not an ML implementation.

Verification:225 distinct selected tests passed across the main run and focused
rerun. The 165-message saved-day fake replay had zero halts and five repaired
explicit entry-stop messages with confirmed amendments. Two source-reference
blocks were retained deliberately; see the focused document for their causes.

## October 22: approved equity90 / cap32 stop policy (Phase 2.3c/f)

The owner approved `EQUITY90_SL32_V1`: keep provider SL when projected loss
across the signal's two allocations is at most 90% of current equity; otherwise
cap loss-side distance to 32 price units. No skip at30. Existing equity lot tiers,
two-group limit, provisional SL20/TP1 5/TP2 10, and funding/ownership checks stay.
This explicitly supersedes older SL20/skip30 instructions for the migrated demo
configuration. It is not an ML policy or proof of profitability.

Numeric SL and later-details amendments use the same policy. Unchanged SL/TP
instructions complete without native sends. A rejected invalid-price signal now
blocks an unscoped close from falling back to an older trade. Exact behavior,
files, test commands, one-time configuration and daily start/status/stop/recovery:
[p2_equity_stop_policy.md](p2_equity_stop_policy.md).

The owner authorized stopping, applying settings without orders, and leaving
stopped. Do not restart trading on their behalf. Private deployment evidence and
channel text stay local. Phase2.1-2.2 ten-day acceptance remains; next ML work is
Phase3.2's frozen protocol, then bounded Phase4 fits. MetaApi follows the ten-day
acceptance with separate migration tests. No .env or broker presets changed.

Validation and activation completed:229 focused regression tests passed;
source-matched acceptance170/170 passed (overlaps with focused tests, not an
additional170 unique tests). Saved-week replay processed780 messages with0halts;
160/160 reviewed expectations passed,620 remain unlabelled. All test orders were
fake. Approved no-order migration returned P2_SETTINGS_APPLIED. Exactly one
Settings field changed:the stop-policy marker. Signed approval/concurrency
bindings match; sizing and maxgroups are unchanged. Controller left STOPPED,
orders disabled, no saved halt, and read-only broker inspection found no open
positions/pending orders at that check. No restart or actual orders performed.


## October 22: plan-only MetaApi sequencing

`docs/p2_delivery_roadmap.md` and `docs/p2_plan.md` now specify completion of the
local ten-day demo acceptance before Phase 7 MetaApi integration and separate
migration testing. No adapter, runtime function or command was added. Current
ML preparation evidence is in `docs/p2_exit_extension.md`; the earlier closed
model experiment is in `docs/p2_exit_baselines.md`. Remaining linking/entry-stop
repairs are planned but wait for a subsequent owner implementation request.


## October 21: approved conditional-close deadline implemented (Phase 2.3f)

Supersedes the earlier pending-decision notice below. The owner approved waiting
up to five minutes after publication for an accepted conditional close. Binding
now stores each operation's immutable deadline using the existing 300-second
signal window. Initial processing validation remains 10 seconds; immediate closes
and SL/TP amendments retain their short deadlines. Duplicates do not extend time,
old frozen plans are not revived, and restart/source-change cancellation remains.
No risk setting, .env broker preset, approval, actual position or halt was changed.
No trading was started or restarted.

141 distinct selected tests passed across the main run and focused reruns.
Final private full-day replay: 165 messages, 22 simulated allocations, 30 management
requests, zero halts andzero actual orders. The early entry-or-better close now
completed. The unchanged group cap still rejects entries; some later instructions
have no owned target. These are workflow tests, not a profit/readiness guarantee.
The earlier replay inherited a 10-second fixture window and is superseded by the
final replay using 300 seconds. See `docs/p2_management_precision_fix.md` for
scope, verification details, limitations, file roles and exact no-order commands.
Private artifacts stay local: `data/p2/reports/conditional_exit_day_final/`.
Next: owner-authorized reconciliation/restart, then operational evidence for
Phases 2.1-2.2. Phase 3 ML remains separate; this turn adds no predictive model.


## October 21: management precision repair (Phase 2.3f)

Native price representation is normalized to the broker tick grid only within
binary floating-point residue; genuine off-grid channel prices remain rejected.
TP1 runner protection, native confirmation and management binding now share that
representation. Typed preflight proof keeps an unsent validation rejection from
terminating later management; uncertain sends still halt without resubmission.
331 distinct tests pass across the main run and focused reruns, including9 new
precision regressions. Full saved-day replay:165 messages,
24 fake allocations,32 fake management requests,zero halts; no real orders.
Around-entry recognition works, but its current10-second conditional lifetime
expired before a later price return. Extension to the existing5-minute signal
window is awaiting the owner's answer; no settings changed. Runtime repair is
not a claim of completed ten-day operational acceptance or resolution of every
blocked message. No controller restart, recovery, trade or risk-setting change.
Private audit/account/message artifacts remain local and excluded from commits.
Details and commands: [p2_management_precision_fix.md](p2_management_precision_fix.md).
Read-only status: `python -m trading_app.services.p2_demo_run status`.
Focused tests: `python -m unittest discover -s tests -p test_p2_management_precision.py -v`.


## October 21: actual-trade/message audit — new operational blocker

Read-only broker snapshot23:14 Dhaka: two TP2 SELL allocations remain open,
both SLs not at entry. Ten closed allocations today:5wins/2losses/3flat;
realized-$16.76. Pair17610 lost-$54.24 after17611 AROUND ENTRY was blocked by
old grammar7. Price opportunities at actual entry existed later; fills hypothetical.
At18:15:25 auto-runner protection crashed with P2_MANAGEMENT_PRICE_STEP:
4139.4890000000005 was rejected against0.001 tick step. Confirmed stack and
Decimal reproduction. No controller process; fresh history165messages includes
128after live journal stopped, including explicit TP2close17624 at18:25:50.
Phase2.3f operational blocker reopened; fix normalization/unsent-error continuity
before claiming readiness. Existing39f628f changes were not loaded by this run.
No code/risk changes, orders, recovery or restart in this audit.
See [p2_trade_message_audit_20261021.md](p2_trade_message_audit_20261021.md).
Report: data/p2/reports/trade_message_audit_20261021/index.html.
View: `Start-Process ".\data\p2\reports\trade_message_audit_20261021\index.html"`.


## P2 October21: remaining workflow repair files

- p2/demo/workflow_execution.py: causal latest-entry binding and frozen management reply aliases.
- p2/demo/native_broker.py: current verified pending-fill ownership in snapshots.
- p2/demo/engine.py: proven-unsent invalid limits skip without halting; explicit exhausted quote reason.
- p2/signals/workflow.py and workflow_phrases.py: explicit entry-stop directive and approved AROUND ENTRY semantics.
- tests/p2_replay_pending.py: fake pending placement/activation/cancellation/expiry API.
- tests/test_p2_remaining_workflow.py and test_p2_pending_sequences.py:18 new controller cases.
- tests/replay_p2_channel_sequence.py and replay_p2_week_sequence.py: pending/diagnostic flags and source-publication timing.
- docs/p2_remaining_workflow_fixes.md:252-test and780-message results, remaining cases and commands.
No new production settings or .env variables.


## October 21: saved-week controller testing (Phase 2.3f)

Completed 780 saved VIP messages from October 12-16 with 1,228,458 loaded broker
ticks: 114 simulated allocations, 94 message-time management requests, zero
halted message rows. The 35-message October 20 incident completed normally and
with four injected final no-send rejections: 8 allocations/no halt in both.
Five harness tests passed; fixed nested quote reads replaying older test ticks.
Continuity is demonstrated, NOT complete instruction acceptance: 91 reviewed
management messages partial/blocked; 10 missing/ambiguous parents; one OPEN
unfilled after quote checks. Pending activation is excluded. Bulk monitoring
is event-driven; receipts/fills assumed. No real P&L or ML conclusion.
No real orders, controller start/stop/restart, risk or .env changes this task.
Retry repair deab2bf still needs owner-approved process reload. Next execution
work: inspect unresolved references/conditions against trade state and test
pending-enabled sequences. 2.1-2.2 ten-day acceptance remains; research next is
3.2 fixed protocol, then conditional Phase 4 model comparison.

Changed test helpers: tests/replay_p2_channel_sequence.py (chronology/monitoring),
tests/replay_p2_week_sequence.py (saved sources, native rejection injection),
tests/test_p2_saved_sequence_replay.py (five regressions). No runtime code changed.
Commands (VS Code terminal with venv/Scripts/python.exe):
```powershell
python -m unittest discover -s tests -p test_p2_saved_sequence_replay.py -v
python tests/replay_p2_week_sequence.py --fast-storage
python tests/replay_p2_week_sequence.py --incident
python tests/replay_p2_week_sequence.py --incident --inject-no-send
Start-Process ".\data\p2\reports\quote_retry_week\index.html"
```
Private source data must be present. Fast-storage omits healthy no-op polls and
fsync only inside temporary fixtures; normal incident runs retain both.
Detailed results, unresolved cases, file purposes and failure meanings:
[p2_saved_week_execution_test.md](p2_saved_week_execution_test.md).


## October 21: first-order quote retry repaired (Phase 2.3e/f)

Fixed the 01:43 Dhaka OPEN/late-details incident: a proven-unsent first order now
uses the existing three-attempt quote-refresh bound instead of abandoning the
pair immediately. Both unused reservations can be atomically rebound; original
sizing, deadlines, targets/lineage and risk limits remain enforced. Normal retry
ineligibility skips without a halt; ambiguous sends still stop, never blindly
resend. Explicit flat-account recovery handles an interrupted unsent refresh.
Controller decisions now expose the actual skip reason instead of SETTLED alone.
240 distinct automated tests passed (13 new; fake transport/native boundaries).
Incident wording/prices, consecutive/overlapping OPEN/EXTRA/details, SL/TP updates,
closes, duplicate delivery, exhaustion, uncertain acknowledgements and recovery
were exercised. No real orders, restart, stop, recovery command or risk/.env
changes were performed. The running controller has NOT loaded this fix; ask the
owner before stopping/restarting it. Do not replay the old missed signal.
Modified functions: Engine.execute, NativeGroups.refresh_unsent,
recover_halt, DemoController.execute_entry; new tests/test_p2_quote_retry.py.
Test: python -m unittest discover -s tests -p test_p2_quote_retry.py -v
Read-only status: python -m trading_app.services.p2_demo_run status
Details, exact operator commands and limitations: [p2_first_quote_retry.md](p2_first_quote_retry.md).
Next: owner-approved reload and observation. 2.1-2.2 ten-day acceptance remains;
research next stays Phase 3.2 fixed protocol/later untouched evaluation, then
conditional Phase 4 model fitting. No claim that every future signal will fill.


## October 21: Phase 3.2 extension completed - READY_FOR_PROTOCOL

Built a separate, bounded broker-data extension for October 14 at 00:10 through
October 20 at 00:10 Dhaka (exclusive end). Its read-only worker, API allowlist,
checkpoints and passive demo-health guard do not modify trading behavior.
Actually queried all 1,728 intervals: 1,060,600 ticks, 5,691 distinct candles,
15,772,975 compressed bytes; 42 new broker-only setups, 293 decision rows,
284 resolved and nine censored gross proxy labels. These are not account profits.
All six exploratory sample floors pass. Training pre/post-TP1 counts remain
30/17 and validation 11/6. Development evaluation now has 41/30 resolved setups;
post-TP1 rose from five to 30. Original hashes, boundaries and exclusions were
preserved. This inspected extension is not an untouched model test.
82 distinct tests passed: 80-test regression plus final 18-test suite containing
two additional tests; overlap counted once. Initial sandbox fixture access failed;
actual offline test runs passed outside the sandbox. No model fits or research orders.
The demo remained healthy at 01:42 Dhaka, with one open position, enabled orders,
no last_error and unchanged settings digest. No demo start/stop/recovery, risk or
.env changes. Both broker alternatives and unrelated P1 work/next step preserved.
This completes the bounded Phase 3.2 extension. NEXT: finish Phase 3.2's fixed
model/cost/evaluation protocol and later untouched interval, then Phase 4 fitting
(maximum two families/12 fits). No automatic extra data extension. Operational
2.1-2.2 acceptance and conditional Phases 5-9 remain separate.
New functions: p2/exit_extension.py register, inspect, BudgetSource, collect,
build and merge_capacity; services/p2_exit_extension.py CLI, ReadOnlyMT5 and
passive demo_health. Protocol and 18 focused tests are new.
Full phase table, results and exact research/demo commands:
[p2_exit_extension.md](p2_exit_extension.md).
Report: data/p2/reports/exit_extension/index.html.
Saved-data commands: python -m trading_app.services.p2_exit_extension status
and python -m trading_app.services.p2_exit_extension build.
The bounded collection uses collect --batches 144 with the documented terminal
path. Existing demo commands are unchanged; do not start a second controller.


## October 20: EXTRA/latest-details linking repaired and verified

Implemented causal same-channel entry anchors (entry_context.latest), latest
owned-original selection for unscoped EXTRA, and latest-short-call detail binding
in provisional.parent/detail_target. Explicit replies/detail aliases win. A
rejected newer call never redirects details to an older trade; closed targets
never reopen. Existing two-group/lot/SL policy and settings stay unchanged.

491 distinct tests passed (489 broad,16 final focused; overlaps counted once).
Full35-message real-text/broker-tick replay:8 simulated allocations,0halts;17522
now resolves but reaches the existing group cap,17525 is CALL_NOT_EXECUTED.
Separate capacity-available9-message replay:4 allocations,2 EXTRA amendments,
0halts. No actual orders or controller start. Saved status remains historical
STOPPED/READY_TO_START. Phase2.3b/c/f linking repair;2.1-2.2 acceptance remains.
Next: owner-started operational observation; Phase3 research stays separate.
Unknown/conflicting/stale ambiguous references still cannot authorize guessing.
Functions, commands, exact limitations and results:
[p2_extra_detail_linking.md](p2_extra_detail_linking.md).
Report:data/p2/reports/entry_linking/index.html.


## October 20: supervised receive-loop verification and stale-close repair

474 distinct execution tests passed, including14 new scenarios through the
production supervisor, recorder receive loop, controller, workflow, engine and
native adapter, with simulated Telegram/MT5 APIs. Found/fixed a stale dependency:
an unsent pre-fill close no longer blocks new entry after a later full close of
the same allocations is verified in broker history. Partial/unrelated closes
still block. Ten-cycle/40-allocation lifecycle also passed. No actual orders,
controller start, risk/settings changes or additional recovery in this turn.
Read-only status retained the earlier STOPPED/READY_TO_START snapshot.

Remaining: ambiguous EXTRA-parent/details links; queued pre-fill closes are not
retroactive; uncertain sends and disk failures still stop execution. Existing
two-group cap unchanged. Phase2.3c/e/f maintenance;2.1-2.2 operational acceptance
and separate Phase3 research remain. Test functions, commands and evidence:
[p2_controller_stream_verification.md](p2_controller_stream_verification.md).
Report:data/p2/reports/controller_stream/index.html.


## October 20: real message bursts and actual DEMO broker test

Fixed bounded message variants and proven-before-send quote changes after a first
fill. Replayed 35 saved VIP messages against 17,664 broker ticks: eight simulated
allocations, no halt; capacity and ambiguous EXTRA/details skips remain explicit.
251 distinct automated tests passed. Actual separately tagged DEMO smoke test:
two 0.02-lot entries, two SL/TP amendments and two closes confirmed; balance
398.92 to398.20 USD (-0.72), no positions afterward. Read-only resume PASSED at
21:03Dhaka; continuous controller LEFT STOPPED. Settings unchanged; no migration
or repeat recovery needed. These are historical snapshots, not current status.

Phase2.3b/c/e/f maintenance;2.1-2.2 operational acceptance remains. Next execution
work: EXTRA/details association when several groups exist, with wrong-target
regressions. Phase3.2 bounded research extension stays separate. Exact commands,
changed functions, inspected artifacts, remaining skips and test limitations:
[p2_burst_sequence_verification.md](p2_burst_sequence_verification.md).


## October 20: second-allocation quote-refresh halt fixed

The 20:12 Dhaka OPEN GOLD SELLS filled allocation 1, then SL20 recalculation
changed allocation 2's reservation contract and raised P2_GROUP_REQUEST_CHANGED.
Fixed NativeGroups.refresh_unsent / NativeBroker.prepare_pair to rebind only a
verified never-attempted second leg under locks; sent requests and settings stay
unchanged. New moving-quote reproduction failed before the repair; 207 regression
tests passed afterward. Real read-only inspection and resume passed at20:42Dhaka:
21 historical attempts, zero open/pending, equity398.92, no orders sent. Latest
first allocation closed for-39.63; this is not today's total. Halt cleared;
controller LEFT STOPPED/READY_TO_START. Resume already run; owner can start ONE
controller with the standard run command. Do not repeat migrations.

Phase2.3e/f repair;2.1-2.2 operational acceptance and the separate3.2 bounded
research extension remain. Cause, exact commands, changed functions and test
coverage: [p2_group_quote_refresh_fix.md](p2_group_quote_refresh_fix.md).

## October 20: tie-order invariance research

- `src/trading_app/p2/exit_ties.py`: sufficient tie certificate and separately
  versioned path math; frozen input/split bindings and original-label checks.
- `src/trading_app/services/p2_exit_ties.py`: offline dataset/report command.
- `docs/p2_exit_ties_protocol.json`: frozen rules; no sorting/quote selection.
- `tests/test_p2_exit_ties.py`:14 tests, including exhaustive small-group orderings.
- `docs/p2_exit_ties.md`: result, finite next data block, commands and phase status.
- `data/p2/reports/exit_ties/`:ignored binding, separate decisions/outcomes/episodes,
  group diagnostics and JSON/HTML report.281 resolved comparisons; no profit claim.

## October 20: repeated lifecycle and fault verification

- `tests/test_p2_reliability_sequences.py`: five native-fake integration tests;
  repeated40-allocation lifecycle, history fallback/retry, monitoring recovery,
  durable uncertain-fill halt, restart and duplicate prevention.
- `tests/test_p2_acceptance_matrix.py`: corrected obsolete expected report version.
- `docs/p2_reliability_verification.md`: actual1,512-test result, covered scenarios,
  harness limitations, commands, operational limits and next phase.
- `data/p2/reliability_verified_summary.json`: ignored per-discovery coverage summary
  referencing five local test logs. No real broker calls; runtime code unchanged.

## October 20: Phase 3.2 activity split and censor diagnosis

- `src/trading_app/p2/exit_activity.py`: frozen availability-only partitions,
  verified snapshot input, first path-defect diagnosis, JSON/HTML report.
- `src/trading_app/services/p2_exit_activity.py`: offline CLI; no broker calls.
- `src/trading_app/p2/exit_capacity.py`: optional explicit partition boundaries;
  original default calendar split preserved.
- `docs/p2_exit_activity_protocol.json`: fixed activity split and sample floors.
- `tests/test_p2_exit_activity.py`: 8 focused tests, 31 with adjacent suites.
- `docs/p2_exit_activity.md`: actual results, phase status, commands and next step.
- `data/p2/reports/exit_activity/`: ignored binding/JSON/HTML artifacts. NOT_READY;
  53 same-millisecond quote conflicts and 3 gaps were first censor causes in
  56 flagged episodes. No prediction/financial conclusion follows.

## October 20: SL20/skip30 policy and expired-limit source repair

Owner confirmed: keep SL distances up to20, cap greater-than20/below30 to20,
and skip30 or more. New signed policy SL20_SKIP30_V1 replaces the old USD50
cap through the existing stopped/flat migration; equity tiers remain unchanged.
Market plans use executable quotes, LIMIT plans their limit price, later details
actual fills. TP targets remain unchanged. Oversized later details preserve the
already-open trade's protection. No automatic replay of today's rejected signals.

Phase2.3b/c/e/f: repaired verified expired/cancelled LIMIT source binding and
implemented/tested the distance policy. Three historical expired allocations in
two groups had no retained source; they must not block unrelated new messages.
Unknown history still blocks. 2.1-2.2 operational acceptance remains, and Phase3
causal dataset/protocol work remains separate. P1 is unchanged.

See [p2_stop_distance_policy.md](p2_stop_distance_policy.md) for exact boundaries,
changed files, commands and the final executed verification/activation result.
No .env changes. Do not mistake compiled code for the policy loaded by a running
process. Owner explicitly authorized stopping, migrating, then leaving stopped.

ACTUALLY RUN:166 regression tests passed;161/161 acceptance cases;780-message
replay160/160 reviewed,620unlabelled,0halts. Counts overlap; no profitability proof.
Owner-authorized stop and no-order migration completed18:36Dhaka:SL20_SKIP30_V1
and EQUITY_TIERS_V1 are now SAVED/APPLIED. Broker checkedUSD438.55 equity,0open,
0pending.20 historical requests unchanged; signed bindings verified. No halt
present, no orders sent, controller LEFT STOPPED. Account report refreshed.
Owner can run p2_demo_run run with the documented terminal path; do not repeat
migration. Status fields from the last stopped run remain historical until start.

## October 20: explicit provisional hedges (Phase 2.3b/e/f)

The retained October12 sequence contained an explicit SELL hedge while keeping
BUY positions open. Two implementation gaps are repaired: the opposite HOLD no
longer conflicts with the new hedge direction, and a directional OPEN + HEDGE
message can enter using the approved provisional protection before details arrive.
It requires a unique owned opposite original group (or an exact applicable reply).
Later details/TP1/TP2 closes stay bound to the hedge; original exposure is retained.
HOLD cancels its older unsent conditional close, but not an uncertain/failed send.
No direction is inferred from a hedge announcement alone. Sizing, group capacity,
funding and risk policy are unchanged; no production migration/start/stop/orders.

Next remaining2.3 work: reviewed two-week sequence coverage and demonstrated gaps;
this fixes a specific native execution case, not universal language coverage.
2.1-2.2 actual operational acceptance remains separate. Phase3 data/protocol work
can proceed alongside it;4 bounded ML,5shadow,6model demo,7hosting/API,8multi-user,
9real-money release remain as recorded. Phase1 implementation is complete.
See p2_provisional_entries.md for behavior, executed tests and limits, and
p2_demo_operator_guide.md for start/status/stop/recovery commands.

Changed demo/provisional.py (short_call,parent,handle): explicit hedge admission and durable HOLD. demo/linked_entries.py direction_conflict: separates retained side from entry side. demo/entry_dependencies.py check: honors confirmed revocation of unsent conditional exits. demo/controller.py status exposes EXPLICIT_HEDGE_V1. acceptance_matrix.py and provisional/linked-entry tests cover the sequence. Source paths are under src/trading_app/p2/.

ACTUALLY RUN:122 affected regression tests passed; workflow-acceptance-9
153/153 passed; saved-week780messages,160/160 reviewed expectations,620unlabelled,
0halt rows. Source-bound acceptance gate and diff checks passed. Counts overlap;
no actual orders/profitability result. Fingerprint:
6cfda4aacbc79c73a62ba249299859e8ddda952ec33ac9317e796082b4a94f26.
Status inspected12:09:15UTC:CONNECTED_IDLE,heartbeat0.6s,no error,0positions/
0pending,legacy0.02/USD50,no hedge-policy field. Historical snapshot; owner restart
is needed to load this code, and equity migration remains separate. No production
start/stop/resume/configure command was run. Logs: data/p2/hedge_*.log (ignored).


## October 20: reviewed short-call wording repaired (Phase 2.3a/b/f)

Inspected the saved October12-16 source and surrounding messages for32 rejected
rows containing action terms. Four explicit opening instructions were missed:
NOW OPEN GOLD SELLS, Open again gold sells, and OPEN calls preceded by the exact
reviewed lead-ins Anyways / New scalp. Grammar channel-workflow-6 now supports
these variants (both directions). Unknown conditions/negations remain whole-message
rejections. AGAIN means a new independent idea, not an implicit close or hedge;
existing two-group and broker checks still apply. Nine malformed/invalid contracts
and19 commentary/retrospective/unsupported claims remain non-executable.

The latest private expectation manifest is
`data/p2/reports/week_workflow_expectations_short_calls_20261020.json`:160 reviewed
messages,620 unlabelled out of780. This targeted review is NOT complete two-week
coverage. No source message bodies were added to Git. Tests verify short call ->
same-position details -> TP1 close/runner protection -> TP2 close, duplicate
receipts, next opposite entry, AGAIN while a group remains open, and capacity.

No trading start/stop, orders, configuration migration, risk, .env or P1 changes.
Saved status inspected11:52:36UTC:CONNECTED_IDLE,heartbeat age0.2s,no error,
0positions/0pending,old grammar5 and legacy0.02/USD50 settings. This is a snapshot.
The running process must be restarted by the owner to load grammar6; the approved
equity policy separately requires the stopped/flat migration in p2_equity_sizing.md.
Do not run a second controller. Operational commands: p2_demo_operator_guide.md.

Implemented now:2.3a interpretation repair,2.3b existing detail/reply linkage used,
2.3f regression coverage. Existing2.3c/d/e protection/management/concurrency remain.
Remaining2.3:available two-week reviewed sequence coverage and demonstrated gaps;
no claim of universal comprehension or full Phase2 completion.2.1-2.2 actual
10-active-day acceptance remains separate. Phase3.1/3.2 causal-data capacity and
protocol work can continue alongside observation; Phase4 bounded experiments,
5model shadow,6model demo,7hosting/API,8multi-user,9real-money release remain.
Phase1 pending-entry implementation is complete. No new ML fits or profit result.

ACTUALLY RUN:87 affected regression tests passed; final workflow-acceptance-8
143/143 passed; saved-week replay780messages,160/160 reviewed expectations,
620unlabelled,0halt rows. Matching source digest
`d8800a0f9ee86459a18bb5f06520591401a19f441d440bb248f3bef05a9d59c4`.
Source-bound acceptance gate and git diff --check passed. Counts overlap.
Week fake execution sent6 entry calls/4 management calls; many rows were blocked
by fixture capacity/risk. This is not a simulation of every signal's P&L or proof
that all780 messages were understood. No actual orders were sent.

Changed: signals/workflow.py understand (NOW/AGAIN); signals/workflow_phrases.py reviewed_clause (bounded lead-ins); demo/acceptance_matrix.py (four new cases); tests/test_p2_weekly_workflow.py (language negatives); tests/test_p2_provisional.py (native fake full sequence and simultaneous-group cap). All source modules are under src/trading_app/p2/.


## October 20: owner equity tiers and provider-stop update (implementation; migration not applied)

Implemented the approved inclusive equity tiers: per TP allocation0.01 below100;
0.02 from100;0.03 from600;0.04 from800;0.05 from1000;0.06 from1500;
0.08 from2000;0.10 from3000;0.12 from5000;0.15 from6000;0.18 from8000;
0.25 from10000USD. Two equal allocations per signal. Freeze selection for both
legs; future signals can downgrade; existing positions/history are unchanged.
New signed policy removes fixed USD50 stop cap and historical starting-equity
margin ceiling, retaining current broker funding/risk calculations, volume,
ownership, stop/freeze, freshness and two-group constraints. DOUBLE messages do
not multiply the tier. Owner explicitly chose temporary SL20/TP1 5/TP2 10 price
units for short OPEN calls; later details replace those same positions' levels.

Corrected blanket provisional-stop widening veto: validate the frozen detail
batch against all current/reserved/pending exposure and broker funding, repeat
after native preflight, and serialize amendment submission with entry admission.
Legacy signed settings still enforce their USD50 cap until migration. New
configure-approved EQUITY_TIERS_V1 path requires stopped/flat reconciliation,
preserves historical requests/halt and has signed crash rollback. No production
migration, resume, start/stop, real orders, .env edits, ML or P1 work occurred.
Observed saved controller heartbeat at11:23:15UTC was fresh, legacy0.02/USD50,
no error,0positions/0pending. This is a snapshot, not a guarantee of current state.

ACTUALLY RUN:197 affected regression tests; final139/139 fixed acceptance
cases;780 saved-week messages,128/128 reviewed expectations,652unlabelled,
0halts. Matching final source digests. New race/full dynamic sequence tests
passed; counts overlap. No measured profit or real-order conclusion.

Commands, changed functions, exact results and limitations:
[p2_equity_sizing.md](p2_equity_sizing.md). New offline command:
`python -m trading_app.services.p2_equity_sizing --equity 600`.
Full operator instructions: [p2_demo_operator_guide.md](p2_demo_operator_guide.md).

Phase2.3c/e/f sizing/protection slice implemented; full2.3 completion is NOT
claimed. Next remains full available two-week reviewed message expectations and
repairs for demonstrated interpretation/linking gaps. Current saved-week replay
has128 labelled expectations, not universal coverage of780messages or two weeks.
2.1-2.2 actual10-active-day operational review is separate; Phase3 data/protocol
work can run alongside it. No LLM is required for the known deterministic scope.
P1 dirty work and its latest recorded next step remain untouched.


## October 20: Phase 2.3 short-call provisional entries implemented

Owner requested immediate OPEN GOLD BUY/SELL, later detail amendments, and EXTRA
entries; no trading start or risk changes. Implemented PROVISIONAL_ENTRY_1 before
the full-envelope startup gate. Frozen provisional SL budget is approved total
risk / allowed groups less existing buffers; TP1/TP2 distances1R/2R. Approved
0.02 per target, two groups and USD50 cap unchanged. Later details bind to the
same owned group, exact replies first or unique non-intervened context; no second
entry or entry-distance test on an amendment. EXTRA requires an owned parent and
normal aggregate reservations. Stop widening remains rejected. Missing details
retain server protection; no invented timeout exit. Aliases preserve later close/
SL/TP replies. Durable source contract, detail mapping, per-leg native results,
duplicate/restart protection; uncertain sends still require reconciliation.

Code: demo/provisional.py (envelope,handle,detail_target,amend_details,restore_context),
controller routing/proof/status,engine provenance,workflow context/binding and
management_execution atomic SLTP amendment. Tests:test_p2_provisional.py. Fixed
acceptance matrix now126 cases/version6. Exact scope/commands/limits:
[p2_provisional_entries.md](p2_provisional_entries.md).

ACTUALLY RUN:178 affected regression tests passed; final21 provisional tests pass
(including two additional full-sequence/0.02 sizing cases);126/126 fixed offline
acceptance checks passed. Counts overlap. No actual orders, no profitability or
ML conclusion. Saved15:55Dhaka status CONNECTED_IDLE,no error,0 open/pending;
old process has no provisional_entry_policy field. Owner must stop/restart once
when ready to load changes. No agent start/stop/resume/settings/.env/P1 change.

Phases: this extends2.3a–f;2.1–2.2 operational observation must exercise it.
Next demo check is fresh short call -> protected fills -> linked details ->
management/EXTRA reconciliation.3 data quality/bounded4 ML remain separate;
5–6 conditional;7hosting/API,8multi-user,9real-money remain pending. Existing
current observation window/history is not reset by this implementation.

Final after context-read optimisation:56/56 focused tests pass;126/126 matrix
passes. Retained Oct12–16 replay:780 messages,128/128 reviewed expectations pass,
652 unlabelled,0 halted rows,4 fake entry calls and1 fake management call. Both
acceptance reports match source digest94dacdd6ec19b9ff94815541cea8f37226fd8d7b31ddf74cd4891e622afe7d00.
Many fake sequence entries remain capacity-blocked because the replay has no
market path/automatic TP hits; this is not a trading performance comparison.
The first slow replay was interrupted by the agent; a completed replay replaced
it after caching ledger snapshots once per context reconstruction. The initial
sandbox test invocation had temp-directory permission errors; tests were rerun
using an ignored workspace temporary directory. No broker actions were taken.

## October 20: prospective exit capacity

- `p2/exit_capacity.py::audit`:fixed chronological whole-setup partitions, embargo,
  causal join checks and per-stage independent resolved counts;no label-sign selection.
- `build/render`:verify existing snapshot hashes, report calendar-source coverage,
  censored population and shortfalls;write private HTML/JSON without fitting.
- `services/p2_exit_capacity.py`:offline report command,no broker/Telegram calls.
- `docs/p2_exit_capacity_protocol.json`:frozen exploratory floors/partitions/limits.
- `tests/test_p2_exit_capacity.py`:11 focused population/leakage/integrity tests.
- `docs/p2_exit_capacity.md`:actual completed acquisition,results,commands,next step.

## October 20: pinned prospective operational window

- `services/p2_demo_acceptance.py::begin_window/checked_window`: signed prospective
  start bound to account/settings/policy/release; repeat-safe, no reset/backdating.
- `build_once(..., current=True)`: separate report/observations, legacy preserved;
  current-release status checks and receipt-based selection.
- `p2/demo/acceptance.py::summarize`: optional receipt window and explicit legacy
  exposure checks; account-wide integrity validation remains.
- `tests/test_p2_acceptance_window.py`:15 tests for boundaries, repeats, restart,
  legacy preservation, exposure/faults, identity changes, tamper and read races.
- `docs/p2_current_observation_window.md`: actual start, commands and limitations.

## October 20: first-signal observation reporting

- `p2/demo/acceptance.py::inline_validation_ready`: strictly recognizes version-5
  inline waiting; counts observation without manufacturing enabled orders/fills.
- `p2/demo/health_timeline.py::observe`: distinct READY_FOR_SIGNAL_VALIDATION state.
- `services/p2_demo_acceptance.py`: shows readiness versus enabled orders and excludes
  controller snapshots with a different settings digest from healthy samples.
- `tests/test_p2_demo_acceptance.py`, `tests/test_p2_health_timeline.py`: readiness,
  version/staleness/blocker checks, transitions and read-only persistence tests.
- `docs/p2_observation_readiness_20261020.md`: implementation and actual evidence.

## October 19: same-signal validation and execution

- `p2/demo/coordinator.py::ShadowRecorder.check_rows`: shared read-only validation
  on persisted receipts; standalone shadow mode still sends no orders.
- `p2/demo/controller.py::persist_ready`: validate then execute the same eligible
  signal; persist complete batches before checking conflicting edits. Preserve
  validation evidence separately from the immutable final execution decision.
- `services/p2_demo_run.py`: accurate first-signal startup banner.
- `tests/test_p2_first_signal.py`: nine startup/failure/duplicate/restart cases.
  Updated controller, pending-native, migration and matrix-version assertions.
- `p2/demo/acceptance_matrix.py`: workflow-acceptance-5, including startup cases.
- [p2_first_signal_completion_20261019.md](p2_first_signal_completion_20261019.md):
  correction, test evidence, limits and phase status. The operator guide remains
  the single start/status/stop/restart reference. No new config keys.

## October 19: close-entry dependency and approved sizing migration

- `src/trading_app/p2/signals/compound.py::parts`: reviewed close prefix and a
  complete entry envelope, preserving original source identity.
- `src/trading_app/p2/demo/entry_dependencies.py::check`: confirms frozen required
  close targets from broker evidence before the next linked entry; no retry.
- `src/trading_app/p2/demo/settings_migration.py::migrate/rollback/guard`: flat-account
  read-only validation, signed backup/fence, current-binding migration with historical
  requests unchanged. Original halt preserved; no orders or trading start.
- `services/p2_demo_workflow.py`: configure-approved command under exclusive locks.
- `demo/controller.py`, `services/p2_demo_run.py`, parser/workflow: sequence integration,
  lot status, partial-migration startup fence; existing native sender remains sole sender.
- `tests/test_p2_entry_dependencies.py` (16) and `test_p2_settings_migration.py` (8):
  sequence, failure, duplicate/restart, settings/backup recovery, new-lot controller checks.
- Existing fixed acceptance matrix now 110 cases. Current instructions:
  [p2_demo_operator_guide.md](p2_demo_operator_guide.md); complete changes/results:
  [p2_workflow_completion_20261019.md](p2_workflow_completion_20261019.md).
- Ignored runtime `data/p2/demo/settings_migration.json`: signed transaction containing
  exact pre-change backups; never delete to bypass a migration or commit to Git.

## October 19: concurrent workflow implemented through 2.3f; activation pending

**Code/offline acceptance for the supported concurrent workflow is complete.
NOT YET ACTIVATED on the owner's account: the proposed two-group policy awaits
approval. No trading started, orders sent, original halt cleared or risk/size changed.**

2.3e now links explicit hedge/add-on context to a uniquely owned original parent,
retains that parent and persists both allocations' lineage/reservations. A bounded
prepare/adopt command preserves old journals and publishes a signed policy last.
2.3f: 86/86 fixed acceptance checks passed; all780 saved October12–16 messages
received fake execution decisions without halt/duplicate side effects;128/128
reviewed expectations passed,652 unlabelled. This is engineering evidence, not
market replay/profitability or guaranteed channel comprehension. The weekly harness
used invented quotes/receipts; it opened two fake pairs, with54 risk-limit skips.
408 affected regression tests passed; final linked14 and activation9 tests passed
(overlapping counts). No ML/P1 changes or new strategy conclusion.

Read-only MT5 preparation passed12:55:29UTC (18:55:29Dhaka): equity/balance438.55,
0positions/0pending,20tracked attempts. Original journals/halt unchanged; four
partial historical pairs settled only in copies. Existing management/pending policies
present. Proposed activation: max2groups,0.01lot per allocation,existing USD50
aggregate risk unchanged,one explicit child per original. Owner approval pending.

NEXT: owner approves/adopts the concrete policy, then current resume reconciliation
and one continuous demo start by the owner. Phase2.1–2.2 actual observation follows;
no further abstract build phase is inserted. Full results, limits, phase table and
file/function explanations: [p2_workflow_completion_20261019.md](p2_workflow_completion_20261019.md).
Clear single operating guide: [p2_demo_operator_guide.md](p2_demo_operator_guide.md).
Earlier notices below are historical and superseded where inconsistent.

New runtime files: `src/trading_app/p2/demo/linked_entries.py` (owned parent
resolution), `demo/workflow_activation.py` under the same P2 root (read-only proposal,
publish-last migration/current acceptance gate), `src/trading_app/services/p2_demo_workflow.py`
(bounded prepare/adopt/status), and `src/trading_app/services/p2_workflow_week_acceptance.py`
(full saved-message fake execution). New tests: `test_p2_linked_entries.py` and
`test_p2_workflow_activation.py`. Existing workflow/controller/engine/reservations/
concurrency/correction/acceptance files updated; full function map in the record.


## October 19: independent concurrent groups implemented, NOT activated

**NOT READY FOR THE FULL INTENDED DEMO WORKFLOW. Keep the controller stopped.**
Phase2.3e now supports independent concurrent market and LIMIT groups through the
real engine/native adapter, with account-wide reservations and existing risk cap.
2.3b–d management is tested across groups: older/newer replies, SL/TP changes,
runner protection and explicit baskets. Unknown/foreign exposure blocks entry.
Capacity rejection does not halt existing management; duplicates/restart do not
resend. Default remains one group; no owner settings/approvals/journals changed.

ACTUALLY RUN:345 affected fake-broker tests passed; the final new concurrency suite
passed18 tests (overlapping, not additive). No real broker/Telegram access, orders,
resume/start/stop, halt clearing, .env changes, ML fits or P1 work this turn.
NEXT2.3e: explicit hedge/add-on parent linkage/execution and safe signed-policy
adoption/migration. Then2.3f full overlapping-week acceptance;2.1–2.2 actual
operation only after readiness and explicit start authorization. No generic report
or further ML experiment substitutes for those remaining execution requirements.
Files/functions, exact commands, evidence and full subphase status:
[p2_concurrent_groups_20261019.md](p2_concurrent_groups_20261019.md).

New `p2/demo/concurrency.py` loads signed independent-group policies; engine,
native broker/groups and reservations enforce concurrent admission. Controller
status exposes effective group limit; session/recovery inspection load the policy.
New `tests/test_p2_concurrent_groups.py` covers18 integration/fault scenarios.
Module paths are under `src/trading_app/`; the record above maps each function.


## October 19, 17:55 Dhaka: actual recovery inspection PASSED

After the owner opened MT5, the bounded read-only check passed outside the sandbox
(the sandboxed attempt timed out). Broker snapshot: balance/equity USD438.55,
0 positions, 0 pending orders, 20 tracked attempts. Four historical partial pairs
were retired ONLY in temporary copies. Original journals unchanged, saved halt
still present, zero orders. `recovery-status` and the saved JSON were inspected;
no scratch directories remained. This is timestamped evidence, not live monitoring.

Phase 2.1–2.2 broker inspection is complete; production resume/start and observed
operational acceptance remain. Next, after explicit restart authorization: fresh
`p2_demo_run resume`, then a separate run only after recovery passes. No risk,
size, approval or .env changes. Earlier notes saying MT5 was unavailable describe
initial state, superseded by this check. Details/commands/phases:
[p2_recovery_inspection_20261019.md](p2_recovery_inspection_20261019.md).


## October 19: non-mutating recovery inspection implemented

Phase 2.1–2.2 now includes `p2_demo_account recovery-check` / `recovery-status`.
The existing recovery checks run on temporary ledger/approval copies; original
halts and journals remain unchanged. Native submission is forbidden. This is a
point-in-time diagnostic, not restart authorization. The existing `resume` can
still clear a halt after its own successful reconciliation.

ACTUALLY RUN: 79 affected fake-broker regression tests passed; new inspection
suite passed 12 tests including timeout cleanup (overlapping, not additive).
Saved controller status was inspected: October16 FAILED/HALTED, not current facts.
No MT5 process visible; real recovery-check awaits the owner's connected terminal.
No trading start, orders, halt clearing, risk/approval/.env change, ML fits or P1 work.
NEXT remains 2.1–2.2: actual read-only broker check, then observed operation after
explicit restart authorization. Full commands, failures, files and phase table:
[p2_recovery_inspection_20261019.md](p2_recovery_inspection_20261019.md).

New `src/trading_app/p2/demo/recovery_inspection.py`: isolated recovery checks,
source integrity, read-only native wrapper and safe diagnostic fields. Updated
`services/p2_demo_account.py` adds bounded inspection/status commands; new
`tests/test_p2_recovery_inspection.py` covers preservation, blockers and cleanup.
Runtime report: `data/p2/reports/demo_recovery_inspection.json` (ignored).


## October 19: supported workflow acceptance checkpoint complete

Phase 2.3f now has a repeatable 46-case offline acceptance matrix: 46 passed.
Three new combined sequences expose 17 expected/actual steps across correction,
SL/TP amendment, early close, waiting, restart and duplicate handling. Three
unsupported-instruction guard cases are explicitly distinguished from implemented
features. The focused acceptance/report suite also passed 15 tests (four new);
these overlap the matrix and are not 61 distinct tests.

No trading behavior, risk, size, approval or .env changes; no MT5/Telegram access,
orders, start/stop, halt reset, ML fit or P1 changes. Saved broker discrepancy is
still unreconciled; current exposure unknown. Weekly replay was not rerun.
NEXT: read-only broker reconciliation, then observed 2.1–2.2 operational acceptance
following an explicit start instruction. Offline completion is not broker acceptance.
Commands, changed functions, limits and full phase/subphase status:
[p2_sequence_acceptance_20261019.md](p2_sequence_acceptance_20261019.md).

Updated files: `p2/demo/acceptance_matrix.py` defines the fixed matrix, limits and
HTML traces; `services/p2_workflow_acceptance.py` gathers worker step traces;
`tests/test_p2_acceptance_sequences.py` covers three additional combined workflows;
`tests/test_p2_acceptance_matrix.py` checks inventory/version/escaping. Paths for
runtime modules are under `src/trading_app/`. The new implementation record above
contains command evidence and phase completion boundaries.


## October 19: actual-entry exit files

- `p2/signals/workflow_phrases.py::reviewed_clause`: distinguishes AT from AROUND;
  `workflow.py` now exposes grammar4.
- `p2/demo/exit_conditions.py::check_entry_quote`: fresh executable bid/ask versus
  frozen native fill; WAITING_CODES covers entry triggers and numeric bands.
- `p2/demo/workflow_binding.py::bind`: allows explicit actual-entry close conditions.
- `p2/demo/management_execution.py::prepare`: validates frozen fill, checks quote
  before/after preflight; no change to native submission/approval gates.
- `p2/demo/workflow_execution.py`: polls/cancels/reports both kinds of unsent trigger.
- `services/p2_workflow_replay.py`: exit-condition counts and their limitations.
- `tests/test_p2_entry_exits.py`: 18 fake-native sequence/fault tests.
- `docs/p2_entry_exits_20261019.md`: results, functions, commands and phase table.

## October 19 follow-up: corrected entry integration

- `src/trading_app/p2/demo/corrected_entries.py`: derive/prepare validate exact
  correction sources; verify_saved checks durable provenance; restore_idea rebuilds
  causal runtime references, including skipped ideas, without inventing ownership.
- `p2/demo/controller.py::execute_entry`: common ordinary/corrected execution path;
  `persist_ready` routes corrections and records their journal outcomes.
- `p2/demo/engine.py::execute`: persists correction lineage before native send.
- `p2/demo/workflow_execution.py::context` and `workflow_binding.py::capture`:
  reconstruct corrected ideas and verify source lineage before owned binding.
- `p2/signals/workflow.py::entry_mode`: shared bounded hedge-context rule; derived
  ideas invalidated on correction revision/removal.
- `services/p2_workflow_replay.py::render`: runtime support vs historical review note.
- `tests/test_p2_corrected_entries.py`:26 new fake-native sequence/fault tests.
- `docs/p2_corrected_entries_20261019.md`: outcome,343-test pass,weekly replay,
  commands, failure meanings, limits and phase/subphase status.

## October 19 P2 file/function additions

- `src/trading_app/p2/demo/exit_conditions.py`: bounds/check_quote validate exact
  exit bands and fresh executable bid/ask; no tolerance inference.
- `src/trading_app/p2/demo/workflow_binding.py`: permit explicit valid bands only.
- `src/trading_app/p2/demo/workflow_execution.py`: execute_plan/poll_conditions
  freeze targets, persist unsent waits, retry within original deadline and cancel
  on revision/restart/supersession; existing idempotent native sender retained.
- `src/trading_app/p2/demo/management_execution.py`: prepare checks range before
  and after native preflight. `controller.py::status` polls only while healthy.
- `src/trading_app/p2/signals/corrections.py`: propose_stop_correction reparses an
  exact-reply SL fix to a rejected original; review-only with both source revisions.
- `src/trading_app/p2/signals/workflow.py`: grammar3, rejected source retention,
  derived proposal invalidation/removal; no corrected initial-order execution.
- `src/trading_app/services/p2_workflow_replay.py`: displays/counts correction proposals.
- `tests/test_p2_exit_conditions.py`: 21 invented-message/fake-broker tests.
- `docs/p2_conditional_exits_20261019.md`: this slice, 317 affected tests, weekly
  replay results, commands, remaining limits and full phase/subphase table.

## October 18 weekly-sequence repair files

- `p2/signals/workflow_phrases.py::reviewed_clause`: full-clause management variants,
  annotations, preserved conditions and non-executing add/hedge intent.
- `p2/signals/workflow.py`: grammar version2; entry-reference and fragment/correction links.
- `p2/demo/workflow_execution.py::process`: fresh two-part close-to-allocation dependency.
- `p2/demo/workflow_binding.py::bind`: explicit unresolved price-condition blockers.
- `p2/demo/engine.py::confirmation_problem`: missing-stop/mismatched-protection diagnosis.
- `p2/demo/controller.py`: fragment routing and grammar/cause visibility.
- `services/p2_workflow_replay.py`: grammar-version metadata in existing offline report.
- `tests/test_p2_weekly_workflow.py`: 17 new fake/invented sequence regressions.
- `docs/p2_weekly_sequence_repairs_20261018.md`: capabilities, limits,296-test results,
  full 780-post replay and remaining phase work. Private source/labels stay ignored.

## October 18 VIP weekly workflow review

- `docs/p2_weekly_workflow_review_20261018.md`: full-week message frequency,
  overlapping ideas, interpretation gaps, stale execution evidence and next scope.
- Ignored `data/p2/reports/week_workflow_20261012_16/{index.html,report.json}`:
  all accessible October12–16 text/captions, reviewed tags and retained live decisions.
- Ignored `data/p2/analyze_week_workflow_20261018.py`: one-off offline reproduction
  against the saved private history; no broker operations or supported new CLI.

## October 15 P2 cumulative-loss removal

- `src/trading_app/p2/demo/{engine,native_checks,native_broker,pending,run_control}.py`:
  remove historical-loss entry/recovery gates, preserve pair risk/margin/identity.
- `src/trading_app/p2/demo/controller.py`: signal-risk-4 status labels historical
  loss accounting as reporting only and exposes the unchanged combined pair cap.
- `src/trading_app/services/p2_account_report.py`: next-run versus loaded-policy display.
- `tests/test_p2_loss_gate_removal.py`: native-shaped market/pending, recovery,
  preserved loss history and restart regressions; no actual broker calls.
- `docs/p2_loss_gate_removal_20261015.md`: implementation, scope, tests and restart.

## P2 shutdown repair files — 9 October 2026

- `p2/storage/cache_cleanup.py`: bounded Windows sharing-lock retries, durable
  pending cleanup and safe exact-path logs for fixed cache filenames.
- `p2/storage/{live_report_cache,report_cache}.py`: shared cleanup and retry integration.
- `p2/demo/engine.py`: separate known protected fill identity from adverse slippage;
  track explicit partial execution through closure without resending the skipped leg.
- `p2/demo/native_groups.py`: release the unused reservation only with no-send proof.
- `p2/recorder.py`, `p2/demo/controller.py`: cleanup retry/status, fill warnings,
  first-cause preservation and `resilient-execution-3` version.
- Services `p2_account_report.py`, `p2_day_report.py`, `p2_exit_comparison.py`:
  warning visibility and refusal to serve/rebuild affected pending-cleanup caches.
- `tests/test_p2_cache_cleanup.py` plus demo/controller/management regression tests:
  real Windows lock, source redaction, restart and continued signal handling.
- `docs/p2_shutdown_repairs_20261009.md`: incident evidence, limits and test commands.

Python paths above are relative to `src/trading_app/` unless prefixed by tests/docs.

## Message rejection fix — 8 October 2026

Phase2.3a/b/c message/execution integration repair and2.1/2.2 status visibility:
parser gold-explicit-1.4.2 accepts the reviewed disclaimer with/without its final
period (including known size suffixes); unknown clauses and incomplete fields
remain rejected. demo/delivery.py permits only live first-observed EDIT snapshots
with valid publication/edit/receipt chronology and publication during this session.
Prior versions, duplicate deliveries, backfill and stale messages stay blocked;
source kind/times are preserved. Existing original-publication age, risk, quote,
account approval and durable signal-key idempotence remain enforced. Supported
close/SL/TP management can use that same first-edit path and causal edit context.
Controller message-delivery-2 reports per-run message outcomes, exact parse reason
and latest message decision; account HTML displays them and running code version.

Verification:261 focused offline tests passed (parser/controller/engine/rehearsal,
fake native/pending/management,workflow binding/execution,report,controlled cases,
acceptance sequences/matrix). First focused run found one obsolete blanket-edit
expectation; subsequent run exposed stale fake quote, corrected in fixture. Broad
P2 discovery was interrupted before results; no full-P2-suite pass claimed.
Actual six retained live initial signal snapshots from Oct8 now parse and pass
first-delivery gates in offline chronology replay (4NEW,2firstEDIT). No historical
orders sent, no claim all six would pass risk/fill checks. Saved private artifact:
data/p2/reports/parser_fix_replay_20261008.json. Earlier today controller was
connected but rejected messages; runtime connection alone was not trading success.

No real broker/order/start/stop/recovery command run for this fix. Owner must stop
old foreground controller, wait for prompt, then start ONE controller and check
controller_version=message-delivery-2 / parser_version=gold-explicit-1.4.2.
No new consent, .env changes, LLM/API installation, sizing or risk changes.
Both ICMarkets and Exness example blocks preserved. Detailed restart/test commands
and changed functions:docs/p2_message_delivery_fix_20261008.md; daily guide:
docs/p2_demo_operator_guide.md. Next: observed fresh-signal and management acceptance
under existing2.1/2.2. Phase3 prospective data and later ML plan remain unchanged;
this repair is not ML delivery or a declaration of operational acceptance.

## Actual prospective broker data verified — 8 October 2026

Phase3.2 actual read-only acquisition/assembly now run successfully after owner
opened MT5. Saved1291 pages,796425ticks,4598 assembled M1bars,12230946bytes;
370empty pages include closures. Actual ticks Oct5 04:01:30.476–Oct8 11:44:58.904
Asia/Dhaka. Checkpoint Oct8 11:45; original Oct4–14 registration unchanged.
Relative alignment2756/2756 minutes matched atzero offset; absoluteUTC unverified.
35independent setups:20with decisions,14none,1pending;59decision points,
18resolved comparisons across8setups,41censored. PRE48rows/12resolved/6setups;
POST11rows/6resolved/5setups(overlap). Hindsight gross labels,not dollars/winrate.
No deployable ML conclusion,new fits,orders or demo policy changes.
CLI fixes: safe saved cause/checkpoint/recovery printed on failure;constructor
failure persisted;collect --batches supports bounded catch-up without watch sleeps.
19collector tests pass (6new). Sandbox temp-directory/MT5 access failed; fake tests
and actual read-only collection succeeded outside sandbox. Not a requirement for
owner administrator rights. All output hashes,59IDs and chronology inspected.
ALREADY RUN: collect --pages12 --batches120 --hours0.166667 (exact syntax in guide),
p2_prospective_dataset and p2_prospective_market status. State caught-up
WAITING_FOR_CLOSED_PAGE,error null. This task left no background collector running.
NEW owner ongoing action:existing watch --hours8 in separate terminal;registered
window ends Oct14 00:10 Dhaka. No re-registration/re-download of saved pages needed.
Full results,all commands,functions,failure meanings and phase/subphase table:
[p2_prospective_verification_20261008.md](p2_prospective_verification_20261008.md).
Changed:services/p2_prospective_market.py failure_code/failure_summary/worker/main;
tests/test_p2_prospective_market.py. Saved report:data/p2/reports/prospective_dataset/
index.html;inspection_20261008.json;source under data/p2/market/prospective_exit_v1/.
No .env/dependency/risk/sizing/approval/P1 changes. Both broker blocks preserved.
NEXT existing3.2:continue registered window,refresh/review resolved coverage at end,
not another prep module or model search on8setups. 2.1/2.2 operational demo evidence
continues independently;4.1/4.2 old bounded experiment done;5–9 conditional/pending.

## Prospective exit dataset assembler — 7 October 2026

Phase3.2 assembler implemented: committed page-prefix snapshots,earliest candle
versions without retroactive warmup gap repair,registered-window-only causal
setups,fixed120-minute reservations,relative alignment gate,full-horizon maturity,
existing pre/post-TP1 close/HOLD labels with cross-page censoring. Decisions and
outcomes separate; actual retrieval timestamps preserved; no live-receipt claim.
Immutable content-addressed snapshots append with source growth; old snapshots
preserved. No new splits/training/ML promotion or changes to frozen exit rules.
ACTUALLY RUN: python -m trading_app.services.p2_prospective_dataset
Real source status REGISTERED,zero pages/ticks; report WAITING_FOR_SOURCE_DATA,
zero decisions/labels/orders/fits. Report/cache/output hashes verified. This is
not a new financial result; previous four-fit conclusion unchanged.
56 tests passed:12 new assembler+18 dynamic exit+13 collector+13 market features.
Separate synthetic27 pages/8100ticks produced27 decisions (7pre,20post),27resolved;
alignment stubbed only in this synthetic integration fixture,not broker evidence.
No fake data joined real source. No MT5/Telegram calls,controller restart/orders,
.env/risk/sizing/approval changes. P1 work and recorded next step preserved.
Report:data/p2/reports/prospective_dataset/index.html; immutable snapshots beneath.
Functions/files: p2/prospective_dataset.py load_pages/select_registered/assemble/
build/render;services/p2_prospective_dataset.py;test_p2_prospective_dataset.py;
docs/p2_prospective_dataset_protocol.json. Exact commands,tests,failures and full
phase/subphase table: [p2_prospective_dataset.md](p2_prospective_dataset.md).
ALREADY RUN saved status: python -m trading_app.services.p2_prospective_market status
NEW owner action (not run here): existing read-only collector watch --hours8 with
MT5 connected; see guide for exact syntax. No re-registration required.
NEXT Phase3.2 actual-source verification: collect then assemble,inspect alignment/
coverage/resolved episode counts. No further generic prep module before real data.
2.1/2.2 operational acceptance remains;4.1/4.2 old bounded experiment complete;
5–9 conditional/pending. Collection/assembler code complete; real evidence pending.

## Prospective exit market collector — 4 October 2026

Phase3.2 prospective acquisition implemented: fixed future ten-calendar-day window,
closed5-minute tick+M1 pages,180-minute bar warmup,hash/checkpoint verification,
resume,retry,coverage flags,resource caps and bounded read-only watch process.
Reuses BrokerHistory/BarSource; no Telegram/P1 joins or trading functions.
Actual local registration: October4 00:10 to October14 00:10 Asia/Dhaka,
2026 (UTC Oct3 18:10 to Oct13 18:10,end exclusive). Real status REGISTERED,
zero pages/ticks: no MT5 connection or actual collection started this turn.
20 unique tests passed (13 new collector +7 bar source);13 rerun after worker
error handling change. Synthetic save/outage/resume verified3 pages/900 ticks
and archive hashes; synthetic evidence is separate, not broker/training data.
No new research fits or orders; prior four-fit result unchanged. No .env/risk/
sizing/approval changes, controller restart or current-health claim. P1 preserved.
ALREADY RUN: python -m trading_app.services.p2_prospective_market register
and python -m trading_app.services.p2_prospective_market status
NEW owner command, separate terminal, read-only NOT demo trading:
python -m trading_app.services.p2_prospective_market watch --hours 8 --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"
Ctrl+C stops only collector;restart same command resumes. One watch owner only.
Registration is idempotent,does not slide dates. Eight-hour default watch/24h max;
ends at fixed window/budget. PC/MT5/internet required;no auto-start/background task.
Source/receipt times separate;retrieval not invented live receipt;empty/gappy paths
are unknown. Complete page is not complete exit episode or training readiness.
Files: p2/prospective_market.py register/inspect/collect/compact;
services/p2_prospective_market.py bounded worker/watch;test_p2_prospective_market.py.
Runtime:data/p2/market/prospective_exit_v1/plan.json,manifest.json,pageNPZs.
Full explanation,commands,test results,failures and phase table:
[p2_prospective_market.md](p2_prospective_market.md).
NEXT development3.2: prospective exit assembler using registered archive and frozen
setup/feature/label rules,alignment and cross-page validation,causal decision/label
separation. Can build offline while data accumulates. Operational2.1/2.2 observed
demo acceptance remains;4.1/4.2 prior bounded run complete;5–9 conditional/pending.
No ML promotion or repeat tuning on the old12 evaluation setups.

## Bounded dynamic-exit ML experiment — 3 October 2026

Phase3.1/3.2 saved-data reconciliation and first Phase4.1/4.2 dynamic-exit
experiment completed: four actual fits, Ridge and depth-two tree per pre/post-TP1
stage. Independent broker-only 855 decisions/317 setups; no VIP or P1 joins.
Training uses known labels only, equal episode weights and train-only scaling;
validation selects Ridge beforeTP1/tree afterTP1. Sequential first-close replay
avoids repeated-row profit counting. All policies share resolved comparison sets.
Evaluation12/71 setups usable (59 unknown): selected mean gross advantage vs HOLD
+0.5536 ATR per original allocation; close-first baseline+0.5444. Selected better7,
worse2, tied3 versus HOLD; these are NOT profitable/losing trade counts. No dollars,
net account result or deployable ML edge established. Previously inspected history.
Fixed four-fit experiment closed without promotion or further parameter search.
31 tests passed (13 new +18 dataset). Build actually run;855 unique predictions,
1902 episode-policy records and hashes inspected; repeat cache verified, no new fits.
No MT5/Telegram calls, trading start/stop/orders, .env/risk/sizing/approval changes.
Both broker .env.example blocks and unrelated P1 changes/next step preserved.
ALREADY RUN: python -m trading_app.services.p2_exit_baselines
Report:data/p2/reports/exit_baselines/index.html. Repeats use verified cache.
Tests: python -m unittest discover -s tests -p test_p2_exit_baselines.py -q
and python -m unittest discover -s tests -p test_p2_dynamic_exit_dataset.py -q
Files/functions: p2/exit_baselines.py validate/weights/metrics/fit_candidates/replay/
build/render; services/p2_exit_baselines.py; test_p2_exit_baselines.py;
docs/p2_exit_baseline_protocol.json. Full explanation, limitations, commands,
failures and all phase/subphase statuses: [p2_exit_baselines.md](p2_exit_baselines.md).
NEXT operational2.1/2.2: observed provider-management demo reconciliation with
existing reports. Next development3.2 prospective component: bounded independent
broker-only exit-decision/quote coverage using existing collectors; no new tuning
on the same12 evaluation setups. 5.1/5.2 not activated;6–9 pending/conditional.
No need to restart a running controller for this isolated research implementation.

## Offline workflow acceptance matrix — 3 October 2026

Phase2.3f finite offline package implemented and run:33/33 fixed scenarios pass,
including3 new full message-entry-management-restart sequences;8/8 report tests
also pass (41 unique checks this turn). Two UNSUPPORTED cases verify rejection,
not implementation: explicit simultaneous hedge and future-price continuation.
One repeatable report command, isolated fake-broker worker, blocked native clients/
network, source fingerprint and failure/skip/stale-success protection. Saved JSON
inspected against current source. OFFLINE_ACCEPTANCE_PASSED; actual orders0;
operational_acceptance=PENDING. Existing513-signal financial results unchanged.
ALREADY RUN: python -m trading_app.services.p2_workflow_acceptance
Report:data/p2/reports/workflow_acceptance/index.html. Optional integrity tests:
python -m unittest discover -s tests -p test_p2_acceptance_matrix.py -q
Files/functions: p2/demo/acceptance_matrix.py (fixed cases/summary/render),
services/p2_workflow_acceptance.py (isolated runner/fingerprint/report),
tests/test_p2_acceptance_sequences.py and test_p2_acceptance_matrix.py.
Full results, commands, failure meanings and phase/subphase accounting:
[p2_workflow_acceptance.md](p2_workflow_acceptance.md).
No production execution changes, broker/Telegram connection, controller restart,
orders, .env, sizing/risk/approval changes or model training. P1 preserved.
NEXT operational2.1/2.2: observed dynamic-demo reconciliation with existing reports;
33 fake cases do not replace10 active-market-date/target10 completed-pair evidence.
Next development3.1/3.2: reconcile causal dynamic-exit dataset/readiness from eligible
saved data while observation accumulates. Phase4 remains bounded/conditional;
5–9 pending. Supported-policy offline package complete; no broad claim that all
channel workflows are supported. Current runtime health was not inspected.

## Native group admission connected — 3 October 2026

Phase2.3e: native_groups.py now joins verified native/engine ownership evidence,
calculates monetary risk/margin through broker APIs and reserves both allocations
before a native send intent. Single-pair limit and signed settings preserved.
Controller reconciliation/status exposes group_reservations. Accounting errors
block entry readiness without independently disabling valid close/SL management.
Price refresh between allocations preserved; protected contract fields stay bound.
Read-only resume can retire reservation-backed NOT_SENT allocations, never an
unknown persisted native attempt. It reconciles groups before clearing the halt.
Legacy exposure without a group store remains on existing ownership/management
checks; the next admitted new pair creates the store. No migration/start performed.
209 unique targeted tests passed (14 new adapter tests); relevant recovery suites
rerun after final changes. Includes pending/replacement/continuous/recovery cases,
pre-send disk failure, partial pairs, repricing and close/runner protection.
No actual MT5/Telegram connection, orders, downloads, controller restart, model fit,
.env or size/risk/approval edits. Historical results unchanged. P1 preserved.
ALREADY RUN: python -m unittest discover -s tests -p test_p2_native_groups.py -q
Full ten-module test command, functions/files, start/status/stop/report commands,
failures and phase accounting: [p2_native_group_admission.md](p2_native_group_admission.md).
Code: p2/demo/native_groups.py; hooks in native_broker.py/controller.py; reservation
state support in group_reservations.py; read-only recovery in engine.py/run_control.py.
NEXT existing2.3f: complete approved-policy sequence/fault acceptance matrix with
explicit unsupported hedge/conditional cases.2.1/2.2 observed dynamic acceptance
still pending;3.1/3.2 preserved;4 bounded ML and5–9 remain pending/conditional.
Simultaneous hedge/add-on execution remains disabled. Next operator controller
start loads this code; do not start a duplicate process. No current health claim.

## Durable group reservations — 3 October 2026

Phase2.3e: durable original/hedge/add-on reservation component implemented, with
account/settings/request binding, two-allocation atomic reservation, gross risk/
margin/equity gates, UNKNOWN retention and verified per-leg release. Single-group
default; explicit synthetic two-group experiment only. No controller wiring or
extra demo execution enabled. Stop tightening retains original risk until closure.
20 new tests +14 management regression tests passed. Native fake integration:
TP1 close + runner SL to entry, ledger reload, TP2 lost acknowledgement and verified
history recovery without resend. Selftest eight invented steps PASS, no orders.
ALREADY RUN: python -m trading_app.services.p2_group_reservations_selftest
Report:data/p2/reports/group_reservations/index.html (SYNTHETIC ONLY).
Tests: python -m unittest discover -s tests -p test_p2_group_reservations.py -q
and test_p2_workflow_execution.py via the same unittest command.
Functions/files: p2/demo/group_reservations.py (reserve/reconcile/exposure),
services/p2_group_reservations_selftest.py, tests/test_p2_group_reservations.py.
Full results, limitations, commands and phase accounting:
[p2_group_reservations.md](p2_group_reservations.md).
No MT5/Telegram connection, actual orders, controller start/stop, training, .env,
size/risk/approval changes. Historical study results unchanged. P1 work preserved.
NEXT existing2.3e: native evidence/admission adapter with broker-calculated risk/
margin, then2.3f full controller sequences. Production must validate normalized
proofs; this component is not a complete broker adapter or an order authorization.
2.1/2.2 observed dynamic acceptance remains;3.1/3.2 preserved;4 bounded ML pending;
5–9 pending/conditional. Extra exposure remains disabled.

## Controlled overlap scenario comparison — 3 October 2026

Phase2.3e research slice implemented: five rules at10/60/120s across all513 VIP
signals /4,008 messages /19,218,796 saved ticks, June26–September24 UTC (90days).
New service p2_controlled_scenarios, two controlled portfolio policies, shared gross
risk reservations and report. 26 tests passed (12 new,14 existing). All15 runs have
one decision per signal and peak reserve <=$50. No ML, downloads, broker connection,
orders, controller restart, .env, sizing, approvals or demo-policy changes.
Losing-only replacement net: $390.06/$365.62/$257.20; opposite replacement:
$375.84/$293.61/$291.89. Hedge/add-on gains are small/inconsistent; only1–3 extras
per run under shared cap. These are capital-unconstrained FIXED-exit comparisons,
not funded returns or tests of the new contextual close/SL workflow.28–35 accepted
paths/run retain coverage uncertainty; no conservative automatic-promotion candidate.
ALREADY RUN: python -m trading_app.services.p2_controlled_scenarios
Report:data/p2/reports/controlled_scenarios/index.html; no need to rerun unchanged.
Tests: python -m unittest discover -s tests -p test_p2_controlled_scenarios.py -q
Full changed functions, results, exact run/status/stop/report commands, failures and
phase/subphase accounting: [p2_controlled_scenarios.md](p2_controlled_scenarios.md).
Protocol: [p2_controlled_scenarios_protocol.md](p2_controlled_scenarios_protocol.md).
NEXT remains planned2.3e: durable original/hedge/add-on reservations and integrated
fake-broker replay of close/SL updates, partial failures and recovery; do not enable
extra execution from historical ranking.2.3f full sequence acceptance and2.1/2.2
observed dynamic acceptance remain.3.1/3.2 preserved;4 bounded ML still pending;
5–9 conditional/pending. P1 latest state and all unrelated edits preserved.

## Expanded direct management connected — 3 October 2026

Phase2.3c/d implementation: controller now routes supported expanded close/SL/TP
instructions through owned-allocation binding and frozen per-target actions.
Unambiguous numeric SL corrections use the new receipt; TP1 runner protection
requires actual verified TP/bot closure. Existing native approval, risk, quote,
geometry and no-widening checks remain. Explicit hedges are blocked pending2.3e;
conditional future-price continuations remain context-only, not enabled.
142 targeted tests passed, including14 new end-to-end fake-broker cases. Fault
checks cover partial close/crash, lost acknowledgement, no duplicate sends and
frozen ticket changes. Actual saved audit regenerated:122 interpreted receipts,
1 historical journal-confirmed action,0 corroborated by current saved evidence;
this is manual-review availability, NOT acceptance or a new trading outcome.
No MT5/Telegram connection, controller restart, actual orders, model fit, .env,
size/risk/approval changes. Both broker blocks and unrelated P1 work preserved.
Functions, files, exact commands and full phase accounting:
[p2_context_execution.md](p2_context_execution.md).
ALREADY RUN: `python -m trading_app.services.p2_management_audit`; report:
data/p2/reports/management_audit/index.html (now includes per-allocation outcomes).
Existing approved management policy uses new code on NEXT controller process;
no duplicate controller and no automatic restart by agent. Status exposes
management_workflow_version=CONTEXT_MANAGEMENT_1 when enabled. Existing halt
reconciliation instructions still apply. See p2_demo_operator_guide.md.
NEXT planned2.3e: hedge/add-on groups and aggregate risk policy before activation;
then2.3f full sequence acceptance and2.1/2.2 observed demo acceptance. Conditional
price triggers remain an explicit acceptance gap. Phase3 preserved; bounded
Phase4 ML follows operational repair; Phases5–9 pending/conditional. P1 unchanged.

## Owned-allocation binding implemented — 3 October 2026

Phase 2.3b: read-only ownership adapter, per-allocation selector and durable frozen
instruction targets implemented in p2/demo/workflow_binding.py. workflow.py now
retains edit time. New p2_workflow_binding_selftest command/report and 21 tests.
Full functions, commands, limitations and phase/subphase accounting:
[p2_workflow_binding.md](p2_workflow_binding.md).
Validation actually run: 72 targeted tests passed (21 new + 25 workflow + 26
management execution); six invented report examples passed; saved 227-message
replay still matches 227 reviewed expectations, including unresolved cases.
No real account inspection, MT5/Telegram connection, orders, ML or trading restart.
The adapter is NOT wired into the controller yet. Bound targets require fresh
execution preflight; no changed size/risk/approval/.env settings or broker blocks.
Command ALREADY RUN: `python -m trading_app.services.p2_workflow_binding_selftest`.
Report: data/p2/reports/workflow_binding/index.html (SYNTHETIC ONLY, not P/L).
NEXT within plan: 2.3c/d expanded controller close/amend integration, per-target
outcomes and restart reconciliation; then 2.3e hedge/add-on portfolio limits,
2.3f integrated sequence acceptance and 2.1/2.2 observed operational acceptance.
Phase3 preserved; bounded Phase4 ML deferred behind these repairs; Phases5–9
pending/conditional. P1 and unrelated changes preserved. Existing demo command
continues the narrower policy; no current running/account state was inspected.

## Contextual workflow replay implemented — 2 October 2026

Revised Phase 2.3a/b offline slice implemented: typed intent grammar, durable
channel-idea ledger, explicit replies/side baskets, hedge context, conditions and
later corrections. New files: p2/signals/workflow.py, services/p2_workflow_replay.py,
tests/test_p2_workflow.py. Full functions, commands and phase accounting:
[p2_context_workflow.md](p2_context_workflow.md).
Actual saved Oct1–2 replay: 227 messages / 32 complete ideas; 227 reviewed expected
checks pass, including unresolved cases. 28 operations need unambiguous trade
context; 10 side/basket operations need actual owned-position evidence. No broker
links, orders, new downloads or model fits. 99 targeted tests passed (25 new).
Known-case replay is not unseen-language accuracy, live acceptance or profit proof.
Source edit chronology is preserved; receipt times are not invented.
Command ALREADY RUN (no need to repeat):
`python -m trading_app.services.p2_workflow_replay --input data/p2/reports/message_review_20261002.json --expectations data/p2/reports/workflow_expected_20261002.json`
Report: data/p2/reports/workflow_replay/index.html. Private exports stay ignored.
No controller integration/restart, risk/size/approval/.env change; both broker
blocks preserved. Existing demo command still runs the narrower existing policy.
NEXT within plan: finish 2.3b actual owned-allocation binding/frozen baskets, then
2.3c/d guarded close/amend integration and reconciliation. 2.3e hedge/add-on risk,
2.3f execution sequence acceptance, 2.1/2.2 observed operation remain pending.
Phase3 preserved, Phase4 bounded ML deferred; Phases5–9 pending/conditional.
P1 and all unrelated dirty work preserved. See linked document for exact tests,
limitations, retention/deletion handling and start/status/stop instructions.

## VIP workflow review and revised next implementation - 2 October 2026

Reviewed all227 accessible text/caption posts for Oct1-2 through18:18:30 Dhaka
(retrieved18:20:43;3pages reached start boundary):160 yesterday,67 today. Three
non-text media bodies not inspected.32 complete signals,17 recognised management,
16 claims,162 other/unsupported; not an accuracy score or162 missed commands.
Actual sequences require side/basket management, reply-specific closes, conditional
multi-message instructions, later corrections and explicit simultaneous hedges.
Existing one-pair/opposite-replacement semantics cannot reproduce this workflow.
Owner approved stop; confirmedSTOPPED18:20:10, no positions/pending at that snapshot.
No trades/settings/runtime changes, ML or restart by agent. Remains stopped.
Full findings, finite deliverables and commands:
[p2_channel_workflow_review_20261002.md](p2_channel_workflow_review_20261002.md).
Private all-message report:data/p2/reports/channel_workflow_review/index.html.
NEXT:2.3a/b typed context/intent ledger and reviewed full-sequence replay;then2.3c/d
management execution, new2.3e hedge/basket risk and2.3f sequence acceptance before
2.1/2.2 operational completion. Existing Phase3 preserved;Phase4 research deferred
behind these operational gaps. Phases5-9 pending;P1 preserved. Constrained language
model interpretation is an evaluation candidate, not activated/trained/assumed
accurate; explicit commands never wait for predictive ML. Existing limits unchanged.

## Filled pending-order history repair - 1 October 2026, 00:54 Dhaka

Latest failure was P2_DEMO_RECONCILIATION_REQUIRED at September30 17:09:39 Dhaka,
after owner had restarted at15:08:56. Distinct from the identical-edit repair.
Two BUY LIMIT4181 orders filled; Exness history changed magic/SL/TP/expiry to0 and
type_time toGTC. Old verification incorrectly required resting-order fields after
fill. Exact opening deals retained strategy magic26091801 and confirmed ownership.
Those two trades later hit broker TP4185/4195: +$4/+14, actual read-only deal evidence.

Implemented pending.verify_filled_limit_order and state-specific native limit_evidence:
filled headers permit observed cleared metadata only; exact order/deal/position,
side, volume and live SL/TP validation remain. Resting and canceled orders retain
strict original contract checks. Added five broker-shaped regression tests including
no-deal/wrong-magic/missing-live-stop/changed-contract rejection.134 targeted tests
passed in17.398s. Before repair the real-shaped fill test failed reconciliation.

Actually ran read-only resume after repair: P2_DEMO_RESTART_CHECK_PASSED at
2026-09-30T18:54:06Z;12attempts reconciled, balance/equity449.08, zero open/pending,
halt cleared,0orders sent. Controller not started. Existing approvals/risk/P1 work
preserved. No .env change. Run only the regular p2_demo_run run command; recovery
already done. Full instructions: p2_pending_expiry_recovery.md (latest notice).
This is Phase1.2 pending-lifecycle repair; dynamic acceptance2.1-2.2 remains pending,
Phase4 research next unchanged. Tests do not establish error-free broker operation.

## TP2 follow-up - 30 September 2026, 14:59 Dhaka

Inspected actual saved VIP TP2 close receipt at 14:56:03.945 Dhaka. Wording was
understood as CLOSE allocation 2, but decision P2_MANAGEMENT_PRE_SESSION_OR_REVISED
blocked it because an identical EDIT arrived 32 microseconds later. Controller
status still showed started_at 08:31:35 UTC: the existing process had not loaded
repair 11a5441. This is the same revision-guard defect, not language ambiguity.
At the 08:59:33 UTC snapshot one runner was open, SL at entry4201.969, TP4186.
No close or restart was issued by the agent; no claim about subsequent exposure.
Added a specific TP2-after-confirmed-TP1 fake regression with NEW+identical EDIT
and repeat delivery: all26 management execution tests passed in7.464s. Earlier
100-test repair result remains separate. No additional runtime change needed.
Owner must restart once to load11a5441; restart does not replay the old TP2 close.
That existing position requires an explicit owner decision/manual close if an
immediate exit is wanted. Do not silently reroute stale messages into orders.
Phase2 dynamic operational acceptance remains pending. Research plan unchanged.

## Missed TP1 instruction repaired — 30 September 2026

Actual live close-TP1 receipt at 14:42:19 Dhaka parsed correctly but was blocked by
an identical-content EDIT arriving in the same batch. Separate 14:42:36 "Move SL
back to entry" wording was unsupported. Repaired management-only revision check
and wording; changed content/link/removal still blocks, EDIT alone never executes.
The broker later closed TP1 at 14:51:01 for +$4.97 and the existing controller
confirmed runner SL moved to actual entry 4201.969, TP2 4186; one runner remained
at inspection. Agent sent no orders and did not stop/start the running controller.
Restart once to load code; old instructions are not replayed or redirected to TP2.
Full evidence, functions, test command and start/status/report instructions:
[Management receipt repair](p2_management_receipt_fix_20260930.md).
100 targeted offline tests passed in 15.823s, including five new tests.
This is Phase2.3b/c repair;2.1–2.2 dynamic acceptance remains pending. Phase4 research
next step unchanged. No .env/sizing/risk changes; unrelated P1 work preserved.

## Restart recovery passed — 30 September 2026, 13:36 Dhaka

Agent actually ran read-only `p2_demo_run resume` with the existing terminal path.
Result: P2_DEMO_RESTART_CHECK_PASSED, saved halt cleared, zero open positions and
pending orders; balance/equity $404 at 07:36:12 UTC. Six tracked attempts reconciled,
two partial pairs recovered; existing loss budget preserved. No orders sent.
This supersedes the previous blocked snapshot; it does not establish permanent
Windows clock health. Owner starts the controller separately.

Previously requested dynamic management was not activated locally. Agent ran
`python -m trading_app.services.p2_demo_run adopt-management` and received
P2_MANAGEMENT_POLICY_SAVED (zero orders, existing sizing/risk unchanged).
No need to repeat either successful command. From the activated VS Code terminal:
`python -m trading_app.services.p2_demo_run run --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"`.
Use another terminal for `python -m trading_app.services.p2_demo_run status`.
No controller started by agent. No runtime code changes or tests; operational
recovery and policy-saving commands verified. Phase4 bounded exit research remains
next; dynamic operational acceptance still requires observed demo operation.

## Restart blocker changed — 30 September 2026, 13:02 Dhaka

After terminal restart, actual read-only recovery connected to MT5 but returned
P2_DEMO_SOURCE_TIME_FUTURE at quote_guard.py:38. Three read-only quote probes showed
broker timestamps0.504–0.680seconds ahead; two Cloudflare clock probes showed the
PC1.073/1.073seconds behind (third probe failed). Windows Time is STOPPED.
Start-Service W32Time failed for lack of Windows administrator rights, not Codex
approval rejection. Owner asked to run in Administrator PowerShell:
`Set-Service W32Time -StartupType Automatic`, `Start-Service W32Time`, then
`w32tm /resync /rediscover`. Await result, verify clock and retry read-only resume.
Do not weaken quote clock checks or claim recovery/current account health. No
orders, controller start, code/risk change or tests. Saved halt remains. Phase4
bounded research stays next after resolving this operational blocker.

## Restart diagnosis — 30 September 2026, 12:51 Dhaka

Owner's12:44 startup log points to p2_demo_run.py's existing durable-halt check;
no new order submission occurred. Agent actually ran read-only `p2_demo_run resume`
with the saved MT5 terminal path, inside and outside the sandbox: both returned
P2_MT5_CONNECTION_FAILED at quote_capture.py:62. Windows reports terminal64.exe
running/responding at the expected path, but this does not prove API connectivity.
Halt remains; no current exposure/balance conclusion, no recovery success, no
controller start or orders. Asked owner to restart MT5 and confirm the Exness demo
connection before one more read-only recovery. See data/p2/reports/demo_restart.json.
No code/settings/plan change or tests needed. Phase4 bounded exit experiment remains
the saved development next step; this operational blocker takes priority meanwhile.

## Dynamic exit dataset — 30 September 2026 (latest)

Phase3.1/3.2 protocol/builder completed and run:855 rows,258 resolved gross proxy
labels,597 unknown,from2708 audited independent broker setups.47 tests passed.
Guide/results/commands/function map/full phase table:
[p2_dynamic_exit_dataset.md](p2_dynamic_exit_dataset.md).
Next4.1/4.2 bounded baseline/ML comparison; no trading or training was run here.
No .env or P1 changes. An existing demo does not need restarting for this change.

## Dynamic management audit — 29 September 2026 (latest)

Phase2.1/2.2 saved instruction/action/lifecycle report and optional 60-second
watcher implemented;88 targeted tests passed. Actual report:119 supported receipts,
zero dynamic actions, policy not adopted; operational acceptance remains.
Commands/functions/results/full phase table: [p2_management_audit.md](p2_management_audit.md).
One-shot audit and account report were run; no trading/recovery/activation/ML/.env
change. Next implementation:3.1/3.2 causal exit decision/outcome dataset. P1 preserved.

## Dynamic channel management — 29 September 2026 (latest)

2.3b/c/d are implemented with 243 passing targeted tests; actual dynamic demo
acceptance remains. No orders/start/recovery or policy activation were run.
Use [p2_management_execution.md](p2_management_execution.md) for the exact current
commands, functions, fresh 222-message review, halt diagnosis and full phase table.
`adopt-management` is the one-time local policy save for the next run; `resume`
must pass for the existing halt before starting ONE trading controller.
Next: operational 2.1/2.2 lifecycle review and causal exit data under 3.1/3.2.
No .env/P1/sizing/risk changes. Historical instructions below remain historical.

## Management interpretation/linking slice completed — 29 September 2026

Revised approved direction: first allocation closes at TP1 or applicable early
TP1-close instruction; after confirmed close move runner SL to actual entry.
Runner closes at TP2/stop/applicable close and follows validated amendments.
This supersedes keeping the original SL after TP1; 0.08 lot was an example,
not sizing approval. Costs deferred; no sizing/risk/.env/P1 change.

Implemented Phase2 management extension 2.3a (reviewed full-message grammar) and
2.3b linking core (exact reply or unique validated account/trade context).
These are newly named subdivisions, not previously completed unnamed packages.
`signals/management.py`: interpret, TradeContext, link. New offline service:
`services/p2_management_review.py`. Existing parser/controller behavior unchanged;
no broker execution integration, arbitrary language model or predictive ML.

Actually run: 17 new management tests +29 existing parser tests passed. Replayed
90 saved observations:12 management,10 initial signals,1 claim-only,67 other or
unsupported. All six previously identified management forms interpreted. Three
direct original-signal references; zero validated broker-position links because
historical messages do not supply active-position evidence. Saved JSON checked
for six scopes, compound close dependency, exact TP2 reply and no executable rows.
No new Telegram/MT5 connection, training, orders, controller start/stop/recovery.
Later execution halt remains to investigate; earlier recovery is not current health.

Already run: `python -m trading_app.services.p2_management_review`.
Report: data/p2/reports/management_review/index.html (JSON beside it).
Full function map, exact tests/start/status/report/stop commands, limits and all
phase/subphase states: [p2_management_interpretation.md](p2_management_interpretation.md).
No .env keys/dependencies added; ICMarkets and commented Exness blocks preserved.

Next: finish2.3b live context/audit integration,2.3c guarded persistent close/SL/TP
execution and2.3d confirmed TP1-to-runner transition. Historical/ambiguous/edited
instructions are not executable; uncertain broker actions must not be resent.
Then expanded Phase3 causal exit data and Phase4 bounded pre/post-TP1 baseline/ML
comparison. Explicit applicable provider closes never await predictive approval.
Old market-direction experiment deferred, not rewritten; phases5–9 conditional
and pending. P1 Phase1.4 assembly/context/whole-episode admission remains preserved.

## Channel management / early-exit ML review — 29 September 2026

Reviewed 90 available messages for 28 September and early 29 September Dhaka.
Confirmed early-close, partial-close, stop and target-management instructions.
Live message 14693 arrived in ~2.54 seconds but was skipped as
NOT_PARSED_INITIAL_SIGNAL. Current controller does not execute CLOSE/SL/TP
updates even when parsed. Six reviewed forms are unparsed. Proposed priority:
message interpretation + validated position/allocation linkage + deterministic
management execution, followed by separately evaluated pre-TP1 and post-TP1 ML.
User-reported two profits / $100 avoided loss are not verified; returned price
sequences do not show both examined ideas hitting original SL before TP1.
No runtime/lot changes, model training, orders, start/stop or recovery this turn.
Preserve earlier frozen ML experiment; this is a separately proposed expansion.
Full evidence, limitations, plan and file map:
[p2_dynamic_exit_message_review_20260929.md](p2_dynamic_exit_message_review_20260929.md).
Private reviewed files: data/p2/reports/message_review_20260928.json and
 early_exit_price_review_20260928.json. Next: management-event handling and replay
tests, then causal exit data and shadow comparisons. Existing runtime commands
unchanged; historical management messages must never be replayed into live orders.


## Owner-requested demo position closed — 28 September 2026

The owner explicitly requested closing the remaining open trade. Verified the
configured Exness demo account and its HMAC ledger binding, then sent one FOK
position-close request for the sole XAUUSDm SELL position, 0.01 lot. Broker
retcode 10009; closing deal 3531682202, original position 3899639926, close price
4136.502, reported closing profit $10.08, zero closing commission/swap/fee.
Broker history confirmed the exit and a subsequent query returned zero open
positions. No controller start/stop, risk-setting change, ledger reset or order
retry. This is a point-in-time exposure check, not a guarantee the controller
cannot open a later trade. No runtime code changes or tests in this operation.


## Pending expiry-rounding fix and recovery completed — 28 September 2026

A new pending order was incorrectly UNKNOWN because the broker floored expiry
from 17:03:58 to 17:03:00 Dhaka. Fixed exact-or-minute-floor validation while
preserving all other checks. Four regression tests reproduce the issue; 141
focused tests passed. Actual resume passed at 14:40:19 UTC, zero orders sent,
zero positions/pending, four tracked attempts. Status is READY_TO_START / STOPPED;
owner may start the controller normally. No controller started; no missed signals
replayed. Research priorities unchanged. Full cause, files, tests and commands:
[p2_pending_expiry_recovery.md](p2_pending_expiry_recovery.md).


## Account movement restart fix completed — 28 September 2026

Supersedes the earlier diagnosis-only notice. Added broker-evidenced, account-bound
cashflow/external-deal reconciliation in `p2/demo/account_movements.py`, used by
`NativeBroker.snapshot`; explicit read-only `recover_halt` admits new movements.
Sidecar `data/p2/demo/owner_demo/native.movements.json` preserves original ledger,
approvals and anchors. Deposits never reset gross losses; external negative deals
count. Unknown/controller-owned/changed/missing evidence still blocks. No automatic
recovery/order restart. Halt output now includes the saved cause and recovery step.

Actually run: 137 focused tests passed (12 new) across movements, native broker,
broker recovery, pending, controller, continuous and replacement tests. Real
read-only resume PASSED at 2026-09-28 04:25:32 UTC, with $390.46 balance/equity,
+$341.16 external cashflow, -$9.54 outside trading result, -$41.16 controller net,
$54.10 gross loss budget used, zero positions/pending/orders sent. Then status
returned READY_TO_START / STOPPED / last_error null. No controller started.

Owner can now run the original single start command; do NOT repeat recovery
unless a new fault requires it. VS Code existing venv, no .env changes:
`python -m trading_app.services.p2_demo_run run --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"`.
Check with `python -m trading_app.services.p2_demo_run status` in another terminal.
Detailed functions, tests, actual results, start/recovery/stop instructions:
[p2_account_movement_recovery.md](p2_account_movement_recovery.md).

Operational Phase 2 repair; research next remains Phase 4.1/4.2 bounded ML.
No P1, strategy, risk/lot, ICMarkets/Exness configuration or profitability change.

## Demo startup balance mismatch diagnosed — 28 September 2026

Owner's run command blocked on a durable halt. Actually ran local status and a
read-only MT5 demo account/history inspection; no orders, resume, controller
start/stop, halt clearing or settings edits. Fault is
P2_DEMO_UNRECONCILED_BALANCE_CHANGE at NativeBroker.snapshot, not a command typo.
Saved ledger starts at $100 and has three CLOSED attempts totaling -$41.16.
MT5 currently reports $390.46 balance/equity. Broker history outside this ledger
contains a +$341.16 balance adjustment and an additional trade result of -$9.54:
100 - 41.16 + 341.16 - 9.54 = 390.46. Do not infer who placed that trade.
Private, account-number-free inspection: data/p2/reports/restart_balance_inspection.json.

Cause: snapshot requires starting balance + controller-owned realized results to
match current balance within $0.02; it does not account for these external events.
Repeated run/resume cannot resolve that unsupported accounting by itself. Do not
delete/reset ledger or loss anchors. Runtime correction remains to implement:
account-bound, uniquely identified broker cashflow/external-deal reconciliation,
with explicit loss-budget treatment and tests; explain the real saved cause at
startup. No correction or test run claimed this diagnosis turn. No ML/P1 change;
Phase4.1/4.2 research remains queued behind this operational issue.

## Independent market setup/outcome dataset built — 27 September 2026

Phase 3.2 component completed: 2,708 broker-only breakout setups from saved
353,448 Exness M1 bars; fixed 120-minute reservations, chronological 60/20/20
partitions, recursive-feature interval purging and embargo. These are independent
of Telegram signals, not statistically independent samples. 2,654 valid
15-minute price targets: train 1,577, validation 532, historical evaluation 545.
Ten setups boundary-purged and 44 missing-minute targets censored. Price movement
is not net trading profit; inspected history is not an untouched final holdout.

Tick reconstruction has 66 fully resolved pairs and only 21 usable gross TP1
runner comparisons; no resolved tick pairs in the training partition. Net runner
labels remain null. Missing/ambiguous paths are unknown, not assumed losses.
This does not establish VIP profitability or train a TP1/TP2 exit selector.

Actually completed: 46 focused market tests passed (16 new); offline build;
saved artifact inspection reproducing 7,895 price labels, 40 tick-leg calculations,
all feature rows and reserved/split intervals. Zero fits/orders/live connections.
No controller start/stop, .env, demo policy or P1 changes. Runtime data stays local.

New protocol: `docs/p2_market_outcomes_protocol.json`. Implementation:
`src/trading_app/p2/market_outcomes.py` (`select_setups`, `partition`, `price_labels`,
`tick_path`, `TickStore`, `build`, `render`), service `p2_market_outcomes.py`, and
`tests/test_p2_market_outcomes.py`. Full results, function map, phase table,
failure meanings and commands: [p2_market_outcomes.md](p2_market_outcomes.md).

Already run (no need to repeat):
`python -m trading_app.services.p2_market_outcomes` and
`python -m unittest discover -s tests -p 'test_p2_market*.py' -q`.
Open `data/p2/reports/market_outcomes/index.html`; JSONL, binding, report and
inspection are beside it. Do not regenerate upstream sources or delete bindings
to evade a mismatch. ICMarkets and commented Exness example settings unchanged.

Next is Phase 4.1/4.2 bounded two-family exploratory 15-minute price-continuation
training/evaluation against baselines, not another generic readiness package.
Six candidate fits plus one selected refit, absolute cap 12; no automatic demo
promotion. TP1 runner learning still needs suitable tick/forward and cost labels.
Phase 2 prospective demo/acceptance proceeds independently; phases 5–9 remain
conditional/unstarted. Old closed protocols remain closed; no automatic P1 join.
P1's latest M1/tick outcome work and recorded Phase 1.4 assembly/context/whole-
episode chronological admission next step are preserved, not rerun.

## P1 Phase1.3 tick outcome component — 27 September 2026

Implemented the recorded next step: quote-supported two-sided paths, geometry,
waiting and stop-bounded supervision. M1 labels/features/protocol untouched.
29 new tests and152 related P1 tests passed; pip check passed; clean import has
no MT5/P2/config. Full build and separate hash inspection completed:40,117,559
quotes/64 chunks,17,207 tick-range checkpoints,34,414 two-sided path records,
2,776 hourly side seeds and7,081 surviving supervision snapshots.16 gzip shards,
about20.55MiB.40 independent raw-quote numeric/timing checks passed.
Complete paths per side:2m4,901;5m2,625;60m435;240m33. These are COVERAGE, not wins.
The report combines unsafe gap/quote/timestamp-order causes; first-day diagnostic
found287 gaps>5s and8 conflicting-timestamp rows (not a full-archive breakdown).
Waiting triggers: LONG pullback9,177/continuation9,259; SHORT9,207/9,236.
Long tick paths are sparse; retain broad199,353 M1 checkpoints rather than
requiring tick completeness for every learning row. No model/P&L conclusion.

Guide, commands and file/function map: [p1_tick_outcome_component.md](p1_tick_outcome_component.md).
Output ID: icmarkets-xauusd-tick-outcomes-v1-20260927-01.
Build finished; use inspect, do NOT rerun this ID. Tick gaps and conflicting equal-time quotes
remain censored, not losses. TICK_VERIFIED is quote support, not guaranteed fills.
No models/orders/terminal connection, sealed outcomes or P2 runtime access.
Phase1.3 M1/tick component builds are complete for bound evidence. Next coding
delivery is Phase1.4 assembly/context/whole-episode chronological admission.
Phases2–6 remain; no research plan detour. All our build processes ended.

## P1 Phase1.3 M1 outcome component — 27 September 2026

Implemented separate price-only and two-sided M1-proxy labels, stop/zone geometry,
waiting probes (established-open paths or explicit intrabar censor), and hourly
hard-stop-bounded supervision. Frozen graph protocol/features/setups unchanged.
38 new tests and123 related P1 tests passed; pip check passed. No MT5/P2/config
import in a clean CLI import. Full historical build completed:999,527 M1 bars,
199,353 broad checkpoints,398,706 side-path rows,31,920 hourly side seeds and
1,639,924 surviving supervision snapshots. All175 monthly gzip shards verified;
14 independent source-candle checks passed. Artifact approximately601MiB:
data/normalized/mt5/xauusd/decision_episode_outcomes/
icmarkets-xauusd-m1-outcomes-v1-20260927-01. Use inspect, do NOT rebuild this ID.
5m proxy complete198,544 per side;240m163,144. Missing/ambiguous labels are
censored, not losses. Waiting is mostly intrabar-censored, motivating the tick
tier without invalidating the price-only labels. All our build processes ended.

Guide, file/function map, commands and precise limitations:
[p1_m1_outcome_component.md](p1_m1_outcome_component.md).
New CLI: services.decision_episode_outcome_dataset (build/inspect).
Phase1.3 is PARTIAL: M1 code implemented; tick-verified outcomes still next within
the SAME phase. Phase1.4 assembly/fold admission and Phases2–6 remain. No model
trained or approved; no predictive/profitability conclusion. No automatic P2
data join, .env change, account switch or execution/runtime change.

Price-only targets do not require commission data. Investigating other accessible
MT5 histories is a supporting workstream, not a new prerequisite or permission
to modify P2's terminal; no additional broker source acquired in this delivery.

## Independent market features built — 27 September 2026

Phase3.1/3.2 actual build:353,448 year-span Exness M1 rows,15 causal inputs,
337,731 complete rows,274 gap resets. Not independent trades or labeled examples.
Calendar-selected8 tick pages:2,247/2,247 comparable BID OHLC minutes matched
zero relative offset across8 dates in June–September. Earlier months/absolute UTC
and complete market sessions remain unverified; raw epochs are not shifted.

Actually run:30 focused market tests passed (13 new). Offline build and saved
feature/report files inspected; hash,353448x15 shape, RSI bounds, availability
+60s and independent first300-row reproduction passed. Full trading suite not
rerun. Zero models/orders, no MT5/Telegram calls, settings/.env or P1 changes.

New protocol `docs/p2_market_features_protocol.json`; implementation
`src/trading_app/p2/market_features.py`; CLI `services/p2_market_features.py`.
Already run: `python -m trading_app.services.p2_market_features`; optional rebuild.
Report: `data/p2/reports/market_features/index.html`; features/binding/JSON beside it.
Guide, commands, function map, results and phase table:
[p2_market_features.md](p2_market_features.md).

Next research implementation: Phase3.2 explicitly versioned independent setup/
outcome dataset, using tick-covered periods for intrabar labels. No guessed
SL/TP ordering from M1-only dates, VIP/P1 join or reused inspected final holdout.
Phase2 Monday demo unchanged;4–9 remain conditional/unstarted. No new profitability
or model-readiness claim; P1 next step preserved.

## Exness year-span M1 acquisition succeeded — 27 September 2026

After owner restored MT5, actually ran the read-only market-bar collector with
--retry-failed. Saved353,448 M1 bars /6,921,694bytes. API epoch timestamps interpreted
as UTC span2025-09-26 00:00 to2026-09-25 20:57; broker clock alignment remains
unverified.312 distinct source dates, not certified market sessions. Reopened
bars.npz, verified SHA256 and reproduced manifest quality:0 invalid OHLC rows,
0 duplicate/regressing timestamps,0 outside request,274 gaps over1minute.
Gaps may include closures; no completeness claim. Inspection saved beside manifest.

Files: `data/p2/market/exness_m1_extension_v1/{bars.npz,manifest.json,inspection.json}`.
No new tests/code this turn; prior7 collector tests passed. No orders/models,
controller start/stop, .env or P1 changes. Data stays ignored, not pushed.
Do not rerun collection: existing successful archive is protected. Command actually
run: `python -m trading_app.services.p2_market_bar_extension --retry-failed --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"`.

This extends independent market-feature history; it does not supply old VIP
signals or tick-level exit ordering. Earlier CLOSED_NOT_READY referred to older
known sources under the frozen experiment, not impossibility of more history.
Next Phase3: verify broker timestamp/session alignment and usable coverage, then
bind an explicitly revised exploratory feature protocol; do not relabel old
inspected periods untouched test or merge P1 sealed outcomes. Phase2 Monday demo
continues separately; no new training readiness/profitability conclusion.

## Additional market-data request / P1 indicators — 27 September 2026

Owner authorized more data for eventual ML and asked what P1 already tested.
P1 EMA20/60, SMA20/60, RSI14 and causal divergence exist in the real historical
chart component; this does not establish ML benefit. MACD is explicitly deferred;
no options/gamma/GEX/chain implementation or evaluation found in searched code/docs.
No P1 training, dataset/sealed-outcome access or next-step change.

Added independent Exness M1 calendar collector with guarded demo identity,
receipt provenance, quality/hash output and original-window failed retry. Seven
tests passed. Actual initial and outside-sandbox retry both failed MT5 connection;
zero new bars/models/orders. Single Dukascopy probe returned HTTP429, not retried.
Owner asked to connect MT5. No paid API, Telegram training join or .env change.

Full evidence, file/function map and exact retry command:
[p2_additional_market_data.md](p2_additional_market_data.md). New service:
`python -m trading_app.services.p2_market_bar_extension --retry-failed --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"`.
Manifest: `data/p2/market/exness_m1_extension_v1/manifest.json`; window fixed
2025-09-26 to2026-09-26 UTC exclusive. Phase3 acquisition pending connection;
old frozen experiments remain unchanged. Phase2 demo collection remains next
operational work; no controller start/stop or settings change was made.

## Runner-exit source attempt closed NOT_READY — 26 September 2026

Phase3.1 saved-source audit implemented and run. All1,460 independent broker
archive hashes matched (189,915,953bytes;21,214,949 declared rows reconciled).
Returned June19–September22 envelope96days yields at most20 test calendar days;
VIP June26–September24 requested envelope91days yields at most19. Frozen requirement
is30 actual test market dates. No suitable known source; no outcome replay,
feature/label extraction, model fits, date changes, downloads or trading changes.

40 focused TP-exit tests passed, including11 new source-audit cases. Full P2 suite
not rerun. Hash integrity is not tick-value/cost validation. Saved audit/report JSON
inspected; protocol unchanged. P1 work, .env broker blocks and demo preserved.
Command already run: `python -m trading_app.services.p2_tp_exit_preparation --audit-data`.
Existing page: `data/p2/reports/tp_exit_preparation/index.html`; new evidence:
`source_audit.json` beside it. Functions/commands/results/full phases:
[p2_tp_exit_source_audit.md](p2_tp_exit_source_audit.md).

Phase3 current-source attempt is CLOSED_NOT_READY;3.2 dataset and4–6 ML remain
unstarted/conditional. Do not add more readiness packages or repeat this archive
without changed evidence. Next is Phase2.1/2.2 Monday demo collection/review under
existing settings and acceptance criteria. Phase7 hosting is independent of ML
success;8 multi-user and9 live release remain later. P1 next step unchanged.

## Runner-exit ML preparation registered — 26 September 2026

Phase 3.1/3.2 bounded preparation: one frozen TP1-runner CLOSE-versus-HOLD
experiment, seven causal inputs, chronological 60/20/20 splits with purge/embargo,
fixed baselines, sample/cost/promotion criteria and at most two families / 12 fits.
New protocol and chronology helpers implemented; audited features/labels and
independent dataset audit are NOT complete. Existing hold/replace v1/v2 unchanged.

Actually run: 26 preparation tests passed; offline readiness command and saved
JSON inspected. PROTOCOL_REGISTERED / NOT_READY: 18 metadata files, complete
bounded inventory, zero verified training datasets, no dataset binding or fits.
No trading changes, broker/Telegram connection, new outcome replay, controller
start/stop or .env changes. Full P2 suite not rerun for this isolated service.

Guide, commands, function map, full phase/subphase table and remaining work:
[p2_tp_exit_preparation.md](p2_tp_exit_preparation.md). New command:
`python -m trading_app.services.p2_tp_exit_preparation`; saved page:
`data/p2/reports/tp_exit_preparation/index.html`. Already run; optional to repeat.
Protocol: `docs/p2_tp_exit_ml_protocol.json`; helpers: `p2/tp_exit_preparation.py`;
CLI: `services/p2_tp_exit_preparation.py` under `src/trading_app/`.

Monday demo remains TP1/TP2 with the TP1-only observer. Immediate next Phase2.1/2.2
collection/review needs no new feature or ML readiness. Phase3 research next needs
eligible source + untouched window binding, then audited causal episodes; stop
this attempt if unavailable. Phase4-9 unstarted/conditional; Phase7 can follow
Phase2 independently of ML. P1 and its recorded next step remain unchanged.

## Automatic prospective daily review - 26 September 2026

- `src/trading_app/p2/demo/exit_review.py`: mutually exclusive signal cohorts,
  Bangladesh receipt-day accounting, actual net versus matched gross summaries,
  missing-evidence reasons, saved heartbeat validation and escaped report section.
- `src/trading_app/services/p2_exit_comparison.py`: incorporates daily review and
  saved controller health; excludes future receipts. No broker/order calls.
- `tests/test_p2_exit_review.py`:10 new cases; comparison suite adds one future
  receipt regression.35 focused tests passed this turn; no full-suite rerun.

Output remains `data/p2/reports/exit_comparison/index.html` and report.json;
existing privacy invalidation/retention covers the added review. Guide:
[p2_live_exit_comparison.md](p2_live_exit_comparison.md). Phase2.2 reporting slice;
next remains actual Monday collection/review, with no new implementation gate.

## Prospective TP1 exit comparison files - 26 September 2026

- `src/trading_app/p2/demo/exit_comparison.py`: read-only bounded ticks, optional
  native deal timestamps, matched-fill TP1 simulation, gaps/restarts/first-event chronology.
- `p2/demo/native_broker.py`: optional verified fill/close metadata, order requests unchanged.
- `p2/demo/controller.py`: periodic observer outside incoming-order path; status/errors.
- `p2/storage/journal.py`: source-attached comparison persists under deletion/expiry.
- `p2/storage/live_report_cache.py`: managed comparison report invalidation.
- `services/p2_demo_run.py`: automatic attachment and report refresh; same start command.
- `services/p2_exit_comparison.py`: read-only report/CLI, actual versus shadow gross,
  paired totals, UTC receipt/fill/exit times, incomplete/skipped rows.
- `services/p2_account_report.py`: new navigation link.
- `tests/test_p2_exit_comparison.py`:24 synthetic cases, including optional failure
  isolation/no additional orders. Full P2 suite880 passed.
- [p2_live_exit_comparison.md](p2_live_exit_comparison.md): operator guide, tests,
  evidence limitations, full phases/subphases. Abbreviated paths are under src/trading_app.

Private output: `data/p2/reports/exit_comparison/`; derived source state remains in
ignored journal.jsonl. Phase2.1/2.2 observation slice; no actual new trade outcome,
no ML, .env edits or P1 changes. Next: actual Monday comparisons/acceptance evidence.

## TP1-only evidence rechecked - 26 September 2026

Owner requested a TP1-only comparison. Existing `both_tp1` study already closes
all 0.02 lots at TP1; no TP2 runner. Rechecked four detailed 10s ledgers against
summary counts/P&L and verified both TP1-only allocations share target/exit.
Cancelled/unfilled pending reservations are excluded from executed counts.
32 targeted tests passed (17 TP-exit + 15 timeline); no full replay or live changes.
With capped SL and losing-only opposite replacement at10s: split296 entered,
244W/52L,+$390.063; TP1-only325 entered,281W/44L,+$280.914. TP1-only wins more
frequently but nets less in all six matched stop/delay comparisons (10/60/120s,
original/capped). Funding/lifetime-risk gates excluded; zero commission/swap
assumptions. Not a current account-profit forecast or a new native outcome.

Focused report, limits, code-purpose references and exact commands:
[p2_tp1_only_comparison.md](p2_tp1_only_comparison.md). Open the existing full report
with `Start-Process '.\data\p2\reports\vip_timeline\index.html'`; choose
`cap/fixed/both_tp1/opposite_if_losing`. No need to rerun or restart demo.
No runtime/.env/approval changes; P1 preserved. Phase2.1/2.2 comparison evidence;
next remains actual demo verification, no acceptance PASS or ML readiness change.

## Replacement implementation files — 25 September 2026

- `src/trading_app/p2/demo/replacement.py`: pure qualified opposite/losing decision,
  projected closing costs and normal new-entry preview.
- `p2/demo/engine.py`: durable close-confirm-flat-revalidate-open transaction;
  duplicate and interrupted reversal protection.
- `p2/demo/native_broker.py`: exact owned position-ticket close, durable intent,
  signed policy/account checks, read-only history confirmation, never blind resend.
- `p2/demo/controller.py`, `run_control.py`: selected mode/status and checked flat
  recovery without replaying the interrupted incoming signal.
- `services/p2_demo_run.py`: signed `adopt-replacement` next-run policy, no connection.
- `p2/demo/signal_audit.py`, `services/p2_account_report.py`,
  `services/p2_demo_acceptance.py`: replacement diagnostics, transaction state and
  configured versus running policy in reports.
- `tests/test_p2_replacement.py`: 27 synthetic native-shape fault/lifecycle tests.
- [p2_replacement_demo.md](p2_replacement_demo.md): exact procedure, operator/test
  commands, evidence limits and complete phase status. All abbreviated code paths
  above are under `src/trading_app/`.

Private runtime replacement approval/engine/native ledgers stay under ignored
`data/p2/demo/owner_demo/`. Full P2 suite:856 passed; no native order sent this task.
This completes the replacement implementation slice of Phase2.1; actual demo
verification and Phase2.2 acceptance remain. No P1 or environment changes.

## VIP full chronology and combined policies — 25 September 2026

- `src/trading_app/p2/shadow/vip_timeline.py`: explicit reply resolution,
  delayed historical provider SL/close requests, server-exit chronology, overlaps.
- `src/trading_app/services/p2_vip_timeline.py`:144 saved-data joint comparisons;
  unknown-management validity checks; per-signal/policy HTML and JSON.
- `src/trading_app/p2/storage/live_report_cache.py`: privacy/retention invalidation
  now includes `vip_timeline`; private publication uses existing recorder lock.
- `tests/test_p2_vip_timeline.py`:15 new chronology, identity, privacy, HTML tests.
- `docs/p2_vip_timeline_protocol.json`: pre-run comparison scope.
- `docs/p2_vip_timeline_analysis.md`: full measured results, commands and phases.
- Ignored `data/p2/reports/vip_timeline/{index.html,report.json,binding.json}`:
 144 summaries,48 detailed10s policy ledgers,513 inspectable signal timelines.
No live trading-engine, parser, .env, dependency, P1 or model changes.

## Full-cohort exit decision study — 25 September 2026

- `src/trading_app/p2/shadow/tp_exit.py`: completed-bar context, causal TP1 features,
  frozen close/hold rules, reaction/server-exit race, paired totals/bins/readiness.
- `src/trading_app/services/p2_tp_exit.py`: saved-input runner, 30 full-cohort policy
  comparisons and aggregate HTML/JSON under ignored `data/p2/reports/tp_exit/`.
- `tests/test_p2_tp_exit.py`: 17 timing, causal feature, uncertainty and report tests.
- `docs/p2_tp_exit_protocol.json`: frozen descriptive hypotheses and bounded ML scope.
- `docs/p2_tp_exit_analysis.md`: actual results, commands, limits and full phase table.
No trading code, raw training export, model weights or new runtime config keys.

## VIP funded comparison — 25 September 2026

- `src/trading_app/p2/shadow/vip_funded.py`: fixed-lot funded event replay, current
  equity SL threshold, loss/margin/reserve gates, opposite and TP1-only alternatives.
- `src/trading_app/services/p2_vip_funded.py`: saved input validation, 90 scenarios,
  aggregate HTML/JSON; no broker/session API calls or execution changes.
- `tests/test_p2_vip_funded.py`: 20 new funded/pending/reversal/chronology tests.
- `docs/p2_vip_funded_protocol.md`: finite comparison frozen before results.
- `docs/p2_vip_funded_analysis.md`: inspected outcomes, commands, limits and full
  phase/subphase accounting. Ignored output `data/p2/reports/vip_funded/` contains
  aggregate report/summary only, not source messages or individual signal exports.

## Complete VIP comparison files — 25 September 2026

- `p2/shadow/vip_opportunities.py`: independent price paths and causal portfolio
  events, pending reservations, opposite replacement and mark-to-market drawdown.
- `services/p2_vip_complete.py`: saved-input runner; independent diagnostics,
  six rules at three delays, monthly/cost/quality checks and aggregate HTML/JSON.
  Both paths above are below `src/trading_app/`.
- `tests/test_p2_vip_opportunities.py` and `tests/test_p2_vip_complete_report.py`:
  17 targeted tests, including 30 seeded path comparisons with existing simulation.
- `docs/p2_vip_complete_protocol.md`: frozen finite comparison/admission rules.
- `docs/p2_vip_complete_analysis.md`: measured results, qualifications and commands.
- Ignored `data/p2/reports/vip_complete/`: aggregate summary and report. Detailed
  private exports use existing source-managed `vip_study` only with writer lock.
No execution module, configuration or P1 change.

## VIP stop cap and 90-day comparison — 24 September 2026

Owner approved CAP_BELOW_500_V1 and authorized controller stop. Implemented and
saved the signed account-bound policy; next normal run loads it. Below $500 equity,
clip an over-$50 pair-risk SL toward entry, tick-safe, freeze for both legs; at
$500+ keep provider SL and existing caps. No lot-tier activation, risk-budget reset,
existing-position modification or live overlap change. Current lots 0.01 + 0.01.
Controller STOPPED at 14:22:51 UTC, flat then; owner restarts, not a second instance.

Completed requested 90-day VIP backfill (June 26–September 24): 4,008 observations,
513 parsed signal snapshots; reused broker archive plus recent quotes, 19,218,796
bid/ask ticks. Hypothetical $100 portfolio with persistent $100 loss budget:
original SL 3 pairs / -$82.178; capped SL 8 pairs / -$57.474 (5 profitable, 3 losing).
Two/three-pair and opposite-market alternatives all tie capped one-pair; no actual
overlap survives shared risk/funding checks. Capped gross losses $95.995 leave only
$4.005 budget, explaining many later rejections. Not profitable or an all-signals
execution claim. Quote gaps, edited snapshots, current specs and zero-cost scenario
limit evidence. No ML/order submissions. Retain one-pair execution.

Full P2 regression 758 passed; final targeted study/history/account report checks
7/2/6 passed. New guide docs/p2_vip_stop_overlap.md contains commands, code purpose,
results and limits. data/p2/reports/vip_study/index.html has all decisions/leg outcomes;
source mutation invalidates detailed reports. No .env changes; both broker blocks
preserved. Next: capped VIP demo observation, then requested equity LOT schedule;
nine phases unchanged, P1 next preserved. Do not repeat completed history download.

## VIP USE DOUBLE LOTSIZE and planned tiers — 24 September 2026

Parser 1.4.1 in p2/signals/parser.py adds this owner-reported VIP suffix as metadata
only. test_p2_vip_provider.py checks all 3 suffixes and unchanged 0.01+0.01 execution.
docs/p2_equity_sizing_plan.md records requested equity tiers, per-allocation totals,
implementation assumptions and bounded Phase 2 scope. No tier executor/config yet.
59 focused tests passed; no P1/.env changes.

## VIP/free same-window comparison — 24 September 2026

- src/trading_app/services/p2_provider_comparison.py: bounded cohort, report-only
  sizing-suffix normalization, equal-policy per-provider replay, independent
  outcomes, quote-gap annotations and private HTML/JSON; reuses existing price
  collection/simulation. No order API or execution-setting edits.
- src/trading_app/p2/storage/live_report_cache.py: invalidates this derived report
  on source changes/deletion/retention alongside existing managed reports.
- tests/test_p2_provider_comparison.py:8tests;39focused related tests passed.
- docs/p2_provider_comparison.md: measured results, assumptions and commands.
- Ignored data/p2/market/provider_comparison: saved quote arrays/metadata;
  data/p2/reports/provider_comparison: source-bound report/index/binding.

## VIP provider support — 24 September 2026

- src/trading_app/p2/signals/parser.py: gold-explicit-1.4.0 adds distinct VIP profile;
  unnumbered first TP requires explicit TP2, ambiguity/duplicates stay rejected;
  reviewed DOUBLE LOT suffix is recorded without controlling size. Free profile
  unchanged; existing engine/protocol/ledger reused.
- tests/test_p2_vip_provider.py:9 synthetic tests cover forms, safety, channel
  identity and migration with existing account proof; history cannot become orders.
- .env.example: supported aliases documented; both broker blocks preserved.
  Ignored .env changed only P2_CHANNELS to local VIP mapping.
- docs/p2_vip_switch.md: commands, inspected sample/results and unsupported updates.
- Ignored data/p2/reports/vip_onboarding_summary.json: aggregate source-format
  verification; raw observations/parses stay in retention-managed journal.

## Phase 2 detailed health history — 24 September 2026

- src/trading_app/p2/demo/health_timeline.py: observe classifies saved health,
  add_observation retains minute samples and intervening transitions within a
  50,000 observation bound, summarize_health groups samples and explicit unknown
  gaps without inferring uptime. Account/message content is not copied.
- src/trading_app/services/p2_demo_acceptance.py: persists additive
  health_observations in existing observations.json, renders latest100 groups/gaps
  on the existing page; full timeline remains in report.json. Old healthy counts
  and acceptance criteria remain intact. No broker calls or executor writes.
- tests/test_p2_health_timeline.py:8 tests of category/transition/clock/gap/privacy/
  grouping/bounds and old-file migration, HTML escaping and unchanged execution
  files. Existing28 acceptance tests also passed.
- docs/p2_health_history.md: purpose, measured results, limits and exact commands.

## MT5 account-response recovery — 24 September 2026

- src/trading_app/p2/shadow/quote_capture.py: AccountInfoUnavailable distinguishes
  missing response from wrong identity; check_identity returns the validated
  response and preserves the bound login across outages.
- src/trading_app/p2/demo/native_checks.py and native_broker.py: use validated
  account responses for account facts, equity/loss calculations and initial binding.
- src/trading_app/p2/demo/controller.py: pause_broker/status retry monitoring with
  entries disabled; persist preserves outage receipts/skip decisions without
  later replay. Genuine identity faults and uncertain submissions remain halted.
- tests/test_p2_broker_recovery.py: nine fake-MT5 recovery/identity/order-boundary
  regression tests. Full final P2 suite717 passed.
- docs/p2_demo_operator_guide.md: current recovery meaning, one-instance restart
  steps and WAITING_FOR_MT5 interpretation. No new runtime config keys.

## P2 per-signal execution evidence — 24 September 2026

- `p2/demo/signal_audit.py`: `signal_detail()` builds private chronological rows;
  `realized()` checks verified closed signed broker amounts; safe reason explanations.
- `p2/demo/acceptance.py`: `summarize()` includes timeline for the same retained
  selected initial signals used by existing counts; no additional journal writes.
- `services/p2_demo_acceptance.py`: `render()` adds escaped Dhaka-time decision/
  receipt/execution table; existing single-run/watch commands unchanged.
- `tests/test_p2_demo_acceptance.py`: now 28 tests including timeline, partial and
  pending states, later confirmation, privacy, negative delay and redaction.
- `docs/p2_signal_decision_timeline.md`: actual findings, function purposes, exact
  commands and limits. Ignored acceptance JSON/HTML updated, no new runtime service.

## P2 causal research inputs — 24 September 2026

- `docs/p2_ml_protocol_v2.json`: separate coverage-based split dates and explicit
  causal-input contract; v1 untouched, sample/cost/model criteria retained.
- `src/trading_app/p2/causal_inputs.py`: `minute_bars()` source-time M1 aggregation;
  `FeatureStream.push()` causal features and nonoverlapping original candidates;
  `source_bars()` hashed read, `readiness()` sample bounds, `build()`/`inspect()`
  immutable protocol/source/output bindings and offline persisted dataset.
- `src/trading_app/services/p2_causal_inputs.py`: offline build/inspect CLI and
  content-free diagnostics; no execution/training or broker connection.
- `tests/test_p2_causal_inputs.py`: 15 causality, chronology, bound, integrity,
  missing-label and file-build tests.
- `docs/p2_causal_inputs.md`: actual results, limits, commands and ML closeout.
- Ignored `data/p2/research/hold_replace_v2/`: protocol/manifest plus three split
  `.inputs.jsonl.gz` files; 93,054 records with no labels or model outcomes.
- Ignored `.secrets/p2/causal_inputs.lock`: independent build singleton only.

## P2 independent calendar-price acquisition — 23 September 2026

- `src/trading_app/p2/independent_history.py`: `registered()` checks frozen bounds;
  `claim()` consumes one job; `page_quality()` audits unsorted bid/ask ticks;
  `collect()` commits pages/receipts/hashes/checkpoints; `inspect()` verifies files.
- `src/trading_app/services/p2_independent_history.py`: read-only Exness adapter,
  own-worker timeout/interrupt supervision, download-once and offline inspect CLI.
- `src/trading_app/p2/ml_preparation.py`: recognizes independent acquisition metadata
  and explicitly reports the empty frozen training split without approving training.
- `tests/test_p2_independent_history.py`: 15 resource, chronology, persistence,
  ambiguity, hash, adapter and supervisor regressions; preparation tests now 14.
- `docs/p2_independent_history.md`: actual download/verification results, commands,
  source limitations, finite ML closeout and next work.
- Ignored `data/p2/market/independent_v1/manifest.json` plus 1,460 `.npz` pages:
  21,214,949 broker bid/ask ticks, actual receipts and quality/checkpoint evidence.
- Ignored `.secrets/p2/independent_history.lock`: download singleton only;
  no execution lock/ledger or Telegram files changed.

## P2 bounded ML preparation — 23 September 2026

- `docs/p2_ml_protocol.json`: frozen broker-only question, independent setup/features,
  labels/costs, fixed dates, sample requirements, fit budget and promotion criteria.
- `src/trading_app/p2/ml_preparation.py`: `read_metadata()` bounds reads;
  `inventory()` classifies known P2 metadata without reading ticks/messages/outcomes;
  `prepare()` binds an immutable protocol and writes NOT_READY with missing evidence.
- `src/trading_app/services/p2_ml_preparation.py`: offline CLI, aggregate output and
  content-free error diagnostics. No broker connection or training API.
- `tests/test_p2_ml_preparation.py`: 12 provenance, privacy, persistence, corruption,
  resource-bound, interval, protocol-budget and input-preservation tests.
- `docs/p2_ml_preparation.md`: result, experiment explanation, commands and boundaries.
- Ignored `data/p2/reports/ml_preparation/{protocol.json,report.json}`: registration
  and metadata/readiness report; `.secrets/p2/ml_preparation.lock`: own writer lock.

## P2 operational observation/reporting — 23 September 2026

- `p2/demo/acceptance.py`: pure `healthy_sample`, `add_sample`, `summarize`; observed
  dates/minutes, decision coverage, exact ledger mappings, completed pair counts,
  cost totals, separate legacy results and conservative readiness status.
- `services/p2_demo_acceptance.py`: read-only consistent file snapshots, signed
  phase binding, bounded race retry, JSON/HTML publication, optional 60 s watcher;
  no broker connection, Telegram writes, order APIs or execution-process locks.
- `tests/test_p2_demo_acceptance.py`: 21 counting, integrity, costs, retention,
  redaction, file-read isolation, race, phase binding and watcher-stop regressions.
- `docs/p2_demo_acceptance.md`: owner runbook, real findings, limitations and next step.
- Ignored `data/p2/reports/acceptance/{observations.json,report.json,index.html}`:
  de-identified heartbeat/account samples, current source-derived aggregates/page.
- Ignored `.secrets/p2/acceptance_report.lock` / `acceptance_watch.lock`: independent
  report writer/watcher singleton. No change to demo/process/quotes locks.

## P1 repeated levels and setup states — 22 September 2026

- `src/trading_app/decision_episodes/setup_states.py`: `cluster_levels()` groups
  confirmed pivots using confirmation-time V; `separated_touches()` counts visits
  with spacing/departure; `LevelEvidence.update()` reconstructs asof zone/channel
  history; `SetupMachine.step()` evaluates one side/family; `SetupFrame.push()`
  handles24 independent states and gap resets; `SetupStream.push()` complete frames.
- `src/trading_app/decision_episodes/setup_dataset.py`: `build_setup_dataset()`
  verifies existing bound source, streams immutable monthly setup snapshots and
  reports transitions/missingness; `inspect_setup_dataset()` verifies artifacts.
- `src/trading_app/services/decision_episode_setup_dataset.py`: `main()` build/
  inspect CLI with readable side/family counts and first chronological examples.
- `tests/test_decision_episode_setups.py`:34 synthetic setup/third-touch/causality/
  mirrored-side/precedence/gap/immutability/failure tests.
- `docs/p1_setup_component.md`: formulas, explanation, commands, inspected results.
- `docs/p1_delivery_roadmap.md`: updated Phase1.1–1.2 progress;1.3 outcomes next.

Ignored output root:`data/features/xauusd/decision_episode_setups/`, with monthly
`YYYY-MM.setups.jsonl.gz`, `quality_report.json`, `manifest.json`. One frame row
contains24 states, both scales and sides; composite key checkpoint+timeframe.
No outcome labels, learned score, P&L or automatic execution are supplied here.

## P1 Phase1.1 chart runtime component — 22 September 2026

- `src/trading_app/decision_episodes/chart_features.py`: `Bar` validation;
  `FrameAggregator.push()` complete causal OHLC buckets; `ChartState.push()`
  indicator updates and delayed pivot confirmation; `snapshot()` raw/structure/
  channel-line/RSI-divergence values; `GraphFeatureStream.push()` broad M5 rows.
  No repeated-zone count/setup-state/label implementation is claimed here.
- `src/trading_app/decision_episodes/chart_dataset.py`: `source_chunks()` verifies
  bound M1 metadata/payloads; `iter_bars()` validates records/chronology;
  `build_chart_dataset()` immutable monthly feature-only shards and quality;
  `inspect_chart_dataset()` report/hash verification without raw source reads.
- `src/trading_app/services/decision_episode_chart_dataset.py`: `main()` CLI
  build/inspect, explicit partial/nontraining status, safe errors.
- `tests/test_decision_episode_chart.py`:24 synthetic math/causality/source/
  persistence/failure tests; no real MT5 or P2 needed.
- `docs/p1_chart_component.md`: real result, limitations, commands and examples.
- `docs/p1_delivery_roadmap.md`: six-phase finite plan, subphases and stopping rules.

Generated ignored directory:`data/features/xauusd/decision_episode_chart/` holds
monthly `YYYY-MM.features.jsonl.gz`, `folds.json` (intervals only, not admission),
`quality_report.json`, `manifest.json`. Never treat partial features as model-ready.

## P1 decision-episode build protocol — 22 September 2026

- `decision_episodes/__init__.py`: isolated offline P1 package, no MT5/P2 imports.
- `decision_episodes/specification.py`: `builder_specification()` freezes causal
  graph/setup formulas, label/fidelity rules, schemas, quality and ablations.
- `decision_episodes/protocol.py`: `development_folds()`, `build_protocol()` and
  `validate_protocol()` construct and validate the source-bound chronological lock.
- `decision_episodes/artifacts.py`: `bind_capacity_evidence()` checks only metadata;
  `write_protocol()`/`load_protocol()` implement atomic immutable publication/readback.
- `services/lock_decision_episode_build_protocol.py`: `lock_build_protocol()` and
  `main()` expose offline lock/inspect; no `.env`, trading or P2 dependencies.
- `tests/test_decision_episode_build_protocol.py`:16 offline chronology, provenance,
  tamper, atomic-write, identity and no-payload-access tests.
- `docs/p1_decision_episode_build_protocol.md`: actual artifact/result, plain-English
  purpose, complete file/function map, commands and next builder task.

Code paths above are relative to `src/trading_app/`. Existing P1/P2 code was not
modified. Shared notices describe coordination; no P2 runtime files were touched.

## Quote-refresh and rejection evidence — 22 September 2026

- `p2/demo/quote_guard.py`: bounded current-quote reads and DecisionRejected numeric
  diagnostics; no history substitution, order retry or freshness-limit increase.
- `native_checks.py` / `native_broker.py`: approved execution age, late quote refresh
  after slow account/history queries; stale monitoring stays read-only/nontradable.
- `engine.py`: numeric quote/distance rejection details and post-wait signal deadline.
- `controller.py`: attaches whitelisted quote evidence to source-bound demo_decision;
  journal retention/deletion governs it. `coordinator.py`: rehearsal age binding.
- `tests/test_p2_quote_refresh.py`:8 staleness, recovery, latency, deadline,
  disconnection, duplicate-send and diagnostic-persistence tests.
- `docs/p2_quote_refresh_repair.md`: incident evidence, uncertainty and restart steps.
- Ignored `data/p2/reports/missed_signal_quotes_20260922.json`: two bounded read-only
  broker-history windows, explicitly not the original runtime quote or fill evidence.

## Native pending lifecycle — 22 September 2026

- `p2/demo/pending.py`: fixed PENDING_V1 geometry, native LIMIT request construction,
  combined broker risk/margin checks and evidence predicates; no sends.
- `p2/demo/engine.py`: pending reservation, eligible unfilled replacement, durable
  cancellation and restart states; fills block replacement.
- `p2/demo/native_broker.py`: exact-ticket live/history evidence, bounded late-fill
  lookup, protected pending placement and durable REMOVE; no blind retries.
- `p2/demo/native_checks.py`, `coordinator.py`: read-only LIMIT rehearsal checks.
- `p2/demo/controller.py`: fresh linked cancellation, policy/count status; no reversal.
- `p2/demo/run_control.py`: verified terminal pending/partial recovery without reset.
- `services/p2_demo_run.py`: signed additive pending policy activation on owner startup.
- `services/p2_pending_check.py`: bounded read-only broker capability command; no ledger writes/orders.
- `services/p2_account_report.py`: pending policy/count displayed in existing account page.
- `tests/test_p2_pending_native.py`:31 native-shaped/controller/lifecycle/failure regressions.
- `docs/p2_native_pending.md`: current instructions, findings, failures and Phase2 next step.
- Ignored `data/p2/demo/owner_demo/pending_approval.json`: signed policy, existing settings
  binding; `data/p2/reports/pending_check.json`: sanitized read-only capability report.

## Pending-entry replay files — 22 September 2026

Under `src/trading_app/`:
- `p2/shadow/day_audit.py`: optional pending reservation/activation/expiry/cancel
  state in the shared offline replay; existing default market-only policy retained.
- `p2/shadow/pending_study.py`: fixed near/far x1h/4h grid and independent cases.
- `services/p2_pending_study.py`: retained-cohort inventory plus saved-data CLI.
- `services/p2_day_audit.py`: linked-cancel chronology and pending comparison tables
  in the existing source-bound report, with existing deletion/retention guards.
Other files: `tests/test_p2_pending_study.py` (16 regressions) and
`docs/p2_pending_entry_plan.md` (results, proposal, commands, next native package).

## Finite roadmap — 21 September 2026

`docs/p2_delivery_roadmap.md` defines nine delivery phases, separate operational
and ML completion points, bounded model fits/observation windows, phase exit
criteria, parallel hosting progression, and the P1 findings handoff. Existing
operator commands remain unchanged; this is a documentation-only update.

## Automatic daily report files — 21 September 2026

- `services/p2_day_report.py` (under `src/trading_app/`): separate read-only
  loopback HTTP page, automatic refresh worker, date rollover, safe errors and
  retained-source validation; no execution or Telegram collection endpoints.
- `services/p2_day_audit.py`: reusable `build` without the controller lock,
  incremental history overlap replacement, dynamic receipt counts/outcome summary.
  Existing `run` still publishes a one-off static report with its original lock.
- `tests/test_p2_day_report.py`:11 additional HTTP, privacy, rollover, failure,
  lock-isolation, outcome-count and incremental-collection regressions.
- `docs/p2_automatic_report.md`: owner commands, capabilities/limits and checks.
- Ignored `.secrets/p2/day_report.lock` and `day_audit.lock`: reporter singleton
  and analysis/cache ownership; independent of demo/recorder process.lock.

## Daily audit files — 21 September 2026

- `src/trading_app/p2/shadow/day_audit.py`: `simulate` reuses deterministic risk
  checks for chronological hypothetical portfolios; `pending_paths` separates
  pending-entry quote touches from unsupported executable orders.
- `src/trading_app/services/p2_day_audit.py`: read-only journal snapshot, retained
  signal selection, bounded MT5 history download, scenario replay and HTML charts.
- `src/trading_app/p2/storage/live_report_cache.py`: also invalidates the daily
  report on source changes/deletion; embedded charts share report lifetime.
- `tests/test_p2_day_audit.py`: 15 chronology, timing, policy and privacy regressions.
- `docs/p2_daily_audit.md`: measured 21 September findings, assumptions, commands
  and the next pending-entry comparison/parallel research plan.
- Ignored `data/p2/market/day_audit/YYYY-MM-DD/`: broker ticks and collection metadata.
- Ignored `data/p2/reports/day_audit/`: report.json, source binding and index.html
  with eight embedded charts; no separate image survives privacy invalidation.

## Fill-confirmation repair — 21 September 2026

Source paths below are under src/trading_app/:
- p2/demo/native_broker.py: exact-order bounded history fallback, verified position
  lookup, read-only confirmation retries, preserved initial lookup diagnostics.
- p2/demo/run_control.py: closed partial-pair recovery with exact ledger mapping,
  no missing-leg resend, preserved losses and updated account metrics.
- p2/demo/engine.py: preserve reviewed PARTIAL_PAIR_CLOSED settlement on restart.
- services/p2_demo_run.py: recovered financial status and actionable halt message.
- tests/test_p2_fill_confirmation.py: nine failure/recovery regressions; existing
  native fixture supports documented interval and keyword history signatures.

## Parser suffix and durable diagnostics — 18 September 2026

- p2/signals/parser.py: reviewed DOUBLE LOTSIZE suffix metadata; fixed owner lots unchanged.
- p2/storage/diagnostics.py: content-free independent append-only per-process error logs,
  runtime file/operation and causal OS details, rotation and stderr fallback.
- p2/storage/journal.py: atomic_json annotates/logs file errors; status_json tolerates
  exhausted PermissionError only for display snapshots, never financial commits.
- p2/recorder.py: operation/error history, optional unlimited reconnects with bounded
  backoff and reset on recovery. p2/demo/run_control.py selects that policy for continuous.
- p2/demo/controller.py: status-only writes, reconnect visibility and fault logging.
- services/p2_demo_run.py: session/command/report errors use persistent diagnostics.
- tests/test_p2_diagnostics.py plus parser/recorder/controller regression: seven new
  cases; full546 pass. Source modules are under src/trading_app/.

## Windows atomic replacement fix — 18 September 2026

`src/trading_app/p2/storage/journal.py`: replace_with_retry() preserves atomic
JSON commits through transient Windows PermissionError; bounded retry, no target
delete/truncate and no swallowed permanent fault. `services/p2_demo_run.py` under
src/trading_app: precise relative stack locations and numeric OS/Windows codes.
`tests/test_p2_atomic_replace.py`: transient/permanent/nonpermission fault tests
and real Win32 file-handle sharing denial/release. Four new tests; full P2 539 pass.

## Startup exception diagnostics — 18 September 2026

`services/p2_demo_run.py` (under src/trading_app): failure_diagnostics() records
exception class and repository-relative stack locations, excluding exception text
and locals. `tests/test_p2_demo_controller.py` checks locations/type are available
without leaking private error text or temporary paths. Twenty controller tests
passed. Operator guide explains generic P2_DEMO_SHADOW_FAILED and checked recovery.

## Opposite-signal review artifacts — 18 September 2026

- `docs/p2_opposite_signal_review.md`: evidence, conditional four-case comparison,
  unchanged execution policy and commands.
- Ignored `data/p2/reports/opposite_signals/`: HTML/JSON and source binding from
  the bounded saved-data analysis; no new service/collection command added.
- `src/trading_app/p2/storage/live_report_cache.py`: invalidates that report on
  source changes/privacy deletion.
- `tests/test_p2_opposite_report_privacy.py`: two passing invalidation tests.

No order-closing/reversal functions or changed execution settings in this task.

## Continuous demo files — 18 September 2026

- `src/trading_app/p2/demo/run_control.py`: cooperative async supervisor and
  conservative read-only, flat-account recovery; preserves uncertain-order halts.
- `services/p2_demo_run.py`: default continuous launcher, stop request, resume,
  Ctrl+C cleanup, watchdog and periodic report rebuild (under src/trading_app).
- `p2/demo/controller.py`: optional session deadline, bounded per-signal permits,
  stop guards, accurate eligibility status and retained per-revision decisions.
- `p2/demo/engine.py`, `native_broker.py`, `native_checks.py`: monitoring can use
  stale quotes while order entry still requires fresh quotes (under src/trading_app).
- `p2/storage/journal.py`: first demo decision retained with deletable source.
- `services/p2_account_report.py`: duration/heartbeat/stop/eligibility display;
  newer account inspection wins over an older controller snapshot.
- `tests/test_p2_demo_continuous.py`: 16 fake-native/supervisor/recovery tests.
- `docs/p2_demo_operator_guide.md`: current owner start/stop/report/Monday guide.
- Ignored `data/p2/demo/owner_demo/stop_request.json`: graceful stop request;
  `data/p2/reports/demo_restart.json`: latest checked-recovery result.

No Windows autostart, VPS or multi-account execution added. No .env edits.

## Entry-distance comparison files — 18 September 2026

- `p2/shadow/entry_distance.py`: flat/percentage grid, midpoint conversion,
  exact first-attempt acceptance-mask reuse, extra-entry outcome summaries.
- `p2/shadow/entry_delay.py`: records simulated/possible entry presence.
- `services/p2_entry_delay.py`: `--entry-grid --delay 60` and six-cap HTML/JSON.
- `p2/storage/live_report_cache.py`: privacy/source invalidation for this report.
- `tests/test_p2_entry_distance.py`: nine offline tests, including direct replay
  equivalence and complete fake service/report generation.
- `docs/p2_entry_distance_comparison.md`: experiment, measured results, commands.
- Ignored `data/p2/reports/entry_distance/`: saved report, HTML and source binding.

Python module paths above are relative to `src/trading_app/`. No trading settings
changed. 21 focused entry tests passed; the real comparison has 127/139 sources.

## Delivery/revision correction files — 18 September 2026

p2/shadow/entry_delay.py and services/p2_entry_delay.py: six fixed delay audit,
prior barrier diagnostics, immutable retained-cohort validation and local report.
storage/live_report_cache.py: delay report privacy invalidation. demo/engine.py:
separate publication/processing deadlines. demo/coordinator.py conflicting_revision:
parsed contract equality; controller.py: uses equality for proof/execution.
telegram_gateway/telethon_source.py: reconnect source-time boundary. p2_demo_run.py:
guarded timing-only migration before any execution; preserves signed approval and
account/loss anchor. p2_demo.py/p2_account_report.py: corrected default/labels.
test_p2_entry_delay.py and demo/recorder tests cover minute-delayed entry, ambiguity,
privacy, equivalent/changed edits, backlog, processing age and migration guards.
[Measured results](p2_entry_delay_correction.md).

## Approved demo controller files — 18 September 2026

p2/demo/controller.py: signed consent, account binding, retained fresh-rehearsal
proof, durable execution engine dispatch, periodic reconciliation and status.
services/p2_demo_run.py: approve/run/status/stop, single-writer locks, bounded
worker/watchdog and report refresh. native_broker.py: rechecks controller guard
before native sends. native_checks.py: bounded real-time wait for small future
quote timestamps; original clocks retained, no negative age accepted.
p2_account_report.py: approved settings, controller heartbeat/mode/attempts/costs.
tests/test_p2_demo_controller.py: 17 synthetic controller/fault/clock tests;
test_p2_account_report.py adds approval/controller escaping test. Full P2: 494 pass.
[Operational guide](p2_demo_controller.md). Existing P1 files remain untouched.

## Native demo adapter files - 18 September 2026

p2/demo/native_broker.py: explicit disarmed demo adapter, permit/account/intent
checks, at-most-once send attempts, stable position/deal evidence, persistent loss
budget. engine.py: carries source expiry and prepares both native request plans.
services/p2_demo_account.py: bounded read-only inspection and scoped reconciliation.
p2_account_report.py: observed balance and tracked signed cost fields.
tests/test_p2_native_broker.py: 21 fake-native lifecycle/failure/inspection tests;
recorder AST guard permits order_send only inside the explicit demo adapter.
[p2_native_demo.md](p2_native_demo.md): current commands, evidence and remaining work.

## Local owner report page - 18 September 2026

services/p2_account_report.py: saved() bounds JSON input; render() whitelists and
escapes display fields; build() writes the local HTML atomically under a report
lock. tests/test_p2_account_report.py: missing/invalid inputs, escaping/private
field exclusion and repeated generation. docs/p2_account_report.md: page commands
and limitations. Future account isolation/billing boundaries documented in
 deployment_and_multiuser_plan.md; neither is implemented by this page.

## Native request checks and live coordinator - 18 September 2026

p2/demo/native_checks.py: native read-only account/quote/exposure snapshot and
combined margin/SL-risk calculations plus two order_check calls. demo/coordinator.py:
ShadowRecorder links new live receipts to candidate/plans and saves decisions.
storage/journal.py save_demo_check: first decision retained/scrubbed with its source.
services/p2_demo_shadow.py: bounded foreground run/status, writer locks and watchdog.
tests/test_p2_demo_shadow.py: native/arrival/privacy fault fixtures. Guide:
[p2_demo_shadow.md](p2_demo_shadow.md). Actual submission remains unimplemented.

## P2 demo-core files — 17 September 2026

p2/demo/engine.py: freshness, deterministic risk, durable intent, duplicate and
restart reconciliation, persistent stop. demo/fake.py: invented broker faults.
services/p2_demo.py: unapproved proposal and bounded read-only MT5 preflight.
tests/test_p2_demo.py: fifteen tests. Native submission/coordinator remain pending.
[Functions, evidence and commands](p2_demo_core.md).

## Fixed Exness stop-study files — 17 September 2026

p2/shadow/stop_study.py selects, collects and compares fixed signal windows;
stop_study_report.py renders the managed timing table. services/p2_stop_study.py
adds freeze/collect/report with bounded workers and source guards. Historical
replay adds an explicit stop policy; live_report_cache scrubs study reports.
tests/test_p2_stop_study.py adds eleven tests. [Guide](p2_stop_study.md).

## Exness historical batches — 16 September 2026

p2/shadow/exness_history.py reads bounded batches, preserves actual receipt and
raw conflicts, summarizes dates/quality and verifies stored hashes.
services/p2_exness_check.py selects count/range and bounded historical dates;
tests/test_p2_exness_history.py adds seven tests. Raw batches remain ignored under
data/p2/market/exness_probes. [Guide and evidence](p2_exness_history.md).

## Exness Stage 1 files — 16 September 2026

`services/p2_exness_check.py` adds demo discovery/sparse history probes with a
60-second child-process deadline, progress checkpoints and cleanup. Capture/loop
CLIs add broker overrides; input/scenario/replay/series prevent broker mixing.
Legacy history/cost/feasibility sources remain ICMarkets-only. Ten Exness tests in
`tests/test_p2_exness.py`. [Full map, results and commands](p2_exness_setup.md).

## Current P2 roadmap — 16 September 2026

`docs/p2_plan.md` is the canonical current Exness demo roadmap, including three
stage deliverables, fixed historical comparison, limits, gates and timing caveats.
P2/shared handoffs link it. Existing runtime remains ICMarkets-only/read-only;
Exness adaptation and demo execution are planned, not implemented. No runtime
files or commands were introduced by this documentation update.

## P2 quote readiness files — 15 September 2026

`p2/shadow/quote_readiness.py: inspect_readiness()` derives saved-window clock,
quality and connection diagnostics; `services/p2_capture.py` adds readiness CLI
and ignored report JSON. `LocalMT5Source.poll()` in `quote_capture.py` records a
connection boolean and rejects cached quotes without confirmed connection.
`services/p2_capture_loop.py` stops rotation on unusable quote segments.
`tests/test_p2_quote_readiness.py` plus capture/loop tests cover five new cases.
[Full guide](p2_capture_loop.md).

## P2 capture rotation files — 15 September 2026

`services/p2_capture_loop.py` coordinates bounded paired segments, atomic hashed
checkpoints, status and explicit resume. `p2/shadow/quote_capture.py: capture()`
now links the durable START before polling via `on_started`; `services/p2_capture.py`
forwards it. `tests/test_p2_capture_loop.py` covers six rotation/recovery cases.
Ignored state: `data/p2/market/loops/<loop-id>/state.json`; lock:
`.secrets/p2/capture_loop.lock`. Full explanation: [p2_capture_loop.md](p2_capture_loop.md).

## P2 shadow entry integration — 15 September 2026

p2/shadow/inputs.py validates explicit market entry/cap; replay.py applies it after receipt-time safeguards; scenario.py preserves legacy settings and freezes new policy before capture. tests/test_p2_shadow_market_entry.py adds nine tests. Guide: [p2_shadow_market_entry.md](p2_shadow_market_entry.md).


## Latest P2 bounded market-entry files (15 September 2026)

- p2/shadow/historical_replay.py: Scenario requires explicit cap for market-on-
  availability; reconstruct attempts the first actionable slipped quote, rejects
  terminally beyond the cap, keeps existing lifecycle/ambiguity handling. v1.2.0.
- services/p2_historical_replay.py: entry_variants/run and CLI compare old policies
  plus deduplicated supplied caps, enforce bounds, persist and verify all results.
- p2/shadow/path_report.py: classify recognizes ENTRY_DEVIATION_LIMIT as policy
  rejection, not a loss. Existing charts reconstruct the saved new policy.
- tests/test_p2_market_entry.py: ten tests incl. both sides, no retry, expiry,
  geometry, stop losses, first-quote ambiguity and saved report reproduction.
- docs/p2_market_entry.md: actual four-policy findings, first historical TP1-then-
  SL case, exact commands and next prospective integration. 369 P2 tests passed.


## Latest September 9 evidence and quote explanations (13 September 2026)

- p2/shadow/path_report.py: entry_quote_summary describes post-edit-plus-latency
  entry-side quotes, adjusted for scenario spread; build_case persists the result.
  Range bracketing never invents a quote, entry permission or fill. Version 1.2.0.
- p2/shadow/path_report_render.py: readable quote count/range/zone-touch explanation
  alongside each event ledger, with full-window scope/permission limits.
- tests/test_p2_entry_quote_summary.py: five boundary/side/latency/absence tests;
  full P2 suite 359 passed. Existing entry engine and parser unchanged.
- docs/p2_september09_evidence.md: all six results, earlier-study overlap, commands,
  actual data coverage and next explicit entry-policy comparison.
- Ignored raw history A=20260913T150809Z-2ce3bb73 and B=20260913T151031Z-7988b630.
  Current data/p2/reports/signal_paths holds A's five cases; B's prior chart was
  verified then replaced. Existing privacy/source-binding rules remain.


## Latest P2 date-selection files (13 September 2026)

- services/p2_history.py: validate_publication_date/choose/run validate canonical
  UTC source day, filter before skip/count, persist and inherit selection, reject
  conflicting overrides and preserve latest pointer on empty selection.
- services/p2_historical_replay.py: calculate and sensitivity use manifest date.
- services/p2_signal_report.py: bound selection and JSON retain manifest date.
- tests/test_p2_date_cohort.py: eight offline validation/UTC/resume/extension/
  replay/report/empty-date regression tests; full P2 suite 354 passed.
- docs/p2_date_cohort.md: actual September 10 five-signal evidence, chronology,
  implementation, tested commands, limits and next date. Runtime pages remain in
  ignored data/p2/market/history/20260913T135915Z-df01da8f; current derived report
  is data/p2/reports/signal_paths. Existing unrelated dirty/P1 files preserved.


## Latest expanded-evidence files (13 September 2026)

- src/trading_app/services/p2_history.py: scales the batch row ceiling by selected
  signal count, capped at 1.25M; existing independent page/window limits stay.
- src/trading_app/p2/shadow/path_report.py: timing_summary/build_case save elapsed
  entry/TP/SL seconds, keep later uncredited touches and ambiguity separate.
- src/trading_app/p2/shadow/path_report_render.py: all-signals overview above charts.
- tests/test_p2_history.py and tests/test_p2_signal_report.py: five new regression
  tests; 346 full P2 tests pass.
- docs/p2_expanded_signal_evidence.md: new real cohort, exact times, conditional
  money, implementation, already-run commands, limits and evidence-first next step.
- Ignored data/p2/market/history/20260913T131639Z-63269a25: actual 600-page run.
- Ignored data/p2/reports/signal_paths: verified JSON, HTML and five PNG charts.

No new dependency/.env key or P1/execution/ML code. Shared dirty work preserved.

## Latest P2 continuity files (13 September 2026)

- src/trading_app/p2/shadow/capture_series.py: combine validates bounded ordered
  captures, identical policies/facts, deduplicates identical boundary quotes and
  records receipt windows/downtime for one deterministic replay.
- src/trading_app/services/p2_live_report.py: bundle and run load/verify the series,
  bind all ordered run IDs/digests and rebuild on check; repeated --run-id CLI.
- src/trading_app/p2/shadow/live_report.py: evaluate selects only recorded receipt
  windows; render shows windows/gaps, active SL, unresolved status and leg exit times.
- tests/test_p2_capture_series.py: 15 new offline tests; full suite 341 passing.
- docs/p2_capture_series.md: actual saved-data results, functions, commands and limits.
- docs/p2_scenario.md: clarifies existing combined risk reservation semantics.

The existing managed live_shadow folder/privacy invalidation is reused. No new
runtime cache, scenario keys, dependency, P1 edit or order path was introduced.

## Latest P2 pre-capture scenario files (12 September 2026)

- p2/shadow/scenario.py (under src/trading_app): draft/validate/load/bind/resolve/
  bound_assumptions; explicit parameters, measured facts, provider and snapshot checks.
- services/p2_scenario.py: offline draft/check, readable ignored JSON, no overwrite,
  missing-field reporting, per-leg and combined lot labels.
- p2/shadow/quote_capture.py and services/p2_capture.py: optional --scenario for
  paired collection; validate and persist settings before sampling, verify on export.
- p2/shadow/live_report.py and services/p2_live_report.py: automatic frozen settings,
  provider validation, no replacement scenario, truthful chronology/coverage labels.
- tests/test_p2_scenario.py: 14 new offline tests; 326 full P2 tests passed.
- docs/p2_scenario.md: implementation, operator guide, fields, actual results/limits.
- Ignored data/p2/market/shadow_scenario.json: actual incomplete owner-editable draft.
  Future capture.jsonl START records embed a complete independent settings snapshot.

No dependencies/.env keys, P1 edits, execution or ML. Shared docs remain mixed
with prior uncommitted work and must not be staged wholesale.

## Latest P2 live-capture report files (12 September 2026)

- src/trading_app/p2/shadow/live_report.py: evaluate selects first live receipts,
  binds scenario/window/facts, invokes existing receipt replay; render makes
  escaped local coverage/money tables and explicit TP1+TP2=total lot labels.
- src/trading_app/services/p2_live_report.py: build/check, raw capture/scenario
  validation, shared locks, atomic source-bound files and independent recomputation.
- src/trading_app/p2/storage/live_report_cache.py: fixed-file deletion/reconciliation;
  journal.py calls it before mutations and during compaction.
- tests/test_p2_live_report.py: ten new tests; total 312 P2 tests pass.
- docs/p2_live_report.md: real stale-price/no-live-signal smoke results, limitations,
  exact commands, explicit scenario workflow and remaining continuity/policy work.
- Ignored data/p2/reports/live_shadow/: index.html, report.json, binding.json.

No dependencies, .env keys, P1 runtime changes, orders or training.

## Latest P2 replay money files (12 September 2026)

- src/trading_app/p2/shadow/replay_money.py: MoneySource read-only profit adapter;
  case_money uses verified simulated leg exits, attach_money captures current
  broker basis, summarize withholds incomplete totals. Published fees stay conditional.
- src/trading_app/services/p2_signal_report.py: optional --lots/--risk-budget-usd
  and terminal/server overrides; same source-bound managed files/checks/locks.
- src/trading_app/p2/shadow/path_report_render.py: aggregate and per-case money
  tables alongside chronology/charts, explicit historical/current/account limits.
- tests/test_p2_replay_money.py: nine new tests; total 302 P2 tests pass.
- docs/p2_replay_money.md: actual five-signal money results, functions, commands,
  privacy behavior, missing portfolio/risk/shadow integration.
- Ignored data/p2/reports/signal_paths/report.json and index.html: money embedded
  in existing source-bound set; no detached signal-money artifact introduced.

No .env, dependencies or P1 runtime changes. No orders or training.

## Latest P2 broker feasibility files (11 September 2026)

- src/trading_app/p2/shadow/broker_feasibility.py: request/structural_issues validate
  geometry/volume/tick rules; FeasibilitySource/probe call read-only MT5 profit and
  margin; assess compares two sourced published tariffs with unknown pricing/risk.
- src/trading_app/services/p2_broker_feasibility.py: probe/check CLI, explicit
  terminal/server overrides, existing writer lock, atomic checksummed snapshot,
  recomputed assessment, private-error suppression.
- tests/test_p2_broker_feasibility.py: 11 new tests, full 293 P2 tests pass.
- docs/p2_broker_feasibility.md: functions, actual hypothetical example, results,
  costs, commands, API references, limits and next replay/shadow binding.
- data/p2/broker_feasibility/latest.json: ignored current hypothetical snapshot.
- .env.example: pricing-example comments only; both broker blocks unchanged.

No P1 changes, deal-history search, orders or training. No new dependencies.

## Latest P2 account cost evidence files (10 September 2026)

- src/trading_app/p2/shadow/account_costs.py: CostSource read-only adapter;
  collect bounds/paging/identity/privacy; decimal_text and summarize retain
  missing/signed costs and separate entry categories without inferring a tariff.
- src/trading_app/services/p2_account_costs.py: collect/check CLI, explicit P2
  terminal overrides, shared writer lock, atomic snapshot and recomputed checksum
  verification. No execution, Telegram or P1 data dependency.
- tests/test_p2_account_costs.py: 15 new tests; total 282 P2 tests pass.
- docs/p2_account_costs.md: actual 31-day empty-history result, teaching guide,
  source/receipt distinctions, commands already run and next broker/risk step.
- Ignored data/p2/account_costs/latest.json: latest sanitized broker-cost snapshot;
  failed captures preserve prior output. No account or deal identifiers persisted.

No dependencies or .env keys added. Broker blocks and pre-existing work preserved.

## Latest P2 automatic signal-path reporting files (10 September 2026)

- src/trading_app/p2/shadow/path_report.py: classify, scenario_events, build_case,
  display_points produce chronology/outcomes and extrema without new decisions.
- src/trading_app/p2/shadow/path_report_render.py: chart and html_report generate
  local PNGs and escaped HTML; no message bodies, scripts or remote resources.
- src/trading_app/services/p2_signal_report.py: build/check validates/reconstructs
  saved scenarios, renders known files and verifies their checksum binding.
- src/trading_app/p2/storage/report_cache.py: fixed-file invalidation/reconciliation;
  src/trading_app/p2/storage/journal.py calls it before mutations and on reopen.
- tests/test_p2_signal_report.py: 16 new tests; total 267 P2 tests pass.
- pyproject.toml: optional reports extra (Matplotlib); existing venv used.
- docs/p2_signal_report.md: actual findings, commands, privacy and scope limits.
- Ignored data/p2/reports/signal_paths/: one current managed HTML/JSON/PNG set and
  checksum binding. Existing visual_review manual snapshots are separate.

No P1 runtime edits, .env changes, training or execution functions.

## Separate P1/P2 six-month proposal (10 September 2026)

- docs/p1_p2_six_month_research_plan.md: owner-requested long-term objective,
  prospective evidence, causal P1 features, permitted dataset definition,
  chronological evaluation and gates; preserves both projects' immediate scope.
  No executable collection/training service is added by this plan.

## P2 visual chronology review artifacts (10 September 2026)

- docs/p2_chronology_review.md: owner questions, actual chronology/payoff evidence,
  Telegram terms references, premium onboarding and next automatic-report scope.
- Ignored data/p2/reports/visual_review/five_signal_price_paths.png: full/position
  views of five saved paths with original/moved SL and exact exit markers.
- Same private folder timeline.md / timeline.json: duration table / exact UTC
  event ledger; plot_input.json: verified display-reduced quotes, not training data.
- Same folder render_charts.py / plot_dependencies/: one-off renderer and isolated
  Matplotlib packages; production venv/config untouched. Source deletion/retention
  must also remove these static derived snapshots. Automated invalidation pending.

No production runtime code changed; previous 251-test result remains current.

## Latest P2 extended-history files (10 September 2026)

- src/trading_app/services/p2_history.py: validate_bounds distinguishes regular/
  extended windows; run creates source-bound child manifests, inherits whole
  pages, pauses at page budget, resumes and independently verifies complete runs.
- src/trading_app/p2/shadow/history.py: bounded extended batch/window row limits;
  raw source times, receipts and coverage remain preserved.
- src/trading_app/p2/shadow/historical_replay.py: Scenario.entry_policy and
  reconstruct support strict-zone or observed-touch/slipped-market experiments.
- src/trading_app/services/p2_historical_replay.py and p2_sensitivity.py: explicit
  --entry-policy option, counts both modes in grid bound, frees first quote cache
  before independent saved verification. No order or training functions.
- tests/test_p2_extended_history.py: ten extension/policy/source/privacy tests;
  full P2 suite 251 passing tests.
- docs/p2_extended_history.md: purpose, actual results, all commands and limits.
- Ignored data/p2/market/history/20260910T103112Z-598a3155: 1525 hashed pages and
  child manifest extending the same five signals; parent files preserved.

P1 code and both broker example blocks are unchanged.

## Latest P2 chronological batch and sensitivity files (10 September 2026)

- services/p2_history.py: choose/run now support --skip-signals with saved manifest
  offsets and compatibility with old manifests; bounded five-signal batches.
- services/p2_sensitivity.py: grid_choices validates/deduplicates combinations;
  main exposes a maximum 24-scenario offline comparison with unknown fees supported.
- services/p2_historical_replay.py: calculate shares verified quote reads per pass
  and honors saved offsets; run persists/recomputes the grid; summary exposes
  candidate-entry diagnostics and retains unresolved/unknown results.
- p2/shadow/historical_replay.py: version 1.0.1 exposes exact-price entry width,
  unchanged entry policy and candidate quote/slippage rejection diagnostics.
- tests/test_p2_sensitivity.py: eight new selection/resume/grid/accounting/privacy/
  saved-verification/entry-diagnostic tests; total P2 suite 241 passes.
- docs/p2_sensitivity.md: full implementation, actual results, commands/limits.
- Ignored data/p2/reports/sensitivity_summary.json: latest aggregate comparison;
  private details stay in source-invalidated journal.lifecycle.historical_replay.
- Ignored data/p2/market/history/20260910T090820Z-4beb0519: completed 175-page
  next-five run with selection offset 3. Quotes/history timestamps remain honest.

Python paths above are relative to src/trading_app. No P1 runtime or env edits.

## Latest P2 managed historical replay files (10 September 2026)

- src/trading_app/p2/shadow/historical_replay.py: Scenario validates explicit
  spread widening/latency/slippage/optional price-unit cost; reconstruct applies
  source-time updates, two allocations, delayed survivor stop, conditional price
  accounting and bounded timestamp-order alternatives with numeric equivalence.
- src/trading_app/services/p2_historical_replay.py: scenarios requires reference
  evidence; calculate loads verified windows; summary counts signals once and
  reports price ranges; run verifies history, persists/recomputes source-bound
  private results and aggregate JSON; main exposes offline CLI and safe errors.
- src/trading_app/services/p2_history.py: preserve historical_replay only when
  the saved history review is identical; source/reference changes invalidate it.
- tests/test_p2_historical_replay.py: 23 new tests; full P2 suite 233 passes.
- docs/p2_historical_replay.md: actual scenario findings, all functions/commands,
  cost units, privacy/locks, limitations and next development step.
- Private journal.lifecycle.historical_replay: per-signal paths/alternatives,
  costs and source/page/reference bindings, invalidated by source privacy changes.
- Ignored data/p2/reports/historical_replay_summary.json: aggregate conditional
  outcomes, no detached message-linked export or claimed account P&L.

P1 runtime and .env/example unchanged. No ML, deployment or execution paths.

## Latest P2 historical broker-price files (10 September 2026)

- src/trading_app/p2/shadow/history.py: HistoricalSource bounded tick pages with
  explicit historical clock/batch receipts; page hashing/reopen, window loader,
  duplicate/tie/gap evidence, mean-per-millisecond descriptive context, initial
  entry/TP1/TP2/SL threshold grouping and independent live reference comparison.
- src/trading_app/services/p2_history.py: choose uses publication recency;
  directory_for validates local paths; review_records rebuilds saved windows;
  run handles locks/source binding/retention, collect/resume/inspect/reference,
  source cleanup, current facts, journal cache and independent saved verification.
- tests/test_p2_history.py: 20 fake tests; total P2 suite now 210 passes.
- docs/p2_history.md: actual historical/quote-feed findings, files/functions,
  commands/limits/resume/failures, interpretation and remaining work.
- Ignored data/p2/market/history/<run-id>: hashed pages, manifest/current symbol
  facts/status and optional clock reference raw/validation files; own latest pointer.
- Private journal.lifecycle.history_review.records: source-invalidated per-signal
  context/initial-level observations and source/page/reference fingerprints.
- Ignored data/p2/reports/history_summary.json: aggregate report with reference
  spread mismatch and null win rate/P&L. Existing P1/runtime/env files untouched.

## Latest P2 context files (10 September 2026)

- src/trading_app/p2/shadow/context.py: measure selects strictly pre-publication
  quotes and computes descriptive metrics/coverage; build_context binds sources,
  separates retrospective claims and historical basis; summarize emits counts.
- src/trading_app/services/p2_context.py: run validates/rebuilds a saved capture,
  handles both writer locks and retention, persists context inside the existing
  privacy-invalidated lifecycle cache, preserves matching replay and recomputes
  saved results; main exposes offline provider/run/mandatory-lookback CLI.
- src/trading_app/services/p2_context_selftest.py: numeric invented-path checks,
  persistence/rebuild and deletion-invalidation selftest.
- tests/test_p2_context.py: 19 context/chronology/coverage/privacy/CLI tests.
- docs/p2_context.md: detailed scope, actual 190-test and saved-data evidence,
  commands, metric definitions, caveats and next data-acquisition step.
- Ignored journal.lifecycle.market_context.records: private per-signal metrics,
  cutoff/revision/claims and source/capture fingerprints; no detached export.
- Ignored data/p2/reports/context_summary.json: aggregate real report;
  context_selftest.json: invented measurements. Re-run after source changes.

Existing P1 code and broker examples unchanged. Full context is not implemented:
repeated-level/channel/breakout-retest rules and matching historical acquisition
remain planned. This descriptive report does not gate provider signals.

9 September documentation refinement: docs/p2_plan.md now specifies pre-signal
market-context analysis, separate TP1/TP2/SL evidence and unknown-data categories,
and the conditional independent/licensed-data ML boundary. Handoffs/research plan
reflect it. No new runtime file/function was implemented in this refinement.

## Latest P2 paired collection files (9 September 2026)

- src/trading_app/p2/shadow/quote_capture.py: LocalMT5Source validates demo identity,
  stable account and symbol facts; poll preserves original/source/receipt times.
  CaptureLog/read_log fsync and verify complete hash-linked commits; capture runs
  bounded polling/retries/cleanup; materialize deduplicates with first receipt,
  verifies chronology, exports saved quotes and a deliberately incomplete scenario.
- src/trading_app/services/p2_capture.py: run/paired_jobs coordinate quote and
  Telegram collectors with writer locks and cancellation; selected_run validates
  local run paths; main exposes record/status/inspect and invocation-only overrides.
- src/trading_app/services/p2_capture_selftest.py: fake clock/source and saved-file
  durability selftest without external connections.
- tests/test_p2_capture.py: 20 adapter, clock, persistence, privacy and cleanup
  tests; full P2 suite now 171 passed.
- docs/p2_quote_capture.md: scope, actual clock/terminal findings, real results,
  every capture command, supported fields, common failures and remaining work.
- Ignored data/p2/market/<run-id>/: capture.jsonl immutable-source hash chain,
  validated quotes.jsonl, summary.json and replay_assumptions.template.json.
  latest.json selects newest run; data/p2/reports/capture_summary.json holds paired
  overlap counts; capture_selftest.json is invented. state/quotes_status.json is
  the quote heartbeat; existing Telegram journal/status keep existing privacy.

Existing parser/lifecycle/offline simulator remain available. No P1 code edits,
.env/example edits or new dependencies for this slice. Current results/next step:
p2_handoff.md. These newest entries supersede old pending-capture notices below.

## Latest P2 bid/ask replay files (9 September 2026)

- src/trading_app/p2/shadow/inputs.py: strict Assumptions/Quote schemas, bounded
  load_inputs, UTC timestamp validation, ordered quote validation and fingerprints.
- src/trading_app/p2/shadow/replay.py: replay merges available instructions/quotes,
  simulates two TP allocations/costs and guarded amendments, explains exclusions,
  rejects and incomplete outcomes; summarize emits safe aggregate counts.
- src/trading_app/p2/shadow/synthetic.py: invented messages, quotes and explicit
  non-production assumptions for accounting/leakage/privacy tests.
- src/trading_app/services/p2_shadow_replay.py: run/main offline CLI, shared writer
  lock/retention/auto parsing, input-path restrictions, source-bound journal cache,
  durable reopen/recompute verification and aggregate shadow_replay_summary.json.
- src/trading_app/services/p2_shadow_selftest.py: run_selftest reconciles invented
  27.46 USD net, durable replay, no duplicate projection and purge; shadow_selftest.json.
- tests/test_p2_shadow_replay.py: 41 new tests; 151 total P2 tests pass (3.548s).
- docs/p2_shadow_replay.md: behavior, complete input contract, file/function teaching,
  already-run/optional/future commands, actual results, limitations and next step.

Real private replay stays at lifecycle.shadow_replay in the existing ignored raw
journal; existing source/privacy invalidation covers it without modifying P1.
A lifecycle-only rebuild replaces that derived cache. Actual audit: 12 signals
excluded as backfill, zero quotes/P&L. No new .env settings or dependencies.
Next: BUILD_P2_PAIRED_READ_ONLY_QUOTE_CAPTURE, with measured scenario evidence.

## P2 lifecycle files/functions (9 September 2026)

- signals/updates.py: provider_update full-matches reviewed compound and contextual
  update forms; reported profit/lot wording never becomes our P&L or risk input.
- signals/parser.py: version 1.2.0 ParseResult carries ordered compound operations.
- signals/lifecycle.py: build_lifecycle resolves provider-scoped explicit replies
  and replays receipts/revisions; summarize returns aggregate counts;
  verify_saved_lifecycle validates durable source hashes, links and availability.
- storage/journal.py: source_fingerprint/save_lifecycle store a rebuildable view;
  _apply/_append/compact invalidate and scrub cross-message dependencies when raw
  or parsed rows change, including privacy deletion/expiry/purge.
- services/p2_lifecycle.py: run/main offline CLI with lock, retention, automatic
  parsing, replay, durable reopen/verification and lifecycle_summary.json.
- services/p2_lifecycle_selftest.py: invented persisted claim/entry-stop/close/orphan
  timeline, repeat-write and purge invalidation checks; lifecycle_selftest.json.
- tests/test_p2_lifecycle.py: 27 new tests; 110 total P2 tests pass.
- docs/p2_lifecycle.md: complete behavior, commands, actual results and limitations.

Module paths above are under src/trading_app/p2/ for signals/storage and under
src/trading_app/ for services. Reports are ignored data/p2/reports/ artifacts;
the real private lifecycle view lives in the existing raw journal and contains
references/derived fields, not copied raw bodies. Real replay: 12 signals and 9
updates, no broker fills/orders. Next is bid/ask shadow replay.

Latest 8 September: parser.py 1.1.0 adds exact provider heading/footer recognition
and SL @ support. It rejects arbitrary surrounding prose rather than searching
for BUY/GOLD anywhere. synthetic.py uses invented-price examples in that layout;
test_p2_parser.py adds three positive/negative envelope tests (83 total P2 tests
pass). Real saved pass: 12 distinct signals parsed, one invalid SELL SL rejected;
three saved output examples verified against reviewed source bodies. Commands
and privacy-linked persistence unchanged. See p2_parser.md for current behavior.

8 September diagnostic refinement: parser.py currently requires the gold BUY/SELL
header on the first line. Agent-run local body-structure inspection found 13
supported headers below line one and none on line one among 200 retained revisions.
Only counts reached model context. No new runtime file/function or test change;
safe handling of preceding text is the next parser investigation.

## P2 parser files and functions (8 September 2026)

- `src/trading_app/p2/signals/parser.py`: ParseResult/parse_observation, versioned
  explicit gold grammar, Decimal geometry/expiry, reference-only reply updates.
- `src/trading_app/p2/signals/pipeline.py`: observation_from_row restores enums/
  dates; parse_journal processes selected revisions and reports aggregate coverage.
- `src/trading_app/p2/storage/journal.py`: new save_signal_parses validates source
  links and stores signal_parse/signal_parsed_at in source rows. Existing privacy
  compaction, deletion, expiry and purge therefore cover derived fields too.
- `src/trading_app/p2/signals/synthetic.py`: invented BUY/SELL/updates/rejection
  fixtures, observation factory and cases with expected classifications.
- `src/trading_app/services/p2_parse.py`: run/main offline CLI, shared writer lock,
  retention and aggregate parser_summary.json; safe error output.
- `src/trading_app/services/p2_parser_selftest.py`: run_selftest reopens temporary
  synthetic storage, checks repeat/purge behavior, saves parser_selftest.json.
- `tests/test_p2_parser.py`: 25 tests for grammar, ambiguity, expiry, provenance,
  privacy, replay/failure, scope, locks and safe reporting. Total 80 P2 tests pass.
- `docs/p2_parser.md`: supported syntax, limits, exact commands, actual results,
  saved artifacts, conflict/error guidance and next work.

Reports are ignored data/p2/reports/ artifacts. Only the invented selftest report
contains example texts/prices; real report contains counters only. Raw journal
parsed fields remain private and source-attached, never an ML export. Real parser
accepted zero of 200 revisions; channel format coverage is the next work item.

8 September latest P2 verification: p2_handoff.md/p2_plan.md and shared handoff,
commands/research plan now record an agent-run real 60-second connection and
metadata-only durable Journal replay. 200 historical revisions persisted; no
live event arrived; 55 offline tests passed. Runtime functions were unchanged.
Ignored data/p2/raw/journal.jsonl holds the local revisions/checkpoints;
data/p2/state/status.json holds safe heartbeat/counters. Do not expose journal
message bodies or .secrets/p2 sessions to agents. Next is a synthetic-fixture
deterministic parser, while live-event verification remains pending.

8 September documentation-only evidence update: p2_handoff.md and shared handoff/
commands/research plan now record successful owner-operated Telegram channel
discovery. No runtime/function changes or new tests. Selected numeric ID belongs
in ignored `.env`, not the tracked file map; raw channel messages remain unopened.

## P2 authentication configuration correction (8 September 2026)

`p2/config.py`: `LoginSettings` and `load_login_settings()` validate API ID/hash
only and keep an empty update allowlist during authentication/discovery.
`services/p2_recorder.py`: login/channels select that loader; history/record keep
the full recorder validation. `tests/test_p2_recorder.py` adds four regression
tests (55 total P2 tests passed). `.env.example` and P2 runbook/handoff clarify
the staged setup. No real login or channel-content inspection occurred.

## P2 recorder additions (7 September 2026)

Current status: local recorder implemented/offline verified; owner-login smoke
pending. No parser, shadow evaluator, broker connection or orders. Old scaffold
descriptions below are historical where superseded by this table.

| File/function | What changed and why |
| --- | --- |
| `src/trading_app/p2/config.py` | `load_recorder_settings()` reads P2-only config, `validate_providers()` rejects ambiguous mappings, `local_path()` rejects runtime path escapes; secrets omitted from repr/errors. `load_retention_days()` supports offline maintenance. |
| `src/trading_app/p2/schemas.py` | Adds distinct privacy REDACT, delivery context, adapter/media version fields, album and cross-channel reply IDs. Existing aware source/receipt clocks preserved. |
| `src/trading_app/p2/storage/journal.py` | `Journal.commit()` stores revisions and checkpoint in one fsynced raw-file transaction; `_apply()` replays; `compact()` atomically scrubs removed content. `redact()`, `expire()` and `purge_provider()` prevent replay resurrection; `record_policy()` stores nonsecret source/retention review. `WriterLock` prevents competing local processes. |
| `src/trading_app/p2/telegram_gateway/recorder_source.py` | Async receive-only protocol, `HistoryPage`, typed safe retry/failure codes. No trading or messaging methods. |
| `src/trading_app/p2/telegram_gateway/telethon_source.py` | `TelethonSource` implements hidden login, bounded joined-channel discovery, exact allowlist, history, raw updates, remote health and retained-ID verification. `normalize_message()` preserves caption/reply/source chronology and redacts restricted content. |
| `src/trading_app/p2/telegram_gateway/fake_recorder.py` | Fake paginated/streaming source with injected failures for offline integration. |
| `src/trading_app/p2/recorder.py` | `Recorder.run()` coordinates bounded history/live recording and retries; `history()` uses committed cursors; `verify_retained()` rotates exact-ID privacy checks; `read_status()` distinguishes heartbeat staleness/clock regression from idle channels. |
| `src/trading_app/services/p2_recorder.py` | Local login/channels/history/record/status/purge-provider/maintain CLI. Safe terminal output, OS locking, privacy operations without credentials. |
| `src/trading_app/services/p2_recorder_selftest.py` | Synthetic durable recorder/reconnect/delete/restart example and 1,000-revision storage measurement. No network or .env. |
| `tests/test_p2_recorder.py` | 44 focused offline tests, including real Telethon classes with fake clients; existing seven scaffold tests remain. |
| `pyproject.toml` | Optional `p2` dependency pins Telethon 1.44.0; existing venv reused. |
| `.env.example` | Five supported blank P2 keys; ICMarkets and commented Exness blocks preserved. |
| `docs/p2_recorder.md` | Complete operator runbook, adapter/provider register, private configuration/login, commands, outputs, failures and limitations. |
| `docs/p2_handoff.md`, `docs/p2_plan.md` | Current recorder evidence/next owner smoke and later deterministic-parser sequence. |
| `docs/deployment_and_multiuser_plan.md` | Local foreground recorder status; no server/service/scheduler deployment. |

Private runtime: `.secrets/p2/user.session*`, `.secrets/p2/process.lock`,
`data/p2/raw/journal.jsonl`, `data/p2/state/status.json`; all ignored.
This journal is a raw local filesystem spool, not the future PostgreSQL
decision/order store. No P1 module was changed for the recorder.

## Historical P2 scaffold additions (6 September 2026)

All P2 domain code is under `src/trading_app/p2/`, within the existing package.

| File | Responsibility |
| --- | --- |
| `docs/p2_plan.md` | Agreed architecture, phases, provider policy, data terms, future deployment/integration. |
| `docs/p2_handoff.md` | Exact current state, P1 checkpoint, tests, run instructions and recorder acceptance. |
| `docs/p2_start_prompt.md` | Complete copyable continuation prompt for the new P2 chat. |
| `p2/__init__.py` | Package scope; imports have no connection side effects. |
| `p2/schemas.py` | `MessageObservation`, `CaptureMode`, `MessageEventKind`; identity and timestamp validation. |
| `p2/collection.py` | `read_allowed_batch()` filters explicit chat IDs and retains revisions in order. |
| `p2/telegram_gateway/__init__.py` | Adapter namespace; no real adapter installed. |
| `p2/telegram_gateway/interface.py` | `TelegramObservationSource.poll()` receive-only batch interface. |
| `p2/telegram_gateway/fake.py` | `FakeTelegramSource.poll()` supplies a finite synthetic batch. |
| `p2/storage/__init__.py` | Reserved persistence package; no journal/checkpoint implementation yet. |
| `p2/signals/__init__.py` | Reserved deterministic parser/lifecycle package. |
| `p2/shadow/__init__.py` | Reserved broker-price replay/provider-report package. |
| `src/trading_app/services/p2_selftest.py` | `run_selftest()`/`main()` run the offline example. |
| `tests/test_p2_scaffold.py` | Seven behavioral tests without MT5/Telegram. |
| `.gitignore` | Adds `.secrets/`, session files and TDLib directory protection. |

`p2/...` paths in this table are relative to `src/trading_app/`. Existing shared
MT5/data/research modules are unchanged. Runtime P2 paths are planned under
ignored `data/p2/` and `.secrets/p2/`; no private content is tracked.

This document explains what each project file is responsible for. It should be
updated whenever new modules, scripts, tests, or operational files are added.

### `docs/current_project_handoff.md`

The continuation document for a new chat. It records the objective, safety
limits, architecture, completed implementations, verified versus pending
artifacts, important functions, working-tree state, current operator action,
and exact next implementation.

Generated folders such as `venv/`, `data/`, `logs/`, `__pycache__/`, and build
artifacts are intentionally excluded from this map.

## Root files

### `AGENTS.md`

Codex operating instructions for this repository. It defines the project goal,
safety rules, implementation order, and guardrails such as no live trading, no
paid data, no secrets in Git, and XAUUSD-first development.

### `README.md`

General project-facing introduction. This file is user-maintained right now and
was not changed by the MT5 recorder implementation.

### `.env.example`

Safe example configuration file. It shows which local settings can be placed in
`.env`, including:

- collection mode;
- canonical symbol;
- broker-specific symbol;
- broker name/server labels;
- local data/log directories;
- read-only MT5 enable flag;
- optional MT5 terminal path;
- stale-tick threshold.

It must not contain broker login credentials, account numbers, passwords, API
tokens, or investor passwords.

### `.gitignore`

Keeps local-only files out of Git, including virtual environments, `.env`, data,
logs, databases, model artifacts, and MT5 runtime files.

### `pyproject.toml`

Python package configuration. It defines the package name, Python version,
package layout, test settings, lint settings, and optional dependencies.

Relevant optional dependency groups:

- `dev`: test/lint tools;
- `mt5`: the `MetaTrader5` Python package for read-only local terminal access;
- `ml`: NumPy for the auditable offline logistic baseline.

## Documentation files

### `docs/trading_system_blueprint.tex`

Authoritative product and engineering specification for the trading system.
Implementation choices should follow this document unless the user approves a
design change.

### `docs/trading_system_blueprint.pdf`

Rendered PDF version of the blueprint.

### `docs/trading_system_blueprint.aux`

LaTeX-generated auxiliary file for the blueprint.

### `docs/trading_system_blueprint.out`

LaTeX-generated outline/bookmark metadata for the blueprint.

### `docs/trading_system_blueprint.toc`

LaTeX-generated table-of-contents file for the blueprint.

### `docs/trading_system_blueprint.synctex.gz`

LaTeX-generated source synchronization file.

### `docs/codex_setup.md`

Local Codex/Windows setup notes. This file is user-maintained right now and was
not changed by the MT5 recorder implementation.

### `docs/deployment_and_multiuser_plan.md`

Planning document for future deployment and multi-user operation. This is not
active implementation yet.

### `docs/project_layout_and_git.md`

Repository layout and Git workflow planning document.

### `docs/project_file_map.md`

This file. It explains the purpose of each tracked project file.

### `docs/project_commands.md`

Command reference for setup, tests, config checks, MT5 recorder usage, saved
data inspection, and Git status checks.

### `docs/xauusd_research_plan.md`

Current plain-language XAUUSD research plan. It records that the five one-hour
mean-reversion experiment is engineering-only, retires its narrow prospective
protocol as a promotion gate, preserves mean reversion as a properly scaled
baseline/feature family, and defines the two-year-first/five-year-capable data,
walk-forward, simple-ML, tick-confirmation, news, shadow, and demo sequence.

## Python package: `src/trading_app/`

### `src/trading_app/__init__.py`

Marks `trading_app` as the main Python package and exposes basic package
metadata.

### `src/trading_app/config.py`

Loads and validates local configuration from `.env` and environment variables.

Key objects:

- `AppMode`: allowed safe operating modes.
- `Settings`: validated config object.
- `HistoryOffsetMode`: selects fixed historical normalization or ICMarkets
  GMT+2/GMT+3 US-daylight-saving normalization;
- `load_settings()`: reads `.env` and returns `Settings`.

Important behavior:

- only demo account type is allowed;
- credentials are not modeled;
- `TRADE_AI_ALLOW_REAL_MT5=true` enables only read-only MT5 data collection;
- `TRADE_AI_MT5_MAX_TICK_AGE_SECONDS` controls stale-tick rejection.
- `TRADE_AI_MT5_HISTORY_TIME_OFFSET_HOURS` normalizes a broker's historical
  server clock to canonical UTC. Current measured values are `3` for ICMarkets
  and `0` for Exness.

### `src/trading_app/schemas.py`

Typed data contracts shared across the project.

Key objects:

- `CanonicalSymbol`: currently defines `XAUUSD`, `BTCUSD`, and `ETHUSD`, but
  implementation is still XAUUSD-first;
- `SymbolSpecification`: broker-observed contract/symbol settings;
- `MarketTick`: bid/ask tick with event and local arrival timestamps;
- `SourceTimestampStatus`: whether the source timestamp is trusted, missing, or
  adjusted because it was in the future;
- `SpreadObservation`: calculated spread and tick age;
- `BrokerScorecardRow`: one broker measurement row;
- `DecisionLog`: future auditable model/rule decision shell with no execution
  authority.

### `src/trading_app/api/__init__.py`

Reserved package for a future API layer. No FastAPI or dashboard is implemented
yet.

### `src/trading_app/core/__init__.py`

Reserved package for future core trading logic such as deterministic risk rules,
signal types, and decision contracts. No trading execution is implemented here.

### `src/trading_app/services/__init__.py`

Service-layer package marker. Services coordinate configuration, gateways,
storage, and workflows.

### `src/trading_app/services/mt5_recorder.py`

One-shot read-only XAUUSD MT5 recorder.

Key objects/functions:

- `RecorderResult`: output path, spread summary, and collection run ID for one
  saved observation;
- `RecorderLoopSummary`: attempts/written/failure counters from a controlled
  recorder loop, including the collection run ID;
- `XAUUSDSnapshotRecorder.collect_once()`: reads symbol info and latest tick,
  calculates spread, and appends one JSONL observation;
- `build_real_xauusd_gateway()`: creates the real read-only MT5 gateway from
  settings;
- `run_once()`: executes one safe XAUUSD collection cycle;
- `run_loop()`: executes repeated read-only XAUUSD collection with a fixed
  interval, optional sample limit, safe failure counters, and graceful Ctrl+C
  handling;
- `_build_collection_run_id()`: creates an auto run ID from start time, broker,
  symbol, and collection mode when `--run-id` is not supplied;
- `main()`: command-line entrypoint used by
  `python -m trading_app.services.mt5_recorder --once` and
  `python -m trading_app.services.mt5_recorder --loop`.

Important behavior:

- XAUUSD only;
- demo-only;
- writes to `data/raw/mt5/xauusd/YYYY-MM-DD.jsonl`;
- saves `collection_run_id`, `collection_mode`, and `collection_started_at` in
  each new row;
- supports explicit `--run-id` for clean broker comparisons;
- loop mode can stop after `--samples N` or when the user presses Ctrl+C;
- loop mode counts safe sample failures without submitting trades;
- does not submit orders;
- does not contain buy/sell/close/modify functions.

## MT5 gateway package

### `src/trading_app/mt5_gateway/__init__.py`

Exports the read-only gateway interfaces, fake gateway, real gateway, and safe
MT5 error types.

### `src/trading_app/mt5_gateway/interface.py`

Defines the minimal read-only gateway protocol.

Key object:

- `MT5MarketDataGateway`

Methods:

- `get_symbol_specification()`;
- `get_latest_tick()`.

Order submission is intentionally absent.

### `src/trading_app/mt5_gateway/fake.py`

Deterministic in-memory fake MT5 gateway for tests and local development.

Key object:

- `FakeMT5Gateway`

It returns configured symbol specifications and ticks. It has no order methods.

### `src/trading_app/mt5_gateway/real.py`

Isolated read-only adapter around the local `MetaTrader5` Python package.

Key objects/functions:

- `MT5ReadOnlyGateway.initialize()`: connects to the local MT5 terminal;
- `MT5ReadOnlyGateway.close()`: closes the MT5 module connection;
- `MT5ReadOnlyGateway.get_symbol_specification()`: reads broker symbol settings;
- `MT5ReadOnlyGateway.get_latest_tick()`: reads latest bid/ask and rejects stale
  ticks;
- `_tick_source_event_time()`: converts raw MT5 `time_msc` / `time` fields into
  a source timestamp when available;
- `_trusted_event_time()`: chooses the event timestamp used by the app. If MT5
  reports a future broker/server timestamp, the app records the raw source time
  but uses local receive time as the trusted event time;
- `_tick_source_time_raw()`: saves raw MT5 timestamp fields for later auditing;
- `MT5UnavailableError`: MT5 terminal/package unavailable;
- `MT5DemoAccountRequiredError`: MT5 reported a non-demo account;
- `MT5SymbolMissingError`: configured broker symbol is missing/unselectable;
- `MT5StaleTickError`: latest tick is older than the configured threshold.

Important behavior:

- imports `MetaTrader5` lazily;
- supports only XAUUSD for the real reader;
- verifies demo account if account info is available;
- preserves raw MT5 timestamp fields in saved rows;
- avoids trusting future MT5/server timestamps as canonical event time;
- does not expose `order_send` or any order-management method.

## Broker scorecard package

### `src/trading_app/broker_scorecard/__init__.py`

Public exports for broker scorecard helpers.

### `src/trading_app/broker_scorecard/collector.py`

Builds one broker scorecard row from a read-only gateway.

Key object:

- `BrokerScorecardCollector`

It reads symbol specification and latest tick through the gateway, calculates a
spread observation, and produces a `BrokerScorecardRow`.

### `src/trading_app/broker_scorecard/models.py`

Small scorecard-facing model export module.

### `src/trading_app/broker_scorecard/report.py`

Spread summary/report helpers.

Key objects/functions:

- `SpreadSummary`;
- `MT5SpreadRecord`;
- `BrokerSpreadReport`;
- `summarize_spreads()`;
- `load_mt5_spread_records()`;
- `filter_records_by_received_time()`;
- `filter_records_by_run_id()`;
- `has_real_broker_labels()`;
- `summarize_mt5_spread_records()`;
- `summarize_mt5_jsonl()`.

The JSONL report helpers read saved MT5 recorder rows and summarize spreads by
broker/server/symbol. They can filter by received-at time, filter by
`collection_run_id`, group by run, and exclude old placeholder broker labels.
They do not connect to MT5 and do not place trades.

### `src/trading_app/services/broker_scorecard_report.py`

Command-line broker comparison report for saved XAUUSD MT5 JSONL observations.

Key objects/functions:

- `main()`: command-line entrypoint used by
  `python -m trading_app.services.broker_scorecard_report`;
- `format_report_table()`: formats spread summary rows as a plain text table;
- `format_symbol_details()`: formats latest symbol specification details;

Important behavior:

- reads local JSONL files only;
- compares brokers by saved spread observations;
- can include symbol specification details;
- can exclude placeholder rows from early setup tests;
- can filter by received-at time window with `--from` and `--to`;
- can filter with `--run-id`;
- can group with `--by-run`;
- does not connect to MT5;
- does not submit orders.

## Data storage package

### `src/trading_app/data_storage/__init__.py`

Public exports for storage path helpers.

### `src/trading_app/data_storage/paths.py`

Defines local storage paths.

Key object:

- `StoragePaths`

Important paths:

- `raw`;
- `normalized`;
- `scorecards`.

### `src/trading_app/data_storage/quality.py`

Data-quality summaries for saved read-only MT5 observations.

Key objects/functions:

- `MT5DataQualityReport`: one quality summary per broker/server/symbol, or per
  broker/server/symbol/run when grouped by run;
- `summarize_mt5_record_quality()`: computes sample counts, estimated missing
  samples, gap stats, duplicate timestamps, timestamp status counts, max tick
  age, source-time offset, and spread min/max. It can also group by
  `collection_run_id`.

Important behavior:

- works from already-saved JSONL records;
- does not connect to MT5;
- does not place trades;
- helps decide whether a broker comparison window is clean enough to trust.

### `src/trading_app/services/data_quality_report.py`

Command-line data-quality report for saved XAUUSD MT5 JSONL observations.

Key objects/functions:

- `main()`: command-line entrypoint used by
  `python -m trading_app.services.data_quality_report`;
- `format_quality_table()`: formats quality summaries as a plain text table.

Important behavior:

- reads local JSONL files only;
- supports `--exclude-unlabeled`;
- supports `--from` and `--to` received-at time filters;
- supports `--run-id`;
- supports `--by-run`;
- supports `--expected-interval-seconds`;
- reports collection gaps and timestamp quality;
- does not connect to MT5;
- does not submit orders.

## Tests

### `tests/__init__.py`

Marks the tests directory as a Python package.

### `tests/fixtures.py`

Reusable fake XAUUSD symbol specification and fake XAUUSD tick fixtures.

### `tests/test_config.py`

Tests safe configuration loading and validation.

Coverage includes:

- safe defaults;
- environment overrides;
- read-only real MT5 flag;
- demo-only account type;
- positive stale-tick threshold.

### `tests/test_schemas.py`

Tests shared schema validation and spread calculation.

Coverage includes:

- crossed-market rejection;
- timezone-aware timestamp requirement;
- spread points using broker point size.

### `tests/test_fake_mt5_gateway.py`

Tests the in-memory fake MT5 gateway.

Coverage includes:

- configured fake responses;
- unknown symbol errors;
- no order submission method.

### `tests/test_real_mt5_gateway.py`

Tests the real MT5 gateway using a mocked MT5 module.

Coverage includes:

- initialization failure;
- non-demo account rejection;
- missing symbol rejection;
- stale tick rejection;
- future source timestamp adjustment;
- XAUUSD-only restriction;
- no `order_send` method.

These tests do not require the real MT5 terminal.

### `tests/test_mt5_recorder.py`

Tests the one-shot XAUUSD recorder using fake gateway responses.

Coverage includes:

- writing a JSONL observation;
- saving collection run metadata;
- collecting multiple loop samples;
- preserving one run ID across loop rows;
- continuing after safe loop sample failures;
- returning a graceful Ctrl+C summary;
- XAUUSD-only guard;
- requiring explicit read-only MT5 enable flag when using the real gateway.

### `tests/test_broker_scorecard.py`

Tests broker scorecard collection and spread summary logic.

Coverage includes:

- building rows from fake MT5 responses;
- demo-only scorecard guard;
- required spread percentiles.

### `tests/test_broker_scorecard_report.py`

Tests JSONL broker comparison reports from fake saved rows.

Coverage includes:

- grouping by broker/server/symbol;
- spread summary values;
- summary table formatting;
- symbol detail table formatting;
- filtering placeholder broker labels;
- filtering by received-at time window;
- filtering and grouping by collection run ID.

### `tests/test_data_quality_report.py`

Tests data-quality summaries from fake saved MT5 JSONL rows.

Coverage includes:

- expected-vs-observed sample counts;
- missing sample estimates;
- gap detection;
- timestamp status counts;
- max tick age;
- max source-time offset;
- quality table formatting;
- grouping quality reports by collection run ID.

## Historical XAUUSD collection files

### `src/trading_app/schemas.py`

New historical schemas:

- `HistoricalMarketTick` represents one broker tick downloaded from an MT5
  historical range. Its `retrieved_at` field is explicitly the later download
  time, not the original live arrival time.
- `MarketBar` represents one validated broker OHLC bar with timeframe, UTC start
  time, tick volume, broker spread points, and real volume.

### `src/trading_app/mt5_gateway/interface.py`

The read-only gateway contract now also defines:

- `get_ticks_range()` for a start-inclusive, end-exclusive tick window;
- `get_bars_range()` for a matching OHLC bar window.

There are still no order, position, or account-mutation methods.

### `src/trading_app/mt5_gateway/real.py`

New read-only functions:

- `MT5ReadOnlyGateway.get_ticks_range()` calls MT5 `copy_ticks_range` with
  `COPY_TICKS_ALL`, applies the configured historical clock offset, and
  converts rows into canonical-UTC `HistoricalMarketTick` objects;
- `MT5ReadOnlyGateway.get_bars_range()` calls MT5 `copy_rates_range` for M1 bars
  with the same offset and converts rows into canonical-UTC `MarketBar` objects;
- `icmarkets_us_dst_history_offset()` applies ICMarkets GMT+2/GMT+3 seasonal
  server time using the documented US daylight-saving boundaries;
- `_validated_history_range()` requires timezone-aware ordered timestamps;
- `_historical_tick_from_row()` and `_bar_from_row()` validate raw MT5 rows;
- `MT5HistoryUnavailableError` reports missing/failed history safely.

No order API was added.

### `src/trading_app/mt5_gateway/fake.py`

`FakeMT5Gateway.get_ticks_range()` and `get_bars_range()` return deterministic
in-memory history for tests without MT5 or broker access.

### `src/trading_app/data_storage/history.py`

Historical storage and analysis functions:

- `summarize_historical_data()` calculates tick/bar coverage, gap counts,
  duplicate tick rows, and spread p50/p90/p99/maximum;
- `write_historical_run()` atomically writes `ticks.jsonl`, `bars_m1.jsonl`, and
  `manifest.json` into a unique immutable run directory and records the applied
  historical clock offset;
- `load_historical_manifests()` reads saved manifests for later comparison;
- `HistoricalQualitySummary` and `HistoricalRunManifest` carry typed results.

An existing run ID is never overwritten.

### `src/trading_app/data_storage/bar_history.py`

Large bars-only dataset storage and quality contracts:

- `summarize_bar_chunk()` detects duplicate timestamps, source ordering
  regressions, rows outside the requested range, and observed gaps without
  pretending to know closed-market minutes;
- `prepare_dataset_request()` creates one immutable request contract and rejects
  reuse of a dataset ID with different dates, broker, offset, or chunk size;
- `write_bar_chunk()` atomically stores sorted native M1 JSONL rows, symbol
  specification, quality metadata, and a SHA-256 content hash;
- `load_bar_chunk_result()` verifies the saved file and hash before a resumable
  run skips it;
- `write_summary_report()` writes immutable availability probes and refreshable
  derived collection-progress reports;
- `BarHistorySummary` reports coverage, counts, statuses, and a conservative
  JSONL storage estimate.

No tick or order interface is present in this module.

### `src/trading_app/data_storage/derived_bars.py`

Hash-verified source loading and immutable derived-bar storage:

- `discover_m1_chunk_manifests()` finds ordered source chunks under one dataset;
- `load_verified_m1_chunk()` verifies source quality, JSONL SHA-256, row count,
  provenance fields, and typed M1 values;
- `prepare_derivation_request()` locks the source request hash, target
  timeframes, alignment, missing-bucket policy, and spread aggregation policy;
- `write_derived_chunk()` atomically stores target timeframes plus hashes and
  completeness counts;
- `verify_existing_derived_chunk()` prevents resume from skipping stale,
  missing, or modified outputs.

### `src/trading_app/data_storage/derived_quality.py`

Dataset-level derived-bar quality gate:

- `audit_derived_bar_dataset()` verifies source-request provenance, all source
  and derived hashes, source/derived chunk parity, per-file row counts, UTC
  alignment, chronology, duplicate timestamps, and complete M1 source counts;
- `TimeframeQuality` reports per-timeframe bar/incomplete counts, completeness
  ratio, coverage bounds, and every structural failure counter;
- `write_derived_quality_report()` atomically refreshes the reproducible JSON
  audit beside the immutable derived dataset.

### `src/trading_app/research/bar_resampling.py`

Pure deterministic transformation logic:

- `SUPPORTED_TIMEFRAMES` defines M3, M5, M10, M15, M30, M45, H1, and H4;
- `resample_complete_m1_bars()` groups M1 rows into UTC-epoch-aligned buckets,
  writes only buckets containing every expected minute, and reports incomplete
  buckets/source rows;
- `_aggregate()` uses first open, maximum high, minimum low, last close, summed
  volume, and maximum source spread points;
- `DerivedMarketBar` records exact source/expected M1 counts.

D1 is deliberately excluded until broker session and holiday completeness is
defined.

### `src/trading_app/research/native_bar_comparison.py`

Read-only native timeframe verification logic:

- `NATIVE_TIMEFRAME_MINUTES` lists MT5-native comparison timeframes;
- `compare_native_bars_to_m1()` groups canonical M1 rows inside each native
  bar interval and compares open, high, low, and close exactly;
- `NativeBarMatch` records each bar's real contributing M1 count and individual
  OHLC checks;
- `NativeTimeframeComparison` reports observed UTC opening boundaries and an
  `OK`, `REVIEW`, or `BLOCKED` state.

The comparison does not assume that a metals D1 bar has 1,440 tradable M1
minutes. Daily rollover closures and holidays are measured first and become
inputs to the later session calendar.

### `src/trading_app/research/session_resampling.py`

- `resample_icmarkets_session_bars()` groups M1 rows on broker-local H4/D1
  boundaries with the seasonal GMT+2/GMT+3 offset;
- `_expected_active_interval()` excludes the measured broker-local
  00:00-01:00 rollover closure from expected trading minutes;
- `SessionDerivedBar` records expected, observed, and missing active minutes;
- bars exceeding the declared tolerance or lacking session-edge coverage are
  rejected, not filled;
- `_aggregate()` calculates OHLC/volume only from observed M1 rows.

### `src/trading_app/data_storage/session_bars.py`

`write_session_bar_dataset()` atomically stores H4/D1 JSONL files, SHA-256
hashes, source/audit provenance, quality counts, and the declared tolerance.
Existing derivation IDs cannot be overwritten.

### `src/trading_app/research/path_labels.py`

Leakage-safe future-path label calculations:

- `M1BarSeries.from_bars()` converts verified M1 prices to compact exact
  integer-tick arrays for a multi-year build;
- `generate_horizon_path_labels()` emits one checkpoint label for 2, 5, 10,
  15, 30, 60, 240, or 1,440 minutes;
- `_long_label()` uses estimated ask entry and bid exit; `_short_label()` uses
  bid entry and estimated ask exit;
- labels include after-spread/slippage/commission return, MFE, MAE, timing, and
  `GOOD_LONG`, `GOOD_SHORT`, or `NO_EDGE`;
- `_gap_kind()` permits the measured daily rollover while weekend, unexpected
  gap, closure-time endpoint, and right-edge paths are censored;
- future extrema use monotonic queues, so the full build is linear per horizon.

These are bar-level screening labels. They cannot determine tick order inside
one M1 candle and are explicitly marked for later tick confirmation.

### `src/trading_app/data_storage/path_labels.py`

`write_path_label_dataset()` writes deterministic gzip JSONL files per horizon,
SHA-256 hashes, censor/action counts, cost assumptions, limitations, and source
manifest provenance. Dataset IDs are immutable.

### `src/trading_app/services/mt5_history_recorder.py`

Command-line historical collector:

- `collect_historical_xauusd()` initializes the read-only gateway, requests the
  exact tick and M1 windows, computes quality, writes the immutable run, and
  closes the owned gateway;
- `_validated_window()` enforces UTC-safe minute boundaries and a 24-hour limit;
- `main()` provides `--from`, `--to`, and required `--run-id` options.

### `src/trading_app/services/mt5_history_report.py`

- `main()` recursively loads saved historical manifests;
- `format_history_table()` prints comparable broker coverage and spread metrics.

### `tests/test_mt5_history_recorder.py`

Tests fake historical tick/bar collection, exact persisted files, immutable run
IDs, and the 24-hour safety limit.

### `tests/test_mt5_history_report.py`

Tests loading and formatting historical manifest comparisons.

### `tests/fixtures.py`

Adds deterministic `xauusd_historical_tick()` and `xauusd_m1_bar()` fixtures.

## Offline event-driven simulator files

### `src/trading_app/simulator/__init__.py`

Public imports for the offline simulator. This package has no MT5 gateway or
broker dependency.

### `src/trading_app/simulator/models.py`

Typed simulator inputs and outputs:

- `TradePlan`: hypothetical side, signal time, volume, stop/target distances,
  and latency; it carries no execution authority;
- `SimulationCosts`: slippage, commission, and maximum trusted quote gap;
- `SimulationResult`: auditable fill, exit, P&L, MFE/MAE, latency, and status;
- `TradeSide`, `SimulationStatus`, and `ExitReason`: explicit state enums.

### `src/trading_app/simulator/loader.py`

- `load_replay_dataset()` loads one immutable normalized history manifest and
  its `ticks.jsonl` file;
- rejects legacy history without UTC-normalization metadata;
- verifies run ID, broker symbol, XAUUSD scope, tick ordering, and broker symbol
  specification;
- `ReplayDataset` keeps source-run provenance attached to every simulation.

### `src/trading_app/simulator/engine.py`

`simulate_trade()` replays one plan through historical quotes in timestamp order:

- long entry uses ask; short entry uses bid;
- long exit/stop/target uses bid; short uses ask;
- latency delays entry until the first eligible quote;
- adverse slippage is applied and rounded to broker tick size;
- volume, tick size, symbol trade state, and stop level are validated;
- gross P&L uses broker tick size and tick value;
- commission is deducted explicitly;
- gap-through-stop uses the quote actually available after the gap;
- paths crossing an excessive data gap are censored without fabricated P&L;
- open positions at the final quote close with `END_OF_DATA`.

The engine does not connect to MT5 and contains no order-submission function.

### `src/trading_app/services/simulator_replay.py`

Offline command-line orchestration:

- parses one explicit hypothetical plan and cost assumptions;
- loads normalized history;
- calls `simulate_trade()`;
- writes an immutable JSON result under `data/simulations/xauusd/`;
- refuses to overwrite an existing simulation ID.

### `tests/test_simulator_engine.py`

Hand-calculated accounting tests for long/short executable-side fills, target,
gap-through-stop, latency, commission, volume-step rejection, and data-gap
censoring.

### `tests/test_simulator_loader.py`

Tests normalized history loading and rejection of legacy unnormalized runs.

### `tests/test_simulator_replay.py`

Tests the offline CLI result artifact and immutable simulation IDs.

## Offline batch simulation files

### `src/trading_app/simulator/plans.py`

`load_trade_plans()` loads explicit hypothetical plans from JSONL, validates
their typed fields and unique IDs, attaches the selected source run, and orders
them chronologically.

### `src/trading_app/simulator/batch.py`

- `simulate_batch()` independently replays every plan under each declared cost
  multiplier;
- `summarize_batch_results()` calculates completed/censored/no-fill counts,
  wins/losses, exit counts, total net P&L, expectancy, profit factor, sequential
  result-curve drawdown, and average MFE/MAE;
- `BatchSimulationReport` preserves all per-plan results for audit;
- cost stress multiplies slippage and commission while preserving the actual
  historical bid/ask spread.

This is not yet a capital-aware portfolio simulator and does not resolve
overlapping positions.

### `src/trading_app/services/simulator_batch.py`

Offline batch command-line service:

- loads one normalized MT5 history run and a JSONL plan file;
- runs default `1x`, `1.5x`, and `2x` cost scenarios;
- prints a compact metrics table;
- writes an immutable full JSON report under
  `data/simulations/xauusd/batches/`;
- never connects to MT5 and never sends orders.

### `examples/xauusd_batch_plans.jsonl`

Five arbitrary alternating-side plans for exercising accounting and reporting
against the selected ICMarkets normalized history. They are smoke-test inputs,
not a strategy and not evidence of profitability.

### `tests/test_simulator_batch.py`

Hand-calculated aggregate metric and cost-stress tests.

### `tests/test_simulator_plans.py`

Tests JSONL plan loading, chronological ordering, and duplicate-ID rejection.

### `tests/test_simulator_batch_cli.py`

Tests immutable batch report output and `1x`/`1.5x`/`2x` scenarios.

## Deterministic baseline research files

### `src/trading_app/simulator/loader.py`

`ReplayDataset` now includes normalized M1 bars. `_load_bars()` verifies the
manifest run ID, broker symbol, chronological ordering, and typed OHLC fields.

### `src/trading_app/simulator/baselines.py`

- `BaselineName` defines `NO_TRADE`, `TREND`, `MEAN_REVERSION`, and `BREAKOUT`;
- `BaselineConfig` stores fixed lookback, cadence, volume, stop/target, and
  latency assumptions;
- `generate_baseline_plans()` creates timestamped plans from completed M1 bars;
- `_is_contiguous()` rejects feature windows that cross a missing minute;
- signals are timestamped at bar completion, preventing use of unfinished or
  future bar values.

### `src/trading_app/simulator/batch.py`

`summarize_batch_results()` now supports an empty result set so `NO_TRADE` is a
real zero-plan, zero-return reference instead of a fabricated transaction.

### `src/trading_app/services/baseline_research.py`

Offline baseline research command:

- loads normalized ticks and M1 bars;
- generates all four deterministic baselines;
- evaluates each through the event-driven simulator;
- repeats evaluation at `1x`, `1.5x`, and `2x` costs;
- prints baseline comparison metrics;
- writes an immutable full report under `data/simulations/xauusd/baselines/`;
- never connects to MT5 and never sends orders.

### `tests/test_simulator_baselines.py`

Tests after-close signal timing, trend direction, opposite breakout/mean-
reversion behavior, no-trade behavior, and rejection of missing-bar windows.

### `tests/test_baseline_research.py`

Tests the complete offline CLI report, all baseline names, JSON serialization,
and immutable research IDs.

## Multi-day historical backfill files

### `src/trading_app/services/mt5_history_backfill.py`

- `run_history_backfill()` downloads one fixed UTC session for every date in an
  inclusive range using the existing read-only historical collector;
- each date is stored as a separate immutable run with a deterministic ID;
- one real gateway connection is reused safely across the requested dates;
- weekends are skipped by default;
- existing runs are reported and never overwritten;
- a failed/holiday/missing date is reported without preventing later dates;
- `BackfillWindowResult` records per-date status, path, and safe error;
- `BackfillSummary` reports written, existing, weekend, and failed counts;
- requests are limited to 31 calendar days and same-day UTC sessions.

This service only calls historical market-data methods. It has no order or
position-management capability.

### `src/trading_app/services/mt5_bar_history.py`

Current bulk bars-only command:

- `probe_m1_bar_history()` requests native M1 history in calendar chunks and
  saves an immutable availability/quality report without saving market bars;
- `collect_m1_bar_history()` writes resumable immutable M1 chunks and never
  requests ticks;
- `_validate_request()` enforces demo/XAUUSD scope, broker labels, completed UTC
  dates, safe IDs, a six-year maximum request, and bounded chunk sizes;
- `main()` exposes `probe` and `collect` subcommands and prints progress for each
  chunk.

The module cannot derive larger timeframes, create ML features, train models, or
place orders yet.

### `src/trading_app/services/mt5_native_bar_audit.py`

- `run_native_bar_audit()` verifies that the active `.env` broker identity
  matches the saved M1 dataset, loads hash-verified M1 chunks, reads native H4
  and D1 bars from MT5, and writes an immutable comparison report;
- `_load_m1_range()` obtains comparison rows only through the existing
  hash-verifying source loader;
- `_format_table()` prints native counts, exact OHLC matches, observed source
  counts, UTC starts, and state;
- the report explicitly records that order execution and ML training are off.

This service reads historical bars only. It has no order, position, model, or
prediction functions.

### `src/trading_app/services/session_bar_derivation.py`

- `derive_session_bars()` requires a hash-verified M1 source and matching
  successful native H4/D1 audit;
- `_iter_verified_m1()` streams source chunks through the hash verifier;
- `_load_valid_audit()` rejects source/broker mismatches, unsafe flags, or a
  non-OK native comparison;
- `main()` writes one immutable dataset and prints accepted/rejected counts.

This is an offline transformation with no MT5 connection or order functions.

### `src/trading_app/services/path_label_dataset.py`

- `build_path_label_dataset()` validates ICMarkets/XAUUSD provenance and stable
  point, tick-size, and tick-value specifications;
- loads all M1 chunks through the existing hash verifier;
- constructs eight compressed horizon files with declared spread, slippage,
  and commission treatment;
- records that order execution and ML training are disabled;
- `_format_results()` reports complete and censored counts by horizon.

It creates supervised targets but does not create features, folds, models, or
trading decisions.

### `src/trading_app/research/features.py`

Past-only M1 feature generation for completed XAUUSD checkpoints.

Key objects/functions:

- `M1FeatureSeries.from_bars()` converts hash-verified M1 bars into compact
  arrays after validating one symbol, M1 timeframe, increasing timestamps, and
  price/tick-size alignment;
- `feature_names()` returns the stable ordered feature list for the selected
  rolling windows;
- `generate_m1_feature_rows()` yields one row per completed M1 bar using only
  that completed bar and older bars.

Current feature families include candle shape, rolling returns, rolling average
distance, range position, distance from rolling high/low, rolling range,
realized absolute return, spread/activity averages, and UTC/ICMarkets local
session fields.

Rows are marked `DEGRADED` when a rolling window lacks enough contiguous past
M1 history. Missing values are stored as `null`; prices are not invented.

### `src/trading_app/data_storage/features.py`

Immutable compressed storage for feature datasets.

Key function:

- `write_feature_dataset()` writes `request.json`, `features.jsonl.gz`, and
  `manifest.json` atomically, records row counts, quality counts, missing
  feature reasons, feature names, and SHA-256 hashes.

Existing feature dataset IDs are never overwritten.

### `src/trading_app/services/feature_dataset.py`

Offline command-line feature builder.

Key objects/functions:

- `build_m1_feature_dataset()` validates active ICMarkets/XAUUSD demo settings,
  validates source dataset provenance, loads all M1 chunks through the existing
  hash verifier, builds point-in-time feature rows, and writes one immutable
  feature dataset under `data/features/xauusd/m1_checkpoint_features/`;
- `main()` exposes the command used as
  `python -m trading_app.services.feature_dataset`.

This service does not connect to MT5, train models, generate forecasts, or place
orders.

### `src/trading_app/research/barrier_labels.py`

Past-defined first-barrier labels for XAUUSD M1 checkpoints.

Key objects/functions:

- `BarrierCandidate` defines one stop/target geometry from past M1 range;
- `DEFAULT_BARRIER_CANDIDATES` currently includes a 15-minute and a 60-minute
  volatility-based candidate;
- `generate_barrier_label_rows()` yields long/short stop-first, target-first,
  timeout, ambiguous, or invalid outcomes for each completed checkpoint and
  candidate.

Important behavior:

- geometry is calculated from past completed M1 bars only;
- entry is the next contiguous M1 open using executable-side approximation;
- a bar touching both stop and target is marked `AMBIGUOUS_SAME_BAR`;
- missing history and future gaps are censored rather than filled.

### `src/trading_app/data_storage/barrier_labels.py`

Immutable compressed storage for first-barrier label datasets.

Key function:

- `write_barrier_label_dataset()` writes `request.json`,
  `barrier_labels.jsonl.gz`, and `manifest.json` atomically, with row counts,
  censor counts, outcome counts, best-action counts, and SHA-256 hashes.

Existing barrier-label dataset IDs are never overwritten.

### `src/trading_app/services/barrier_label_dataset.py`

Offline command-line barrier-label builder.

Key objects/functions:

- `build_barrier_label_dataset()` validates active ICMarkets/XAUUSD demo
  settings, validates source dataset provenance, loads M1 chunks through the
  existing hash verifier, applies the default barrier candidates, and writes one
  immutable compressed barrier-label dataset;
- `main()` exposes the command used as
  `python -m trading_app.services.barrier_label_dataset`.

This service does not connect to MT5, train models, generate predictions, or
place orders.

### `src/trading_app/research/dataset_folds.py`

Leakage-controlled chronological split rules:

- `ChronologicalSplitConfig` declares the 60% training, 15% validation, 15%
  test, and 10% final holdout fractions;
- `calculate_chronological_boundaries()` calculates stable elapsed-time split
  boundaries from the first and last feature checkpoints;
- `assign_purged_split()` assigns a checkpoint or purges it when its declared
  maximum future-label horizon reaches the next split.

### `src/trading_app/data_storage/model_dataset.py`

`write_model_dataset()` atomically writes immutable gzip JSONL files for
training, validation, test, and holdout, plus `request.json` and
`manifest.json`. The manifest records file hashes, time ranges, candidate and
target counts, and quality-filter counts.

### `src/trading_app/services/model_dataset.py`

Offline model-dataset preparation:

- `build_model_dataset()` verifies feature/label hashes and common M1
  provenance, calculates chronological boundaries, joins by checkpoint,
  applies quality filters and boundary purging, then writes four splits;
- `_joined_rows()` performs the streaming join without loading the complete
  two-year compressed datasets into memory;
- `_load_artifact()` verifies each input data-file SHA-256 hash;
- `_validate_provenance()` refuses to combine different source histories;
- `main()` exposes `python -m trading_app.services.model_dataset`.

This service prepares model input but does not fit, select, calibrate, or run a
model and cannot place orders.

### `src/trading_app/research/logistic_baseline.py`

Auditable NumPy implementation of the first trained three-action baseline:

- `fit_standardizer()` calculates feature mean and standard deviation from
  TRAIN only;
- `train_logistic_model()` fits L2-regularized multinomial logistic regression
  with deterministic Adam passes over compressed TRAIN rows;
- `LogisticModel.predict_proba()` returns GOOD_LONG, GOOD_SHORT, and NO_EDGE
  probabilities;
- `evaluate_model()` calculates confusion, accuracy, macro-F1, log loss,
  multiclass Brier score, action coverage, and after-cost label-utility
  screening metrics;
- `evaluate_constant_action()` supplies NO_TRADE and train-majority references.

All training/evaluation readers require both long and short `net_price_ticks`.
Rows with one ambiguous/unknown side are excluded consistently and counted, so
the evaluator can score every action the classifier might predict.

Candidate geometry is included as a one-hot input. Label utility and its
sequential drawdown are explicitly marked as overlapping-label screening—not
portfolio P&L or an execution backtest.

### `src/trading_app/data_storage/model_artifacts.py`

`write_logistic_artifact()` atomically writes an immutable `model.npz`,
`request.json`, `report.json`, and hash manifest. The artifact records that
orders are disabled and the holdout file was not opened.

### `src/trading_app/services/logistic_baseline_research.py`

Offline first-model workflow:

- `run_logistic_baseline_research()` verifies only TRAIN/VALIDATION/TEST hashes,
  fits preprocessing and models on TRAIN, selects L2/abstention threshold on
  VALIDATION, evaluates the frozen selection once on TEST, and never opens
  HOLDOUT;
- `_selection_key()` chooses validation label utility first, then macro-F1 and
  lower log loss;
- `_verified_split()` rejects changed or missing input files;
- `main()` exposes
  `python -m trading_app.services.logistic_baseline_research`.

This is genuine ML training, but only an offline bar-label screening baseline.
It cannot place orders, generate an approved strategy, or establish portfolio
profitability.

### `src/trading_app/research/geometry_continuation.py`

Pure measurement logic for the fixed-barrier geometry and continuation audit:

- `training_volatility_thresholds()` defines LOW/MEDIUM/HIGH regimes from
  TRAIN-only 60-minute average range values;
- `build_geometry_continuation_report()` measures stop/target/cost ratios,
  stop-vs-M1-noise ratios, first-barrier outcomes, event timing, continuation
  beyond fixed targets, conservative pre-target adverse movement, and path
  behavior by candidate/horizon/session/volatility;
- compact `NumericSummary`, `PathAggregate`, and `ContinuationAggregate`
  objects avoid loading the full multi-year dataset into Python object lists.

Continuation is counted only when the path label's MFE timestamp is later than
the target event. Results are M1-bar diagnostics, not execution P&L.

### `src/trading_app/data_storage/diagnostic_reports.py`

`write_diagnostic_report()` atomically writes immutable `request.json`,
`report.json`, and `manifest.json` with SHA-256 hashes and explicit no-order,
no-training, and no-HOLDOUT flags.

### `src/trading_app/services/geometry_continuation_audit.py`

Offline audit orchestration:

- `run_geometry_continuation_audit()` verifies model/path/barrier provenance,
  opens only TRAIN/VALIDATION/TEST, verifies 60/240/1,440-minute path files,
  excludes horizons reaching HOLDOUT, and writes the immutable report;
- `_joined_development_paths()` performs a chronological streaming many-
  candidate-to-one-path join without opening `holdout.jsonl.gz`;
- `main()` exposes
  `python -m trading_app.services.geometry_continuation_audit`.

This service does not connect to MT5, train a model, or place trades.

### `src/trading_app/research/position_lifecycle_protocol.py`

Pure construction and validation of the dynamic-position research rules:

- `PositionLifecycleProtocolConfig` validates entry/decision cadence, maximum
  hold, fixed utility horizons, and wider volatility-scaled stop candidates;
- `build_position_lifecycle_protocol()` verifies the geometry audit bundle and
  its model/path/barrier manifests, imports executable cost assumptions, and
  defines neutral entries, repeated state, HOLD/CLOSE/INDIFFERENT/CENSORED
  labels, censoring, split purging, and no-HOLDOUT safety;
- `validate_position_lifecycle_protocol()` rejects edited hashes, unsafe splits,
  enabled execution/training, or hindsight-best exit labels;
- `protocol_sha256()` provides deterministic payload identity.

The protocol specifies future dataset behavior. It does not generate examples,
train a model, connect to MT5, or place orders.

### `src/trading_app/data_storage/lifecycle_protocols.py`

- `write_position_lifecycle_protocol()` atomically writes one immutable
  `protocol.json` and hashed `manifest.json` bundle and refuses overwrite;
- `load_position_lifecycle_protocol()` verifies both the saved file hash and
  the protocol's internal payload hash before returning it.

### `src/trading_app/services/lock_position_lifecycle_protocol.py`

`main()` exposes
`python -m trading_app.services.lock_position_lifecycle_protocol`. It binds the
default 60-minute entry cohort, five-minute decisions, 240-minute maximum hold,
5/15/60-minute utility labels, and 1.5x/2.0x past-range stop candidates to the
verified real audit. It writes no model and opens no HOLDOUT split.

### `tests/test_position_lifecycle_protocol.py`

Tests source/report tamper detection, cost-derived indifference margin, safe
defaults, HOLDOUT isolation, immutable writes, protocol tamper detection,
cadence validation, and duplicate CLI failure.

### `src/trading_app/research/position_lifecycle.py`

Pure repeated-position row generation from the locked protocol:

- `FeatureCheckpoint` stores only quality and stop-geometry metadata while rows
  reference the full immutable feature source by timestamp;
- `LifecycleBuildStats` accumulates entries, terminations, labels, and censoring;
- `generate_position_lifecycle_rows()` creates hourly long/short cohorts for the
  two locked stops and emits surviving state every five minutes;
- `_scan_position_path()` uses long bid exits and short ask approximations,
  recorded spread, slippage, commission, fixed protective stops, gap censoring,
  and observed-to-date MFE/MAE;
- `_lifecycle_label()` compares close-now with a fixed future close or earlier
  stop for 5/15/60 minutes and prevents max-hold/split crossing.

No hindsight-best exit, model fitting, MT5 connection, or order method exists.

### `src/trading_app/data_storage/position_lifecycle.py`

`write_position_lifecycle_dataset()` atomically writes compressed
TRAIN/VALIDATION/TEST files, SHA-256 hashes, `request.json`, `manifest.json`, and
`quality_report.json`. It refuses overwrite and never creates HOLDOUT output.

### `src/trading_app/services/position_lifecycle_dataset.py`

- `build_position_lifecycle_dataset()` verifies the locked protocol, geometry
  audit, model/path/barrier/feature manifests, raw M1 request, and every source
  chunk manifest before generating rows;
- `_load_feature_checkpoints()` opens only development timestamps and retains a
  compact five-minute reference index;
- `_development_bars()` excludes bars at/after the declared HOLDOUT boundary;
- `main()` exposes `python -m trading_app.services.position_lifecycle_dataset`.

### `tests/test_position_lifecycle_dataset.py`

Tests rising-path HOLD labels, short executable-side stop/CLOSE labels,
chronological split censoring, prevention of cross-split position states,
immutable compressed files, quality counts, and safety flags.

### `src/trading_app/research/lifecycle_logistic.py`

Pure binary lifecycle model machinery:

- `LifecycleMatrix` carries numeric state values, horizon labels, after-cost
  HOLD-minus-CLOSE utility, and side/stop/month groups;
- `fit_binary_standardizer()` fits mean/scale on clear TRAIN labels only;
- `train_binary_lifecycle_model()` uses deterministic chronological mini-batch
  Adam with L2 regularization;
- `evaluate_lifecycle_model()` applies symmetric HOLD/CLOSE confidence with an
  ABSTAIN region and reports calibration, macro-F1, coverage, incremental
  utility, and side/stop/month stability;
- `lifecycle_references()` reports ALWAYS_CLOSE, ALWAYS_HOLD, and a diagnostic
  hindsight upper bound that is explicitly forbidden as a training target.

### `src/trading_app/data_storage/lifecycle_model_artifacts.py`

`write_lifecycle_logistic_artifact()` atomically stores three horizon models,
TRAIN-only preprocessing, thresholds, report/request JSON, NPZ weights, and
SHA-256 hashes. It refuses overwrite and records no-HOLDOUT/no-order flags.

### `src/trading_app/services/lifecycle_logistic_research.py`

- `_load_feature_index()` verifies and loads only pre-HOLDOUT OK feature rows;
- `_load_lifecycle_matrix()` joins immutable entry/current feature snapshots
  with normalized observed position state and 5/15/60-minute labels;
- `run_lifecycle_logistic_research()` trains on TRAIN, selects L2/confidence on
  VALIDATION, evaluates the frozen winner once on TEST, reports feature drift,
  and never opens HOLDOUT;
- `main()` exposes `python -m trading_app.services.lifecycle_logistic_research`.

The real models are rejected because TEST incremental utility is negative at
all horizons. They cannot place trades or advance to policy replay.

### `tests/test_lifecycle_logistic_research.py`

Builds a synthetic hash-bound lifecycle/feature source, trains all three
horizons, verifies immutable model output and subgroup metrics, and places an
invalid HOLDOUT file beside the development splits to prove it is never opened.

## Point-in-time external macro context

### `src/trading_app/macro_data/schemas.py`

Defines `MacroSeriesDefinition`, `MacroObservation`, and `AvailabilityBasis`.
`APPROVED_FRED_SERIES` allowlists only `DTWEXBGS`, `DGS2`, `DGS10`, and
`DFII10` and records their official source/release/frequency/units metadata.

### `src/trading_app/macro_data/interface.py`

`MacroDataGateway` is the read-only provider boundary. It contains only
`fetch_series()` and has no order, broker, or mutation operation.

### `src/trading_app/macro_data/fred.py`

- `FredCsvGateway.fetch_series()` downloads official FRED graph CSV for an
  allowlisted series;
- `_parse_csv()` skips declared missing values, rejects malformed chronology,
  and assigns `available_at=retrieved_at` because latest-vintage CSV does not
  prove the original publication timestamp;
- `_download()` uses the Python standard library, so no paid dependency or API
  key is required.

### `src/trading_app/macro_data/fake.py`

`FakeMacroGateway` supplies deterministic values for tests without internet.

### `src/trading_app/macro_data/asof.py`

`resolve_as_of()` enforces both economic observation date and actual
availability timestamp. A historical value downloaded today cannot appear in
yesterday's feature row.

### `src/trading_app/data_storage/macro_snapshots.py`

- `write_macro_snapshot()` atomically writes request, JSONL observations,
  quality report, manifest, and SHA-256 records and refuses ID reuse;
- `load_macro_snapshot()` verifies every hash and row count before returning
  observations.

### `src/trading_app/services/fred_macro_collect.py`

- `collect_fred_macro_snapshot()` fetches all requested approved series at one
  UTC retrieval instant and persists source metadata/safety flags;
- `main()` exposes `python -m trading_app.services.fred_macro_collect`.

### `src/trading_app/services/macro_asof_audit.py`

- `run_macro_asof_audit()` hash-verifies macro and lifecycle inputs, reads only
  TRAIN/VALIDATION/TEST, and writes an immutable availability report;
- `_audit_checkpoints()` compares strict `available_at` coverage with an unsafe
  date-only counterfactual so leakage is visible rather than hidden;
- `_strict_coverage_mask()` processes retrieval/publication events
  chronologically;
- `main()` exposes `python -m trading_app.services.macro_asof_audit`.

### `tests/test_macro_data.py`

Tests FRED CSV parsing, allowlisting, missing values, retrieval-time
availability, immutable snapshots, hashes, and no historical backdating.

### `tests/test_macro_asof_audit.py`

Proves that a January 1 value retrieved January 3 is blocked from a January 2
checkpoint even though an unsafe observation-date-only join would expose it.
It also verifies no HOLDOUT access, no training, and immutable audit IDs.

### `src/trading_app/macro_data/fred_api.py`

- `FredVintageGateway.fetch_series()` requests official API v1 observations by
  real-time period (`output_type=1`), paginates to the declared count, and
  rejects unfinished real-time dates;
- `_parse_vintage_rows()` converts each initial/revised version into a typed
  observation available at next-day UTC and assigns a stable revision ID;
- `_get_json()` uses the standard library and turns HTTP/network/JSON failures
  into sanitized `FredApiError` messages that contain no key or keyed URL.

### `src/trading_app/services/fred_vintage_collect.py`

- `collect_fred_vintage_snapshot()` gathers the four approved series and writes
  an immutable request that records API use but never the credential;
- `main()` loads the key from local `.env`, requires an explicit completed
  real-time end date, and exposes
  `python -m trading_app.services.fred_vintage_collect`.

### `tests/test_fred_vintage_data.py`

Tests pagination, next-day publication safety, invisibility of revisions before
availability, error redaction, immutable storage, revision counts, and explicit
no-HOLDOUT/no-training flags. All provider responses are mocked.

## Macro checkpoint feature dataset

### `src/trading_app/research/macro_features.py`

- `MACRO_FEATURE_NAMES` fixes the 18-feature schema;
- `_SeriesState.advance()` applies new/revised values only after their proven
  conservative availability time;
- `_SeriesState.latest_history()` returns the most recent six released
  observations known at a checkpoint;
- `generate_macro_feature_rows()` calculates each series level, one/five
  release changes, information age, Treasury slope, and nominal-real spread,
  while recording exact source revision provenance.

### `src/trading_app/data_storage/macro_features.py`

`write_macro_feature_dataset()` atomically writes immutable compressed
TRAIN/VALIDATION/TEST files, quality/age statistics, source hashes, and explicit
no-HOLDOUT/no-training/no-order flags.

### `src/trading_app/services/macro_feature_dataset.py`

- `build_macro_feature_dataset()` verifies the snapshot, lifecycle splits, and
  audit hashes and requires 100% strict coverage before generating features;
- `_load_unique_checkpoints()` deduplicates repeated lifecycle states to one
  macro row per timestamp and verifies each split hash;
- `main()` exposes `python -m trading_app.services.macro_feature_dataset`.

### `tests/test_macro_feature_dataset.py`

Tests that a revised dollar value is invisible before its availability time,
verifies hand-calculated changes and curve spreads, and exercises the complete
immutable hash-bound service without HOLDOUT or model training.

## Paired macro lifecycle logistic experiment

### `src/trading_app/services/lifecycle_logistic_research.py`

The original price-only service remains backward compatible and now supports a
strict optional paired context:

- `_load_macro_feature_index()` verifies the immutable macro feature schema,
  request/split hashes, chronology, counts, finite values, and safety flags;
- `_load_lifecycle_matrix()` appends the current checkpoint's 18 macro values
  only when the optional index is supplied;
- `_paired_comparison()` verifies that the price-only artifact used the same
  lifecycle manifest and exact training/search configuration, then calculates
  validation and TEST utility deltas;
- `run_lifecycle_logistic_research()` records `PRICE_ONLY` or
  `PRICE_PLUS_POINT_IN_TIME_FRED_MACRO` and keeps HOLDOUT sealed.

### `src/trading_app/services/lifecycle_macro_logistic_research.py`

Command-line wrapper for the mandatory paired experiment. It requires the
lifecycle dataset, macro feature dataset, immutable price-only artifact, and a
new research ID; prints horizon TEST deltas and explicitly records that no
automatic promotion is allowed.

### `tests/test_lifecycle_logistic_research.py`

Now also creates a synthetic point-in-time macro feature source, compares it
with a price-only artifact, verifies exactly 18 added features, and rejects any
attempt to change the paired hyperparameter grid.

## Broker-neutral ICMarkets/Exness research profiles

### `src/trading_app/research/broker_profiles.py`

- `BrokerResearchProfile` binds broker/symbol identity, history normalization,
  broker-local offset, scheduled-gap classifier, and documented rollover policy;
- `research_profile_for()` fails closed unless settings exactly match reviewed
  ICMarkets XAUUSD or Exness XAUUSDm assumptions;
- `icmarkets_gap_classifier()` preserves the existing seasonal broker-midnight
  behavior;
- `exness_gap_classifier()` recognizes measured summer/winter daily maintenance,
  weekend closures, and unexpected gaps separately;
- `utc_history_offset()` supplies the measured Exness zero offset.

### `src/trading_app/research/features.py`

`generate_m1_feature_rows()` now accepts a broker-local offset resolver while
retaining the established default for existing ICMarkets callers.

### `src/trading_app/research/path_labels.py`

`M1BarSeries.from_bars()` accepts a reviewed gap classifier. Censoring now uses
the recorded scheduled-gap prefix rather than hardcoded ICMarkets local-hour
fallbacks, making the invariant broker-neutral.

### Feature and label services

`feature_dataset.py`, `path_label_dataset.py`, and `barrier_label_dataset.py`
now select and persist an explicit broker profile, validate the source's actual
offset mode/hours, and pass broker-specific time/gap behavior to pure research
code. Cost-aware Exness commands remain operator-blocked pending commission.

### `tests/test_broker_research_profiles.py`

Tests exact Exness profile acceptance, wrong-offset rejection, summer/winter
daily breaks, weekend classification, unexpected data gaps, and support across
all three downstream service guards.

### `src/trading_app/services/bar_history_resample.py`

Offline command that processes the saved M1 dataset chunk by chunk:

- `derive_bar_history()` verifies source chunks, rejects non-contiguous source
  requests, derives selected timeframes, writes immutable artifacts, and resumes
  safely;
- `main()` accepts the source dataset root, immutable derivation ID, and
  comma-separated target timeframes.

It never connects to MT5 and cannot train or trade.

### `src/trading_app/services/bar_history_quality_report.py`

Offline CLI that runs the complete derived dataset quality gate, prints a
per-timeframe table, writes `quality_report.json`, and exits nonzero when the
dataset is blocked.

### `tests/test_mt5_history_backfill.py`

Tests multi-date writes, deterministic unique run IDs, repeated-run skipping,
weekend skipping without a broker request, and continuation after one missing
history window—all with fake MT5 data.

### `tests/test_mt5_bar_history.py`

Uses fake MT5 bars to test five-year-style availability probing, unavailable
chunks, bars-only collection, immutable resume, changed-request rejection,
duplicate/out-of-order blocking, current/future-date rejection, storage
estimates, and saved-file hash tamper detection. It requires no real terminal.

### `tests/test_bar_resampling.py`

Tests hand-calculated UTC M5 OHLC/volume/spread aggregation, missing-M1 bucket
rejection, and deliberate D1 deferral.

### `tests/test_bar_history_resample.py`

Tests the complete immutable source-load/derive/resume workflow, changed
derivation rejection, output counts, and blocked-source refusal using fake M1
history only.

### `tests/test_bar_history_quality_report.py`

Tests successful alignment/count/hash/completeness auditing, table/report output,
and rejection of a deliberately modified derived JSONL file.

### `tests/test_mt5_native_bar_audit.py`

Tests exact H4 aggregation, OHLC mismatch detection, observed native
boundaries, immutable report writing, and explicit no-order/no-ML flags using
fake MT5 responses.

### `tests/test_session_bar_derivation.py`

Tests summer/winter broker-midnight boundaries, rollover handling,
missing-minute rejection, hash-bound provenance, immutable output, and
no-order/no-ML flags.

### `tests/test_path_label_dataset.py`

Tests hand-calculated long/short executable-side accounting, MFE/MAE, future
horizon isolation, weekend censoring, scheduled-rollover handling, compressed
storage, immutability, and explicit no-training/no-order flags.

### `tests/test_feature_dataset.py`

Tests past-only feature generation and immutable storage.

Coverage includes:

- changing a future bar cannot change a previous feature row;
- missing contiguous history degrades rolling-window features instead of filling
  fake values;
- compressed feature dataset writing;
- immutable dataset IDs;
- explicit no-training/no-order flags.

### `tests/test_barrier_label_dataset.py`

Tests first-barrier label accounting and immutable storage.

Coverage includes:

- long target-first and short stop-first accounting;
- same-bar stop/target ambiguity handling;
- missing past-window censoring;
- compressed barrier-label dataset writing;
- immutable dataset IDs;
- explicit no-training/no-order flags.

### `tests/test_model_dataset.py`

Tests chronological boundary assignment, future-label overlap purging,
feature/label provenance rejection, quality filtering, four split files,
immutable dataset IDs, and explicit no-training/no-order flags.

### `tests/test_logistic_baseline_research.py`

Tests train-only preprocessing, deterministic logistic fitting, one-sided
unknown-utility filtering, validation candidate selection, test reporting,
immutable artifacts, no-order flags, and the no-holdout guarantee. The test
deliberately corrupts the holdout gzip file; training still succeeds, proving
that the service does not open it.

### `tests/test_geometry_continuation_audit.py`

Tests exact cost/target ratios, post-target continuation, immutable output,
source joining, no-training/no-order flags, and the no-HOLDOUT guarantee. Its
HOLDOUT gzip is deliberately corrupted; the audit still succeeds because that
file is never opened.

## Chronological multi-run baseline files

### `src/trading_app/simulator/loader.py`

`ReplayDataset` now preserves requested start/end timestamps and the manifest's
missing-bar estimate so multi-run selection can enforce completeness and
chronology.

### `src/trading_app/simulator/multi_run.py`

- `discover_replay_datasets()` finds manifests by exact run-ID prefix, loads
  normalized ticks/bars, requires complete bars, validates broker symbol
  compatibility, sorts runs chronologically, and rejects overlaps;
- `evaluate_multi_run_baselines()` generates the same fixed baselines separately
  for each run, preserves chronological result order, and produces both per-run
  and aggregate cost-stress summaries;
- `RunBaselineEvaluation` stores one baseline/day result;
- `MultiRunBaselineEvaluation` stores all days plus aggregate scenarios;
- `MultiRunBaselineReport` records selected run IDs and complete provenance.

### `src/trading_app/services/multi_run_baseline_research.py`

Offline command-line service that:

- selects the clean ICMarkets runs by prefix;
- prints selected run IDs;
- prints aggregate `1x`/`1.5x`/`2x` results;
- prints base-cost daily results;
- saves an immutable full JSON report under
  `data/simulations/xauusd/multi_run_baselines/`;
- never connects to MT5 and never sends orders.

### `tests/test_simulator_multi_run.py`

Tests prefix discovery, chronological ordering, complete-bar enforcement,
multi-day aggregation, and the no-trade reference.

### `tests/test_multi_run_baseline_research.py`

Tests the complete CLI report, selected-run provenance, table output path, and
immutable research IDs.

## Engineering walk-forward files

### `src/trading_app/simulator/walk_forward.py`

- `WalkForwardConfig` declares minimum training, validation, test, and selection
  cost assumptions;
- `build_walk_forward_report()` constructs expanding chronological folds;
- `_select_baseline()` sees training runs only and selects the highest training
  expectancy at the declared cost multiplier;
- `NO_TRADE` scores zero and therefore wins whenever every active baseline has
  negative training expectancy;
- validation and test summaries are calculated only after selection and cannot
  influence the selected baseline;
- `WalkForwardFold` records exact run IDs and train/validation/test metrics.

### `src/trading_app/services/walk_forward_research.py`

Offline engineering command that:

- discovers the clean multi-day runs;
- recreates fixed baseline results;
- selects using training data at stressed costs;
- reports validation and test performance separately;
- writes an immutable JSON report under `data/simulations/xauusd/walk_forward/`;
- explicitly marks the current report as not having an untouched final holdout.

### `tests/test_simulator_walk_forward.py`

Includes a direct leakage test: an active baseline receives a very large profit
only on the test run while all active baselines lose in training. Selection must
still choose `NO_TRADE`, proving the test result cannot leak into selection.

### `tests/test_walk_forward_research.py`

Tests the complete five-run fold, immutable output, and explicit
`untouched_final_holdout=false` audit flag.

## Prospective research protocol files

### `src/trading_app/simulator/baselines.py`

`generate_baseline_plans()` now rejects signals at or beyond the dataset end.
This removes unobservable right-edge plans that previously produced `NO_FILL`
at exactly `10:00`.

### `src/trading_app/research/__init__.py`

Public imports for research-governance helpers.

### `src/trading_app/research/protocol.py`

- `build_prospective_protocol()` reads the engineering walk-forward report and
  freezes the selected fixed baseline, development cutoff, source runs, complete
  geometry/cost assumptions, failed test result, future holdout prefix, and
  minimum holdout size;
- the protocol explicitly disables ML training, demo execution, and live
  trading;
- `write_locked_protocol()` refuses to overwrite an existing protocol ID;
- `load_and_verify_protocol()` recomputes the protocol hash and rejects modified
  content;
- both the source walk-forward report and protocol receive SHA-256 audit hashes.

### `src/trading_app/services/lock_research_protocol.py`

Command-line service that creates one immutable prospective protocol under
`data/research_protocols/xauusd/`. It does not connect to MT5, train a model, or
place orders.

### `tests/test_research_protocol.py`

Tests frozen rule/cutoff/safety fields and detects post-lock content tampering.

### `tests/test_lock_research_protocol.py`

Tests the complete command and immutable protocol IDs.

## Prospective holdout collection and evaluation files

These files remain tested and auditable, but their current narrow mean-reversion
protocol is retired as a strategy-promotion gate. They are not the active next
step; see `docs/xauusd_research_plan.md`.

### `src/trading_app/research/holdout.py`

Protocol-enforced orchestration for genuinely new data:

- `run_protocol_holdout_collection()` verifies the locked safety flags, local
  ICMarkets/XAUUSD demo settings, protocol creation time, development cutoff,
  and completed session time before calling the existing read-only historical
  backfill;
- `_source_session()` reads the hash-verified walk-forward report and derives
  the unchanged `09:00`-`10:00` UTC session;
- `_prospective_cutoff()` uses the later of the development cutoff and protocol
  creation timestamp, preventing already-seen pre-lock data from being relabeled
  as prospective;
- `evaluate_prospective_holdout()` requires at least five matching complete
  runs, then evaluates only the locked baseline at the locked stressed cost;
- `ProspectiveRunEvaluation` and `ProspectiveHoldoutReport` preserve per-session
  and aggregate results with exact protocol provenance.

This module cannot submit orders and does not fit or train a model.

### `src/trading_app/services/prospective_holdout_collect.py`

- `main()` loads and verifies the immutable protocol, reads `.env`, invokes
  `run_protocol_holdout_collection()`, and prints each date's safe status;
- the command derives the broker, prefix, and session from the lock instead of
  letting them be changed at the command line.

### `src/trading_app/services/prospective_holdout_evaluate.py`

- `main()` discovers only complete runs with the locked prefix, invokes the
  frozen-rule evaluator, and prints the aggregate holdout result;
- `_write_report()` writes one immutable JSON artifact under
  `data/simulations/xauusd/prospective_holdout/`;
- the artifact explicitly records `rule_changes_allowed=false` and
  `ml_training_performed=false`.

### `src/trading_app/research/__init__.py`

Exports the protocol and prospective holdout types/functions as the public
research-governance interface.

### `tests/test_research_holdout.py`

Uses fake MT5 history and synthetic replay datasets to test duplicate-safe
collection, broker matching, post-lock timing, completed-session checks, exact
session matching, five-run gating, and frozen-rule/frozen-cost evaluation.

### `tests/test_prospective_holdout_evaluate.py`

Tests immutable prospective report writing and explicit no-ML/no-rule-change
audit fields.

## Exness Standard pricing safety and comparable research artifacts

### `src/trading_app/research/broker_profiles.py`

- `BrokerResearchProfile.account_pricing_type` records the reviewed pricing
  interpretation separately from the demo/real environment type;
- `expected_commission_per_lot_per_side` is `0` for Exness `XAUUSDm` Standard
  pricing and remains operator-declared for the current ICMarkets profile;
- `validate_declared_commission()` rejects a cost argument that conflicts with
  a reviewed profile, preventing accidental reuse of ICMarkets commission.

### `src/trading_app/services/path_label_dataset.py`

`build_path_label_dataset()` validates declared commission before reading the
source and persists `account_pricing_type` in the immutable request.

### `src/trading_app/services/barrier_label_dataset.py`

`build_barrier_label_dataset()` applies the same pricing guard and provenance
field before generating fixed-barrier comparison labels.

### `tests/test_broker_research_profiles.py`

Tests prove that Exness `XAUUSDm` accepts zero separate commission and rejects
`3.50`, while retaining the broker timing/gap tests.

## ICMarkets Standard/Raw pricing separation

### `src/trading_app/config.py`

- `BrokerPricingType` distinguishes `STANDARD`, `RAW_SPREAD`, and an unsafe
  `UNSPECIFIED` default;
- `Settings.broker_pricing_type` loads
  `TRADE_AI_BROKER_PRICING_TYPE` independently of demo/real account mode.

### `src/trading_app/research/broker_profiles.py`

- `research_profile_for()` attaches zero commission to ICMarkets Standard and
  `3.50` per lot per side to the currently reviewed USD Raw Spread assumption;
- `validate_declared_commission()` refuses cost-aware labeling when pricing is
  unspecified or when the declared commission conflicts with the pricing tier.

### `src/trading_app/services/mt5_bar_history.py`

`collect_m1_bar_history()` now stores `broker_pricing_type` in every new source
request so future Standard and Raw histories cannot silently share provenance.

### `src/trading_app/services/path_label_dataset.py`

`build_path_label_dataset()` records whether pricing came from the source
request or an explicit operator confirmation for a legacy immutable source.

### `src/trading_app/services/barrier_label_dataset.py`

`build_barrier_label_dataset()` records the same pricing provenance before
writing cost-aware fixed-barrier labels.

### `tests/test_config.py`

Tests typed pricing configuration and proves it remains separate from `demo`.

### `tests/test_broker_research_profiles.py`

Tests Standard/Raw commission mismatch rejection and unspecified fail-closed
behavior.

## Gradient-boosted lifecycle research

### `src/trading_app/research/lifecycle_logistic.py`

`evaluate_lifecycle_probabilities()` exposes the same classification,
abstention, calibration, subgroup, and incremental-utility metrics to linear
and tree models. This prevents metric drift between model families.

### `src/trading_app/services/lifecycle_boosted_research.py`

- `BoostedTreeConfig` defines the small predeclared complexity choices;
- `run_lifecycle_boosted_research()` verifies lifecycle/macro/reference hashes,
  opens TRAIN/VALIDATION/TEST only, fits one model per horizon, selects on
  VALIDATION, evaluates TEST once, and writes the paired comparison;
- `_hold_probabilities()` validates binary class ordering before evaluation;
- `_reference_report()` rejects mismatched or HOLDOUT-contaminated references;
- `_paired_comparison()` compares the tree against `ALWAYS_CLOSE`, corrected
  price logistic, and corrected macro logistic;
- `_stability()` reports side, stop, and positive-month consistency;
- internal random early stopping is disabled so chronology is not replaced by
  a random validation subset.

### `src/trading_app/data_storage/lifecycle_boosted_artifacts.py`

`write_lifecycle_boosted_artifact()` atomically writes request/report files and
the three local joblib models, records hashes, and marks HOLDOUT/orders false.
Joblib files must only be loaded after hash verification and must never come
from an untrusted source.

### `tests/test_lifecycle_boosted_research.py`

Runs a complete synthetic price/macro/tree experiment, uses a deliberately
invalid HOLDOUT sentinel, checks immutable IDs, and verifies safety flags.

### `pyproject.toml`

Declares NumPy and scikit-learn 1.9 as runtime dependencies so editable install
provides the model runtime without manual `PYTHONPATH` or separate ML installs.

## MT5 tick-history availability measurement

### `src/trading_app/services/mt5_tick_history_probe.py`

- `probe_tick_history()` validates ICMarkets Standard provenance, samples up
  to three completed weekday windows per calendar chunk, and writes one
  immutable metrics report without storing bulk ticks;
- `_probe_window()` distinguishes unavailable history from real gateway/data
  failures;
- `_summarize_window()` measures tick count, ordering, same-timestamp events,
  maximum quote gap, and p50/p90/p99 spread points;
- `_sample_starts()` spreads samples across each chunk instead of treating one
  weekend/holiday window as proof that a whole month is unavailable;
- `_report_payload()` records broker/pricing/time normalization, density,
  approximate uncompressed storage, safety flags, and a content hash;
- `main()` exposes `python -m trading_app.services.mt5_tick_history_probe` and
  never calls bars, positions, orders, or model code.

### `tests/test_mt5_tick_history_probe.py`

Uses a date-aware fake gateway to prove available/unavailable chunk handling,
sample-only behavior, immutable IDs, metrics, no bulk storage, and rejection of
Raw pricing while the Standard probe is active.

### `src/trading_app/services/mt5_tick_time_audit.py`

`audit_tick_time_normalization()` compares seasonal broker-time and native UTC
ticks against M1 OHLC. `_ohlc_match()` aggregates minute tick bids, while
`_summarize()` applies the predeclared evidence gate before bulk collection.

### `src/trading_app/services/mt5_tick_history_collect.py`

`collect_tick_history()` verifies Standard-demo and timestamp-audit provenance,
then writes resumable UTC-day chunks. `_read_verified_audit()` rejects edited,
inconclusive, stale, or broker-mismatched evidence.

### `src/trading_app/data_storage/tick_history.py`

`prepare_tick_dataset()` locks the request; `summarize_ticks()` measures
chronology/gaps/spreads; `write_tick_chunk()` atomically writes gzip JSONL and
hashes; `verify_existing_chunk()` checks both hashes before resume skips it.

### `tests/test_mt5_tick_time_audit.py` and `tests/test_mt5_tick_history_collect.py`

Fake responses test timestamp selection, gzip output, weekends, resume,
immutable provenance, tamper rejection, and absence of order calls.

### `src/trading_app/services/tick_m1_fidelity_audit.py`

- `run_tick_m1_fidelity_audit()` hash-verifies ticks, M1 bars, and existing
  barrier labels, then writes one immutable no-HOLDOUT report;
- `_load_bars()` reads only M1 chunks overlapping tick coverage and rejects
  non-OK quality or changed hashes;
- `_load_ambiguous_cases()` extracts only M1 same-bar ambiguities and maps the
  reported event minute without using later information;
- `_scan_ticks()` streams 40 million rows rather than loading them in memory,
  compares bid and actual ask OHLC, measures constant-spread errors, and records
  first executable barrier touches;
- `_resolution_report()` reports target-first, stop-first, tied, and
  unreproduced outcomes by candidate and side;
- `_counter_quantile()` calculates spread percentiles from compact counts.

### `tests/test_tick_m1_fidelity_audit.py`

Builds synthetic immutable tick/M1/label inputs and proves that tick order
resolves an M1 same-bar ambiguity, bid/ask OHLC is measured, IDs are immutable,
and HOLDOUT/training/orders remain false.

### `src/trading_app/services/tick_correction_dataset.py`

- `build_tick_correction_dataset()` verifies the tick, fidelity, barrier,
  lifecycle, and protocol hashes and enforces the locked HOLDOUT cutoff;
- `_load_quote_minutes()` streams verified ticks into exact bid/ask minute
  paths without retaining millions of tick objects;
- `_build_barrier_corrections()` preserves past-defined distance geometry but
  replaces approximated entries/exits with executable tick sides;
- `_resolve_pending_touches()` performs a second streaming pass so first
  target/stop order and adverse stop gaps use actual ticks;
- `_build_lifecycle_positions()` reconstructs existing development positions
  with real ask entries and protective stops;
- `_finalize_lifecycle()` recalculates CLOSE/HOLD utility, censors states that
  real ticks stopped earlier, and reports transitions by horizon/side/stop/
  spread regime;
- `_finalize_barriers()` writes outcome, best-action, and utility transitions
  by side, candidate, and entry-spread regime;
- `_write_dataset()` atomically persists deterministic gzip rows and a manifest
  containing hashes and false HOLDOUT/training/order flags.

### `tests/test_tick_correction_dataset.py`

Tests executable ask entry, tick-ordered barrier resolution, adverse stop
handling, lifecycle censoring after an earlier real stop, deterministic
artifact safety flags, and immutable output behavior.

### `src/trading_app/research/multifidelity_protocol.py`

- `build_multifidelity_protocol()` records the owner-authorized retirement of
  the rejected protocol, separates M1 feature and tick-label roles, freezes
  development/embargo/HOLDOUT chronology, and defines monthly walk-forward
  windows and allowed/forbidden next steps;
- `validate_multifidelity_protocol()` verifies the internal payload hash,
  prospective chronology, sealed HOLDOUT, forbidden M1-only execution labels,
  and false training/order flags.

### `src/trading_app/data_storage/multifidelity_protocols.py`

- `write_multifidelity_protocol()` atomically writes an immutable protocol
  bundle and manifest hash;
- `load_multifidelity_protocol()` checks both the manifest file hash and the
  protocol's internal content hash before returning it.

### `src/trading_app/services/lock_multifidelity_protocol.py`

- `lock_multifidelity_protocol()` inventories every source and writes the
  generation-two protocol without reading future labels;
- `_m1_inventory()` verifies all 34 quality-OK bar chunks and 999,527 bars;
- `_tick_inventory()` verifies all 64 compressed tick chunks and 40,117,559
  ticks;
- `_fidelity_inventory()` and `_correction_inventory()` verify the evidence
  that justifies strict data roles;
- `_retired_protocol_inventory()` preserves the old protocol hash and marks it
  ineligible for promotion;
- `_validate_common_provenance()` prevents broker, symbol, pricing, or timestamp
  normalization mixing.

### `tests/test_multifidelity_protocol.py`

Tests owner-authorized boundary reset, prospective chronology, strict M1/tick
roles, immutable storage, tamper detection, broker mixing rejection, and false
HOLDOUT/training/order flags.

### `src/trading_app/services/generation2_development_dataset.py`

- `build_generation2_development_dataset()` verifies the generation-two
  protocol and bound M1/tick requests, calculates only needed five-minute
  features, builds tick labels, and writes no model;
- `_development_features()` streams the complete 34-month M1 series but keeps
  only April--July five-minute checkpoints and past-only feature values;
- `_fold_roles()` assigns April/May/June chronology and excludes any label whose
  future horizon crosses a fold boundary;
- `_build_barrier_cases()` uses past M1 average ranges for geometry and real
  ask/bid ticks for entry and exit truth;
- `_barrier_side()` censors missing tick minutes instead of inventing paths;
- `_build_positions()` creates model-free hourly LONG/SHORT cohorts with 1.5x
  and 2x past-range protective stops;
- `_iter_lifecycle_rows()` emits five-minute states and 5/15/60-minute
  HOLD-versus-CLOSE labels using real executable sides and exact stop touches;
- `_write_dataset()` stores features, barrier labels, lifecycle labels, quality,
  request, manifest, hashes, and false HOLDOUT/training/order flags atomically.

### `tests/test_generation2_development_dataset.py`

Tests chronological fold assignment and boundary purge, real ask entry and
ordered bid exit, lifecycle feature references, tick-close utility, three-file
hash manifests, and sealed HOLDOUT/training/order flags.

### `src/trading_app/services/generation2_lifecycle_baseline.py`

- `run_generation2_lifecycle_baseline()` hash-checks the generation-two source,
  trains fixed logistic models for 5/15/60 minutes in both chronological folds,
  and reports validation utility without opening HOLDOUT;
- `_load_features()` accepts only quality-OK five-minute feature rows;
- `_load_matrices()` joins lifecycle timestamps to features and obeys each
  horizon's stored TRAIN/VALIDATION/EXCLUDED role;
- `_lifecycle_vector()` combines entry and current M1 context with side, stop,
  elapsed time, unrealized result, MFE, MAE, and stop distance known at that
  checkpoint;
- `main()` prints accuracy for context but makes `ALWAYS_CLOSE`-relative tick
  utility and the promotion decision explicit.

### `src/trading_app/data_storage/generation2_model_artifacts.py`

`write_generation2_lifecycle_artifact()` atomically saves all six models,
TRAIN-only means/scales, request, report, and file hashes. It refuses unsafe IDs
or a pre-existing artifact and records training true, HOLDOUT false, orders
false.

### `tests/test_generation2_lifecycle_baseline.py`

Creates April/May/June synthetic rows, proves both walk-forward folds and all
three horizons train, verifies immutable output and safety flags, and leaves a
deliberately invalid HOLDOUT file that the command must not open.

The same test file now also builds a synthetic point-in-time macro snapshot and
proves that the paired run uses identical model settings, persists a distinct
macro artifact, keeps HOLDOUT/orders disabled, and rejects a mismatched epoch
count rather than allowing an unfair comparison.

### `src/trading_app/services/generation2_macro_lifecycle_baseline.py`

`main()` is the dedicated paired macro command. It calls the shared
generation-two trainer with a verified local FRED snapshot and price-only
reference, then prints macro utility, price-only utility, and the delta for
every fold/horizon.

### Generation-two macro additions in
`src/trading_app/services/generation2_lifecycle_baseline.py`

- `_load_macro_features()` applies existing revision-aware `available_at`
  logic to every lifecycle checkpoint and refuses missing coverage;
- `_load_matrices()` can append the state-time macro vector without changing
  lifecycle membership;
- `_paired_price_only_comparison()` hash-checks the reference, requires exact
  training settings, and reports aggregate and LONG/SHORT deltas;
- `run_generation2_lifecycle_baseline()` writes either price-only or paired
  macro reports through the same training/evaluation path.

### Generation-two macro support in
`src/trading_app/data_storage/generation2_model_artifacts.py`

`write_generation2_lifecycle_artifact()` accepts only the declared price-only
or price-plus-macro source type and retains atomic files, hashes, sealed
HOLDOUT, and disabled-order guarantees.

### `src/trading_app/services/generation2_lifecycle_robustness.py`

- `run_generation2_lifecycle_robustness()` verifies the development dataset,
  frozen price/macro artifacts, and local macro snapshot before scoring;
- `_load_frozen_artifact()` restores each fold's saved 60-minute weights,
  bias, mean, scale, and threshold only after checking every artifact hash;
- `_first_position_records()` selects the first validation state once per
  hypothetical position and does not substitute later states when it is
  censored or lacks a quality-OK feature;
- `_probability()` reproduces frozen HOLD probabilities without fitting;
- `_summarize()` aggregates utility by month, day, side, and stop candidate,
  recalculates without partial July and the best day, and measures top absolute
  position/day contribution shares;
- `_interpret()` applies fixed mean, no-July, paired-improvement, positive-day,
  and concentration checks.

### `tests/test_generation2_lifecycle_robustness.py`

Builds synthetic generation-two price and macro models, runs the frozen audit,
proves one validation decision per position, checks no-July output and safety
flags, and verifies immutable audit IDs.

### `src/trading_app/data_storage/diagnostic_reports.py`

`write_diagnostic_report()` now permits the declared generation-two robustness
source while preserving its existing atomic request/report/manifest hashes and
false HOLDOUT/training/order flags.

### `src/trading_app/research/generation2_entry.py`

- `EntryMatrix`, `EntryStandardizer`, and `EntryModel` define the three-action
  entry research data and softmax model;
- `fit_entry_standardizer()` calculates preprocessing from TRAIN only;
- `train_entry_model()` performs deterministic chronological Adam training;
- `evaluate_entry_model()` applies the fixed confidence-to-NO_TRADE rule and
  reports utility, coverage, classification, month, and predicted-side metrics;
- `entry_references()` calculates NO_TRADE, always-LONG, always-SHORT, and
  non-tradable hindsight-oracle references.

### `src/trading_app/services/generation2_entry_baseline.py`

- `run_generation2_entry_baseline()` trains each fold/candidate combination and
  applies positivity, best-constant, and month-stability gates;
- `_load_entry_matrices()` joins only quality-OK M1 features to complete
  bid/ask tick outcomes and preserves stored chronology;
- `_target_action()` catches disagreement between saved `best_action` and
  executable LONG/SHORT net ticks;
- `main()` prints utility and no-skill references for all four experiments.

### `src/trading_app/data_storage/generation2_entry_artifacts.py`

`write_generation2_entry_artifact()` atomically persists all four models,
TRAIN-only mean/scale arrays, reports, requests, and hashes with false
HOLDOUT/order flags.

### `tests/test_generation2_entry_baseline.py`

Creates synthetic April/May/June tick-utility labels for both candidates,
trains both folds, verifies references and immutable IDs, and confirms no
HOLDOUT or order path is enabled.

### Boosted support in `src/trading_app/research/generation2_entry.py`

`evaluate_entry_probabilities()` applies the same threshold, classification,
coverage, utility, action, and month metrics to probabilities from logistic or
another model family. This prevents the tree from receiving easier scoring.

### `src/trading_app/services/generation2_entry_boosted.py`

- `EntryBoostedConfig` freezes one small tree configuration;
- `run_generation2_entry_boosted()` trains one tree per fold/candidate on the
  same matrices as logistic and requires positivity, best-constant, logistic,
  and month-stability gates;
- `_load_logistic_reference()` hash-checks the exact paired artifact and
  rejects dataset, candidate, threshold, or HOLDOUT mismatch;
- `main()` prints tree utility, logistic utility, and paired delta.

### `src/trading_app/data_storage/generation2_entry_boosted_artifacts.py`

`write_generation2_entry_boosted_artifact()` stores the four project-created
trees with joblib, plus immutable request/report/model hashes and false
HOLDOUT/order flags. Joblib files are trusted only after local hash validation.

### `tests/test_generation2_entry_boosted.py`

Builds the synthetic logistic reference, trains a tiny fixed tree for tests,
verifies all paired fold/candidate results, model persistence, immutable IDs,
and sealed HOLDOUT/orders.

### `src/trading_app/services/prospective_tick_collection.py`

- `collect_prospective_ticks()` loads and verifies the generation-two protocol,
  active ICMarkets Standard settings, and timestamp audit before appending only
  completed prospective UTC days;
- `build_prospective_tick_status()` verifies each compressed chunk and reports
  operational collection progress without loading labels or models;
- `_validate_protocol_settings()` prevents broker/server/symbol/pricing mixing;
- `_validate_dates()` rejects dates before 6 July and the unfinished current or
  future UTC day;
- `_quality_state()` marks out-of-order or outside-day ticks blocked while
  preserving gap/duplicate/spread measurements;
- `_validate_collection_request()` verifies the appendable root request and
  protocol hashes plus false label/scoring/HOLDOUT/order flags;
- `main()` provides separate `collect` and `status` commands.

The service reuses `data_storage/tick_history.py` for deterministic gzip rows,
daily immutable manifests, data hashes, chronology, duplicates, quote gaps and
spread percentiles. It does not contain an order API.

### `tests/test_prospective_tick_collection.py`

Uses fake historical ticks to prove appendable 6/7 July daily chunks, hash-
verified resume skips, operational-only status fields, no utility/profit
exposure, and safe rejection of pre-HOLDOUT or unfinished dates.

### `src/trading_app/research/tick_microstructure.py`

- `TickMinuteAccumulator.add()` reduces verified bid/ask ticks into UTC-minute
  statistics and records, but does not misclassify, long closure gaps;
- `build_tick_microstructure_row()` uses half-open windows ending at the
  checkpoint and creates 60 past-only features over 1/5/15/60 minutes;
- `_window_features()` calculates activity, directional, movement, spread,
  gap, and duplicate measurements;
- `tick_microstructure_feature_names()` defines stable persisted ordering.

### `src/trading_app/services/generation2_tick_microstructure.py`

- `build_generation2_tick_microstructure()` verifies the locked protocol and
  checkpoints and deliberately opens no outcome-label file;
- `_load_checkpoints()` preserves strict chronology and fold roles;
- `_load_tick_minutes()` verifies the request, manifest set, every chunk,
  exact tick count, and event chronology while streaming ticks;
- `_validate_generation_source()` prevents protocol mixing, HOLDOUT opening,
  prior training, or order-enabled input;
- `main()` prints feature/source counts and explicit safety flags.

### `src/trading_app/data_storage/tick_microstructure.py`

`write_tick_microstructure_dataset()` validates the ID and atomically stores
deterministic compressed rows, reports, manifests, and SHA-256 hashes. Existing
IDs cannot be overwritten.

### `tests/test_generation2_tick_microstructure.py`

Proves current/future ticks cannot alter a past checkpoint, complete 60-minute
history is `OK`, safety flags remain false, hashes are stored, and duplicate
immutable IDs fail safely.

### `src/trading_app/services/generation2_microstructure_model_dataset.py`

- `build_generation2_microstructure_model_dataset()` verifies and joins the
  generation-two M1/barrier dataset with the tick-microstructure dataset;
- `_validate_sources()` checks request, quality-report, protocol, manifest, and
  safety provenance before any join is accepted;
- `_load_features()` indexes only finite quality-`OK` feature rows and enforces
  unique chronology plus checkpoint-exclusive microstructure windows;
- `_join_barriers()` joins exact checkpoints, requires complete LONG and SHORT
  outcomes, validates saved best actions, and preserves barrier fold roles;
- `main()` prints row/feature/candidate counts and explicit safety flags.

### `src/trading_app/data_storage/microstructure_model_dataset.py`

`write_microstructure_model_dataset()` atomically stores deterministic joined
gzip rows, request, quality report, manifest, and SHA-256 hashes. It records
that inspected development barriers were opened while HOLDOUT, ML training,
and orders remained false. Existing IDs cannot be overwritten.

### `tests/test_generation2_microstructure_model_dataset.py`

Tests exact M1/microstructure/outcome joining, degraded-row exclusion, separate
feature families, executable best action, immutable IDs, false HOLDOUT/training/
order flags, and rejection of cross-generation artifact mixing.

### `src/trading_app/services/microstructure_expected_utility.py`

- `ExpectedUtilityConfig` freezes one tree-regressor configuration and a
  deterministic minimum predicted edge; validation is not used to tune it;
- `run_microstructure_expected_utility()` verifies the paired dataset hashes
  and safety flags, trains LONG and SHORT expected-net-tick regressors for
  M1-only and M1-plus-microstructure feature sets, compares validation utility,
  and writes the immutable report;
- `_load_matrices()` creates identical chronological TRAIN/VALIDATION matrices
  for both feature sets, preserving candidate IDs, fold roles, and executable
  LONG/SHORT net-tick targets;
- `_fit_and_evaluate()` fits the fixed regressors and evaluates the shared
  decision rule;
- `_evaluate_predictions()` chooses LONG, SHORT, or `NO_TRADE` from predicted
  net ticks and calculates utility, coverage, month metrics, and side metrics;
- `_validate_dataset()` rejects unpaired, hash-mismatched, HOLDOUT-opened,
  trained-input, or order-enabled artifacts before any model training.

### `src/trading_app/data_storage/microstructure_expected_utility_artifacts.py`

`write_microstructure_expected_utility_artifact()` atomically stores request,
report, locally trained scikit-learn models, manifest, and SHA-256 hashes. It
marks development labels as opened and keeps HOLDOUT/orders false. Existing
research IDs cannot be overwritten.

### `tests/test_microstructure_expected_utility.py`

Builds a toy paired dataset where only the microstructure feature has side
information, then proves the real service evaluates M1-only and
M1-plus-microstructure separately, persists an immutable artifact, and keeps
HOLDOUT/orders disabled.

### `examples/xauusd_icmarkets_standard_research_closeout.json`

The reviewed registry for the ten substantive ICMarkets Standard development
branches. It records exact artifact IDs/paths, branch categories, declared
rejection decisions, and reasons. It excludes collectors and quality tools
because those are infrastructure, not failed trading models.

### `src/trading_app/services/research_decision_closeout.py`

- `build_research_decision_closeout()` reads the registry, verifies every
  branch, rejects opened HOLDOUT/order state, and writes one final report;
- `_verify_branch()` checks artifact identity, report/manifest safety, training
  status, and standardized or legacy gate evidence;
- `_verify_manifest_files()` recomputes every manifest-declared SHA-256 and
  rejects changed, missing, or path-traversing files;
- `_observed_gate()` normalizes `promotion_summary`, `promotion_gate`, and
  robustness `interpretation` formats while preserving legacy evidence;
- `main()` exposes the read-only `research_decision_closeout` command.

This service trains no model, imports no MT5 gateway, opens no prospective
outcome, and contains no order function.

### `src/trading_app/data_storage/research_decision_artifacts.py`

`write_research_decision_artifact()` atomically writes immutable request,
report, and manifest JSON with SHA-256 hashes. The manifest explicitly records
HOLDOUT false, training false, and orders false.

### `tests/test_research_decision_closeout.py`

Builds synthetic current/legacy research artifacts and proves successful
consolidation, exact branch counts, immutable report IDs, hash-tampering
rejection, opened-HOLDOUT rejection, and false order/execution state.

### `src/trading_app/research/multitimeframe_context.py`

- `MultiTimeframeSeries.from_bars()` verifies native M1 bars are one symbol,
  strictly increasing, and aligned to tick size, then stores compact integer
  arrays for fast offline feature generation;
- `context_feature_names()` defines the stable M1/M5/M15/M30/H1/H4/D1 feature
  ordering used by persisted rows;
- `generate_multitimeframe_context_rows()` emits one row after each completed
  M1 bar using only bars at or before that checkpoint;
- `_add_m1_context()` records the current completed M1 candle, spread, volume,
  UTC time, broker-local time, and broad session flags;
- `_add_timeframe_context()` records return, trend direction, efficiency,
  moving-average distance, range position, range, realized movement, distance
  from high/low, spread, and volume for each selected timeframe;
- `_has_contiguous_window()` protects M5/M15/M30/H1/H4 features from hidden M1
  gaps. D1 intentionally uses the last 1,440 active M1 bars because XAUUSD
  has daily/weekend market breaks and cannot provide strict 1,440 wall-clock
  contiguous minutes.

This module does not load labels, train models, or call MT5.

### `src/trading_app/services/multitimeframe_context_dataset.py`

- `build_multitimeframe_context_dataset()` verifies the active settings,
  source request, source chunk manifests, symbol tick size, and broker research
  profile before building the context dataset;
- `_validate_source()` prevents mixing broker name, server, symbol, account
  type, timeframe, or history-offset settings;
- `_consistent_specification()` rejects M1 chunks with changed point/tick size;
- `main()` exposes the PowerShell command and prints row/quality/feature counts.

The real usable artifact is
`data/features/xauusd/multitimeframe_context/`
`icmarkets-xauusd-standard-mtf-context-20260711-02`.

### `src/trading_app/data_storage/features.py`

`write_feature_dataset()` now accepts an optional `source` argument. Existing
M1 feature builders keep the default `xauusd_m1_checkpoint_features`; the new
multi-timeframe builder records `xauusd_multitimeframe_context` in the
manifest. The writer remains immutable, gzip-compressed, and hash-verified.

### `tests/test_multitimeframe_context_dataset.py`

Proves the multi-timeframe rows are past-only, D1 is degraded until enough
active M1 bars exist, D1 becomes usable once that active window exists, the
service writes immutable compressed output, and HOLDOUT/training/orders remain
false.

## Local generated-data cleanup note

The raw Exness M1 archive remains available. Three reproducible derived Exness
directories were removed on 4 July 2026 to recover about 1.1 GB after E: reached
6 MB free: `exness-xauusdm-m1-features-full-01`,
`exness-xauusdm-path-labels-full-01`, and
`exness-xauusdm-model-ready-full-01`. They are not source code and can be
recreated from the retained raw archive.

### `src/trading_app/services/mt5_bar_history.py`

The existing collector was reused to create
`icmarkets-xauusd-standard-m1-full-01`; its earlier pricing-type enhancement
ensures this 34-month source cannot be silently confused with Raw Spread data.

### `src/trading_app/research/multitimeframe_regimes.py`

- `classify_regimes()` assigns predeclared M15/M30/H1/H4/D1 alignment,
  calibration-derived volatility/spread tertiles, and session;
- `RegimeStats` keeps executable net-tick references separate from the
  hindsight-only opportunity ceiling;
- `summarize_regime_rows()` builds period/horizon/regime cells;
- `quantile_pair()` calculates thresholds from calibration only.

### `src/trading_app/services/multitimeframe_regime_audit.py`

- `run_multitimeframe_regime_audit()` verifies hashes and source identity and
  writes the immutable report;
- `_calibration_values()` derives volatility/spread tertiles before TEST;
- `_joined_rows()` samples every 15 minutes, joins exact timestamps, rejects
  censored paths, and stops/purges before HOLDOUT;
- `main()` exposes the PowerShell command.

### `src/trading_app/data_storage/diagnostic_reports.py`

`write_diagnostic_report()` accepts the new
`xauusd_multitimeframe_regime_audit` source while retaining atomic writing,
hashes, and false HOLDOUT/training/order flags.

### `tests/test_multitimeframe_regime_audit.py`

Proves regime classification, chronological summaries, duplicate-ID safety,
and that a deliberately invalid HOLDOUT file remains unopened.

### `src/trading_app/research/multitimeframe_candidate_protocol.py`

- `MultiTimeframeCandidateConfig` contains the reviewed immutable constants;
- `build_multitimeframe_candidate_protocol()` verifies the regime report and
  all bound manifests before freezing the candidate, risk formula, costs, and
  gate;
- `validate_multitimeframe_candidate_protocol()` rejects unsafe edits;
- `protocol_sha256()` hashes the complete rule payload.

### `src/trading_app/data_storage/multitimeframe_candidate_protocols.py`

- `write_multitimeframe_candidate_protocol()` writes the protocol atomically
  and refuses duplicate IDs;
- `load_multitimeframe_candidate_protocol()` verifies file and payload hashes.

### `src/trading_app/services/lock_multitimeframe_candidate_protocol.py`

`main()` locks the real protocol from a verified regime audit without reading
HOLDOUT outcomes, training, or enabling execution.

### `tests/test_multitimeframe_candidate_protocol.py`

Verifies the LONG-only rule, alignment, risk/exit constraints, one-time gate,
tamper detection, unsafe configuration rejection, and immutable CLI behavior.

### `src/trading_app/research/multitimeframe_candidate_evaluator.py`

- `CandidatePositionResult` is one auditable hypothetical position;
- `evaluate_candidate_ticks()` applies eligibility and sequential non-overlap;
- `_replay_one()` applies delayed ask entry, dynamic stop, bid exit,
  gap-through-stop, quote-gap censoring, maximum hold, and stressed costs;
- `build_evaluation_report()` calculates expectancy, profit factor, drawdown,
  bootstrap uncertainty, month/subtype stability, and frozen gate checks.

This module has no MT5 gateway import and no order method.

### `src/trading_app/data_storage/multitimeframe_candidate_evaluations.py`

`write_candidate_evaluation()` atomically writes request, report, and position
rows. It currently accepts only `SYNTHETIC_TEST` input and records false
HOLDOUT/prospective/training/order flags.

### `tests/test_multitimeframe_candidate_evaluator.py`

Uses fake ticks to verify latency, actual spread rejection, ask/bid accounting,
stop gaps, unsafe-gap censoring, 240-minute close, ignored overlaps, complete
gate metrics, and immutable synthetic-only storage.

### `src/trading_app/services/multitimeframe_candidate_readiness.py`

- `run_candidate_readiness()` verifies the protocol and source hashes;
- `_candidate_windows()` reads context features only and counts conservative
  non-overlapping eligibility;
- `_scan_tick_coverage()` streams verified tick timestamps and measures entry,
  end, and frozen-threshold gap coverage without outcomes;
- `_verified_tick_request()` validates tick request content;
- `_validate_identity()` blocks broker/symbol/pricing mixing;
- `main()` exposes the readiness command.

### `src/trading_app/data_storage/multitimeframe_candidate_readiness.py`

`write_candidate_readiness()` atomically writes the no-outcome report and
requires false outcome/HOLDOUT/prospective/training/order flags.

### `tests/test_multitimeframe_candidate_readiness.py`

Proves a corrupt HOLDOUT file is never opened, tampered ticks fail hash
verification, and valid fake metadata produces a readiness report.

### Protocol revision note

`multitimeframe_candidate_protocol.py` now freezes a five-second quote-gap
threshold. `multitimeframe_candidate_evaluator.py` rejects a runtime threshold
that differs. Real protocol `...long240-02` supersedes `...long240-01`.

### `src/trading_app/services/multitimeframe_quote_gap_audit.py`

- `run_quote_gap_audit()` verifies the frozen protocol, context/split sources,
  broker identity, tick request, and every tick chunk before writing a report;
- `_scan_gap_events()` reads only `event_time`, measures candidate-window gaps
  at 5/10/30/60/300 seconds, and summarizes subtype/session coverage;
- `classify_gap()` distinguishes intraday quiet periods, ICMarkets local daily
  rollover, weekends, and unexplained outages;
- `main()` exposes the PowerShell command and fails safely on bad or duplicate
  input.

The module does not import an order gateway and does not calculate price paths,
P&L, labels, or model predictions.

### `src/trading_app/data_storage/multitimeframe_gap_feasibility.py`

`write_gap_feasibility()` atomically writes immutable request, report, and
manifest files. The current writer requires false price-use, outcome, HOLDOUT,
training, and order flags and rejects an existing audit ID. Operational result
dictionaries are read from `report.json`. The existing real `...gaps-20260712-01`
artifact contains no explicit provenance keys in either report or manifest, so
inspection code must treat those keys as unavailable instead of indexing them.

### `tests/test_multitimeframe_quote_gap_audit.py`

Uses synthetic timestamp streams to verify operational gap classification,
diagnostic-threshold safety counts, missing coverage, immutable storage, and
the prohibition on price/outcome access.

### Readiness session extension

`CoverageWindow` in
`src/trading_app/services/multitimeframe_candidate_readiness.py` now includes a
UTC `session`. `_utc_session()` assigns ASIA, LONDON, LONDON/NEW_YORK overlap,
NEW_YORK, or OTHER so the quote-gap report can reveal session concentration.

### Execution-aware protocol extension

`src/trading_app/research/multitimeframe_candidate_protocol.py` adds
`supersede_with_execution_aware_gap_policy()` to bind the verified gap report
to a schema-2 successor and `_validate_execution_aware_gap_policy()` to prevent
changes to entry freshness, in-position uncertainty, stop priority, closure
handling, or the 100-position gate.

### `src/trading_app/services/lock_multitimeframe_gap_policy.py`

- `lock_gap_policy()` verifies the base protocol, gap report hash and identity,
  rejects outcome-like fields, and writes one immutable successor;
- `_verified_report()` supports the legacy/current manifest record names and
  verifies content hashes;
- `main()` exposes protocol locking only—no evaluation or order action.

### Evaluator gap-policy extension

`src/trading_app/research/multitimeframe_candidate_evaluator.py` supports the
legacy threshold and `EXECUTION_AWARE_V1`. `_replay_one()` checks direct entry
quote age, executes recorded gap-through stops at the first bid, censors hidden
paths, and distinguishes scheduled closures. `_is_scheduled_closure_gap()`
recognizes ICMarkets rollover and weekend gaps.

`tests/test_multitimeframe_candidate_protocol.py` verifies schema-2 locking,
legacy evidence, tampering and the unchanged gate.
`tests/test_multitimeframe_candidate_evaluator.py` verifies stale entries,
uncertain gaps, adverse gap-through stops, and rollover classification.

### Schema-2 readiness extension

`src/trading_app/services/multitimeframe_candidate_readiness.py` now:

- reads legacy blanket or schema-2 execution-aware gap settings;
- `_scan_tick_coverage()` separates five-second entry freshness from the
  30-second in-position limit;
- classifies blocked windows as scheduled closure or untrusted feed/path gap;
- reports safe windows by alignment subtype and UTC session;
- records `price_values_used=False` while reading only tick timestamps.

`src/trading_app/data_storage/multitimeframe_candidate_readiness.py` now
requires and manifests the false price-use flag for new readiness artifacts.

`tests/test_multitimeframe_candidate_readiness.py` adds schema-2 fake datasets
showing that a 30-second interval remains safe, a 31-second non-closure interval
is blocked, the 100-position gate is unchanged, and no prices are used.

### `src/trading_app/services/prospective_multitimeframe_context.py`

- `build_prospective_multitimeframe_context()` verifies the two protocols,
  historical seed inventory, prospective request, and chunk hashes;
- `_aggregate_prospective_m1()` builds BID OHLC by completed UTC minute and uses
  the last spread rounded upward to broker points;
- `_load_seed_bars()` supplies 1,600 active M1 bars for D1 context;
- `_prospective_rows()` persists only on/after-boundary checkpoints.

### `src/trading_app/services/prospective_candidate_readiness.py`

- `run_prospective_candidate_readiness()` applies the frozen signal to new
  context, scans tick timestamps, and adds safe windows to the baseline;
- `_verified_artifact_report()` and `_verified_content_json()` verify hashes;
- `_validate_identity()` prevents broker/symbol/pricing mixing.

### `src/trading_app/data_storage/prospective_candidate_readiness.py`

`write_prospective_candidate_readiness()` writes immutable progress artifacts
and rejects future-outcome, P&L, training, or order use.

### `tests/test_prospective_multitimeframe_context.py`

Verifies BID M1 aggregation, conservative spread conversion, boundary filtering,
schema-2 identity, and immutable combined-readiness safety.

### `src/trading_app/services/prospective_readiness_manager.py`

- `build_readiness_manager_status()` verifies current prospective tick chunks,
  finds the context whose manifest-hash set exactly matches them, verifies the
  latest progress artifact, and reports whether refresh is required;
- `refresh_readiness()` derives one context ID and one progress ID from a safe
  refresh ID and resumes after a partial context-only completion;
- `_missing_completed_weekdays()` calculates collectable gaps without treating
  weekends as missing;
- `_verified_progress()` verifies immutable request/report hashes before status.

### `tests/test_prospective_readiness_manager.py`

Verifies weekday-gap calculation, derived context/progress IDs, orchestration,
and rejection of unsafe refresh IDs.

### `src/trading_app/research/shadow_candidate.py`

- `ShadowDecision` records intended action, rejection reasons, readiness and
  protocol gates, and delivery state;
- `decide_shadow()` evaluates the frozen quality/cadence/trend/spread rule and
  then independently blocks delivery below 100 or while protocol shadow mode is
  false.

### `src/trading_app/data_storage/shadow_decisions.py`

`write_shadow_selftest()` accepts synthetic context only, writes immutable
request/report/decision files, validates safe IDs, and requires false real
shadow, outcome, P&L, and order flags.

### `src/trading_app/services/shadow_candidate_selftest.py`

`run_shadow_selftest()` combines the real locked protocol and readiness count
with built-in fake contexts. There is no real-context argument, MT5 gateway, or
order method. `_synthetic_contexts()` covers eligible, wide-spread, and trend-
mismatch decisions.

### `tests/test_shadow_candidate_selftest.py`

Verifies readiness blocking at 69/100, NO_TRADE reason codes, protocol blocking
even at 100/100, immutable storage, and rejection of real context.

### Readiness-manager selection correction

`build_readiness_manager_status()` now searches all immutable contexts/reports
and selects a hash-matched current pair. It no longer assumes lexical filename
order identifies the report belonging to the newest matching context.

### `src/trading_app/research/shadow_position_state.py`

- `SyntheticQuote` is an explicit fake quote type; the lifecycle rejects other
  input roles and quote classes;
- `run_synthetic_position_lifecycle()` applies the locked latency, entry
  freshness, spread, entry price, H1 stop, stop-gap, quote-gap, and maximum-hold
  rules to fake quotes;
- `_append_event()` enforces legal state transitions and creates a SHA-256 link
  from each ledger event to the previous event;
- `verify_event_hash_chain()` detects editing or reordering.

This module calculates no real P&L and has no order method.

### `src/trading_app/data_storage/shadow_position_ledgers.py`

`write_shadow_position_selftest()` writes request, report, events, and manifest
once. It requires `SYNTHETIC_TICKS_ONLY` and false real-context, real-tick,
shadow, future-outcome, P&L, and order flags.

### `src/trading_app/services/shadow_position_selftest.py`

- `run_shadow_position_selftest()` loads the real locked protocol/readiness as
  metadata but runs only built-in fake context/quotes;
- `_synthetic_scenarios()` covers maximum hold, ordinary stop, gap-through
  stop, stale entry, wide spread, and an untrusted in-position gap;
- `_event_rows()` adds scenario identity to each persisted hash-chained event;
- `main()` exposes only the fake self-test CLI.

The in-memory synthetic gate override tests the allowed state path without
editing or promoting the real protocol.

### `tests/test_shadow_position_selftest.py`

Verifies every terminal state/reason, stop-before-gap priority, 30-second gap
censoring, legal state order, hash-chain tamper detection, synthetic-only input,
and immutable storage.

### Recovery extension in `src/trading_app/research/shadow_position_state.py`

`run_synthetic_position_lifecycle(..., preserve_open_at_end=True)` creates a
deliberate fake durable `OPEN` checkpoint for recovery tests only. Production-
style callers default to fail-closed end-of-data behavior.
`append_synthetic_terminal_event()` permits only `OPEN -> CLOSED/CENSORED` on
synthetic input and keeps the event hash chain valid.

### `src/trading_app/research/shadow_position_recovery.py`

- `recover_synthetic_position()` verifies and reconstructs a fake persisted
  ledger;
- `apply_recovery_transition()` applies one idempotency key once, returns
  `DUPLICATE_IGNORED` on replay, and `TERMINAL_STATE_IGNORED` after termination;
- `load_shadow_position_events()` deserializes decimal/time fields and verifies
  the complete hash chain.

### `src/trading_app/data_storage/shadow_position_recoveries.py`

`write_shadow_recovery_selftest()` atomically writes request, report, recovered
events, recovery actions, and a hash manifest. It rejects real context/ticks,
broker queries, real shadow, outcomes, P&L, and orders.

### `src/trading_app/services/shadow_position_recovery_selftest.py`

`run_shadow_recovery_selftest()` creates a fake OPEN checkpoint, serializes and
reloads it as a simulated restart, applies one fail-safe termination, replays
the same key, and submits a late event. `_context()` supplies only built-in fake
features. `main()` exposes this self-test only.

### `tests/test_shadow_position_recovery.py`

Tests open-state reconstruction, JSON round-trip, exact-once idempotency,
terminal-state protection, tamper rejection, synthetic-only input, and
immutable storage.

### `src/trading_app/research/two_sided_decision.py`

- `SideForecast` is the typed output expected independently from future LONG
  and SHORT models;
- `ArbitrationConfig` carries configurable utility, probability, direction-
  margin, and evidence gates; current self-test values are synthetic only;
- `score_side()` subtracts costs and uncertainty from one side without reading
  the opposite side;
- `arbitrate_two_sided()` combines exactly one LONG and one SHORT score into
  `LONG`, `SHORT`, or auditable `NO_TRADE`;
- `TwoSidedDecision.json()` serializes both side scores and the final reason.

The module has no timeframe-alignment requirement, model fitting, market-data
loader, P&L evaluation, broker gateway, or order authority.

### `src/trading_app/data_storage/two_sided_decisions.py`

`write_two_sided_decision_selftest()` writes immutable request/report/decision
files and requires synthetic forecasts with false development/prospective
outcome, training, P&L, shadow, and order flags.

### `src/trading_app/services/two_sided_decision_selftest.py`

- `run_two_sided_selftest()` runs seven fake LONG/SHORT forecast pairs;
- `_scenarios()` covers clear LONG, clear SHORT, costs, conflict, quality, no
  edge, and insufficient evidence;
- `_forecast()` constructs typed fake side forecasts;
- `main()` exposes the synthetic CLI only.

### `tests/test_two_sided_decision.py`

Verifies independent net utility, clear LONG/SHORT selection, all principal
NO_TRADE gates, absence of mandatory trend alignment, invalid input rejection,
and immutable synthetic-only persistence.

### `src/trading_app/research/two_sided_forecast_labels.py`

- `ForecastLabelConfig` freezes tick size, slippage, commission, horizons, and
  protective-stop range multipliers;
- `WalkForwardFold` carries chronological train/validation boundaries;
- `build_two_sided_forecast_row()` joins one past-only multi-timeframe context
  checkpoint to a complete future executable quote path;
- `_side_labels()` measures LONG and SHORT independently at 15/60/240 minutes,
  including horizon-close net, MFE/MAE, and protective-stop touches;
- `_fold_roles()` purges labels that cross chronological fold boundaries.

The module chooses no direction, trains no model, calculates no portfolio P&L,
and has no broker/order interface.

### `src/trading_app/data_storage/two_sided_forecast_datasets.py`

`write_two_sided_forecast_dataset()` writes compressed rows plus request,
quality report, and hash manifest atomically. It refuses overwrite and requires
false holdout, prospective-outcome, training, P&L, and order flags.

### `src/trading_app/services/two_sided_forecast_dataset.py`

- `build_two_sided_forecast_dataset()` verifies the locked protocol, context,
  and tick sources, loads only pre-HOLDOUT data, builds both side targets, and
  writes the immutable dataset;
- `_verified_context()` validates request and feature hashes;
- `_validate_settings()` and `_validate_context()` enforce the ICMarkets
  Standard demo identity and source provenance;
- `_load_context_rows()` selects five-minute development checkpoints;
- `_walk_forward_folds()` imports the locked chronological fold boundaries;
- `main()` provides the read-only dataset-build CLI.

### `tests/test_two_sided_forecast_dataset.py`

Tests rising and falling paths, independent SHORT behavior despite conflicting
timeframe directions, after-cost calculations, missing-path censorship,
protective-stop targets, fold-boundary purging, compressed storage, safety
flags, and immutable IDs.

### `src/trading_app/research/two_sided_linear.py`

- `ForecastMatrix` holds chronological features, LONG/SHORT realized label
  utility, costs, and months;
- `SideLinearModel` stores standardized Ridge expected-net coefficients and
  logistic positive-after-cost probability coefficients;
- `train_side_linear_model()` fits one direction without reading the opposite
  side's target;
- `predict_two_sided()` creates the two independent forecasts;
- `TwoSidedPolicy` carries expected-net, probability, direction-margin,
  uncertainty, and evidence gates;
- `evaluate_two_sided_policy()` applies the gates, combines directions, and
  reports coverage, utility, positive fraction, cost stress, month stability,
  prediction error, and overlapping-label drawdown;
- `constant_references()` reports NO_TRADE, always LONG, always SHORT, and an
  explicitly non-tradable hindsight upper bound.

### `src/trading_app/data_storage/two_sided_linear_artifacts.py`

`write_two_sided_linear_artifact()` atomically saves model arrays, request,
report, and hashes. It requires development outcomes/training to be declared
open/true while prospective outcomes, holdout, P&L, and orders remain false.

### `src/trading_app/services/two_sided_linear_baseline.py`

- `run_two_sided_linear_baseline()` verifies the forecast dataset and context,
  trains independent models for three horizons and two chronological folds,
  selects only on fold 1, confirms without reselection on fold 2, compares
  constants, and writes the immutable result;
- `_load_matrices()` preserves chronology and fold-specific horizon purging;
- `_selection_key()` chooses among the predeclared May attempts only;
- `_validate_dataset()` verifies hashes and closed prospective/order flags;
- `main()` exposes the offline training CLI.

### `tests/test_two_sided_linear_baseline.py`

Tests independent opposite-side learning, invalid policy gates, deterministic
NO_TRADE conflict handling, May-only selection, later confirmation without
reselection, immutable storage, and closed prospective/P&L/order flags.

### `src/trading_app/research/two_sided_boosted.py`

- `BoostedConfig` freezes one deliberately bounded histogram-gradient-boosting
  configuration and prevents an unplanned model-complexity search;
- `BoostedSideModel` carries one side's regressor, probability classifier,
  TRAIN residual error, and evidence count;
- `train_boosted_side_model()` fits expected after-cost net ticks and
  positive-utility probability using only supplied chronological TRAIN rows;
- `predict_two_sided_boosted()` forecasts LONG and SHORT independently for the
  existing deterministic arbitration contract.

### `src/trading_app/data_storage/two_sided_boosted_artifacts.py`

`write_two_sided_boosted_artifact()` atomically writes request, report, trusted
local `models.joblib`, and hashes. It refuses overwrite and requires development
training to be declared while holdout/prospective outcomes, P&L, and orders are
false. Joblib output must never be loaded from an untrusted external source.

### `src/trading_app/services/two_sided_boosted_baseline.py`

- `run_two_sided_boosted_baseline()` verifies the forecast dataset and the
  exact linear comparison artifact, trains one fixed nonlinear configuration,
  performs May-only policy selection, confirms once on June/early July, and
  records constant/linear/month/cost/direction gates;
- `_validate_linear_reference()` verifies all linear artifact hashes, safety
  flags, and that both experiments used the same dataset;
- `main()` exposes the offline development-only CLI and prints a concise result.

### `tests/test_two_sided_boosted_baseline.py`

Tests nonlinear side-specific learning, invalid complexity, May-selection and
later confirmation chronology, absence of hyperparameter search, comparison
provenance, immutable IDs, and closed prospective/P&L/order flags.

### `src/trading_app/research/two_sided_stability.py`

- `StabilityAuditConfig` freezes reference month, bin counts, sample minimums,
  PSI boundaries, and the diagnostic sign-flip threshold;
- `audit_two_sided_stability()` compares feature distributions and frozen-bin
  feature/outcome relationships without fitting a model;
- `_distribution_comparison()` calculates PSI, normalized median change, and
  out-of-reference-range rates;
- `_relationship_profile()` measures high-bin minus low-bin outcome effects;
- `_compare_relationships()` reports sign reversal and bin-mean correlation;
- `_outcome_summary()` reports monthly constant LONG/SHORT/NO_TRADE references.

### `src/trading_app/data_storage/two_sided_stability_artifacts.py`

`write_two_sided_stability_artifact()` writes immutable request, report, and
hash records. It requires development outcomes to be declared open for the
diagnostic while model training, feature selection, candidate selection,
prospective outcomes, P&L, and orders remain false.

### `src/trading_app/services/two_sided_stability_audit.py`

- `run_two_sided_stability_audit()` binds the exact forecast dataset and both
  rejected model artifacts, loads development rows, runs the audit, and saves
  the result;
- `_load_development_rows()` enforces unique chronology and refuses rows at or
  beyond the declared development/prospective boundaries;
- `_validate_failed_model_reference()` verifies hashes, dataset identity,
  safety flags, and `PROMOTION_NOT_ALLOWED` status;
- `main()` exposes the offline diagnostic CLI and prints concise evidence.

### `tests/test_two_sided_stability_audit.py`

Tests predeclared threshold validation, known feature-distribution shift,
known LONG/SHORT relationship reversal, development-only service behavior,
immutable output, and false training/selection/prospective/P&L/order flags.

### `src/trading_app/research/two_sided_target_formulation.py`

- `TargetSeries` carries each side/horizon's close, best exit, MFE, MAE, costs,
  past-only volatility scale, and protective-stop paths;
- `TargetAuditConfig` freezes complete/partial months and diagnostic boundaries;
- `audit_target_formulations()` compares raw, normalized, path, and stop
  behavior without training or selecting a target;
- `_month_metrics()` reports opportunity giveback, best-exit capture, MFE/MAE,
  and later-positive paths after stop-distance touches;
- `_stability_metrics()` compares month-effect dispersion before and after
  past-only volatility normalization;
- `_interpret()` records a diagnostic next action without approving a target.

### `src/trading_app/data_storage/two_sided_target_audit_artifacts.py`

`write_two_sided_target_audit_artifact()` atomically stores request, report,
and hashes. It refuses overwrite and enforces false model training, feature or
target selection, target approval, candidate selection, prospective outcomes,
P&L, and orders.

### `src/trading_app/services/two_sided_target_formulation_audit.py`

- `run_two_sided_target_formulation_audit()` verifies the forecast dataset and
  preceding instability artifact, loads target paths, audits them, and writes
  immutable evidence;
- `_load_target_rows()` enforces chronology/development boundaries and uses
  completed M15/H1/H4 ranges for 15/60/240-minute normalization respectively;
- `_validate_stability_reference()` verifies hashes, dataset identity, closed
  unsafe flags, and the required instability diagnosis;
- `main()` provides the offline diagnostic CLI.

### `tests/test_two_sided_target_formulation_audit.py`

Tests known scale normalization, fixed-close opportunity giveback, invalid
month declarations, service provenance, immutability, and false training,
target-selection/approval, prospective, P&L, and order flags.

### `src/trading_app/research/two_sided_dynamic_targets.py`

- `Side`, `PathEndReason`, and `ProbeOrder` type direction, path censorship,
  and favorable/adverse event ordering;
- `ExecutableQuote` validates synthetic bid/ask snapshots;
- `DynamicTargetConfig` carries synthetic probe settings and marks no trading
  approval;
- `build_dynamic_target_contract()` calculates independent after-cost entry
  opportunity plus repeated continuation labels and censors at the hard stop;
- `_continuation_targets()` reports immediate close, remaining path potential,
  event timing, stop headroom, and no preselected action;
- `_validate_path()` requires every chronological minute and rejects malformed
  paths; executable LONG uses ask entry/bid exit and SHORT uses bid entry/ask exit.

### `src/trading_app/data_storage/dynamic_target_contracts.py`

`write_dynamic_target_contract_artifact()` atomically writes contract,
synthetic scenarios, report, manifest, and hashes. It requires synthetic-only
input and false real-data, development/holdout/prospective, training, target
selection/approval, P&L, and order flags.

### `src/trading_app/services/dynamic_target_contract_selftest.py`

- `run_dynamic_target_contract_selftest()` creates four built-in paths, builds
  labels, verifies action abstention and hard-stop recovery censorship, and
  locks the contract artifact;
- `_rise_then_reverse()`, `_fall_continues()`, `_stop_then_recover()`, and
  `_flat()` provide deterministic synthetic cases;
- `main()` exposes the synthetic-only CLI.

### `tests/test_dynamic_target_contract.py`

Tests positive MFE with negative fixed close, independent SHORT opportunity,
hard-stop censor invariance to later recovery/crash, complete chronology,
crossed quote rejection, unset continuation actions, immutable persistence,
and strict non-trading flags.

## Version-two real dynamic target dataset files (16 July 2026)

### `src/trading_app/research/dynamic_target_labels.py`

- `RiskBoundaryProbe` declares a named hard-risk measurement without approving
  it for trading;
- `DevelopmentTargetConfig` freezes costs, 240-minute path length, five-minute
  continuation cadence, and the 1.5x/2.0x probes;
- `build_dynamic_target_records()` produces independent LONG/SHORT entry rows
  and continuation rows linked to past-only feature checkpoints;
- `_side_targets()` calculates executable MFE/MAE, normalized values, event
  timing/order, hard-stop censor state, and the non-mandatory fixed close;
- `_continuation_targets()` measures current executable close value and the
  remaining path without writing a recommended action or best exit minute;
- `_fold_roles()` conservatively excludes any full 240-minute label window that
  crosses a train/validation boundary.

### `src/trading_app/data_storage/dynamic_target_datasets.py`

- `write_dynamic_target_dataset()` writes immutable `feature_rows.jsonl.gz`,
  `entry_targets.jsonl.gz`, `continuation_targets.jsonl.gz`, request, quality,
  and manifest files;
- `_write_rows()` streams large tables, validates order, and records hashes,
  row counts, sizes, and time coverage;
- `_validate_nontrading_row()` rejects hindsight continuation actions and
  order-shaped persistence.

### `src/trading_app/services/dynamic_target_development_dataset.py`

- `build_dynamic_target_development_dataset()` is the offline CLI/service that
  binds the synthetic contract to verified ICMarkets Standard development
  ticks and past-only multi-timeframe context;
- `_verified_contract()` verifies contract hashes and safety guards;
- `_verified_context()` and `_validate_context()` verify the context source and
  support the older safe manifest whose hash-bound request carries the flags;
- `_load_context_rows()` selects uniquely chronological five-minute context;
- `main()` prints table counts and explicit non-trading flags.

### `tests/test_dynamic_target_development_dataset.py`

- Tests independent sides/probes, repeated continuation, recovery censorship,
  missing-minute failure, fold purge, legacy manifest safety, immutable storage,
  and unset action fields.

### Generated artifact

`data/features/xauusd/dynamic_targets_v2/`
`icmarkets-xauusd-dynamic-targets-v2-development-20260716-01` contains 14,130
feature rows, 43,456 entry rows, and 481,294 continuation rows. It is generated
data and remains outside Git.

## Dynamic-target quality audit files (16 July 2026)

### `src/trading_app/research/dynamic_target_quality.py`

- `DynamicTargetQualityConfig` freezes stop-rate, overall/group missing-path,
  microstructure coverage, and same-minute ambiguity gates before inspection;
- `audit_dynamic_target_quality()` coordinates integrity, distribution,
  missing-path, coverage, and diagnostic-gate calculations;
- `_audit_entries()` verifies unique IDs, complete LONG/SHORT probe combinations,
  feature references, folds, and entry target distributions;
- `_audit_continuations()` verifies every continuation-entry-feature join,
  five-minute chronology, folds, and absence of hindsight actions;
- `_missing_path_report()` compares all quality-OK feature checkpoints with
  complete 240-minute target checkpoints by month and session;
- `_coverage()` calculates exact point-in-time microstructure coverage;
- `_finalize_entry_groups()` and `_finalize_continuation_groups()` produce the
  side/probe/month/session summaries and stop-time concentration.

### `src/trading_app/data_storage/dynamic_target_quality_artifacts.py`

- `write_dynamic_target_quality_artifact()` atomically writes immutable request,
  report, manifest, hashes, and strict no-training/no-selection/no-order flags.

### `src/trading_app/services/dynamic_target_quality_audit.py`

- `run_dynamic_target_quality_audit()` verifies and binds the dynamic-target and
  tick-microstructure artifacts, runs the streaming audit, checks manifest row
  counts, and writes the report;
- `_verified_dynamic_dataset()` verifies every table and provenance hash;
- `_verified_microstructure()` verifies feature/report/request hashes and that
  no barrier, lifecycle, holdout, model, or order source was opened;
- `_load_microstructure_quality()` enforces uniquely chronological,
  checkpoint-exclusive point-in-time rows;
- `main()` prints the status, integrity, coverage, gates, and safety state.

### `tests/test_dynamic_target_quality_audit.py`

- Tests narrow-probe detection, missing-path and microstructure calculations,
  hindsight-action rejection, complete side/probe grids, strict safety, and
  immutable audit IDs.

### Generated audit

`data/research/xauusd/dynamic_target_quality/`
`icmarkets-xauusd-dynamic-target-quality-20260716-02` is controlling. Generated
`-01` is preserved but superseded by the group-level missing-path correction.
## Duration-aware dynamic targets v3 files (17 July 2026)

- `src/trading_app/data_storage/duration_aware_target_protocols.py`
  - `write_duration_aware_target_protocol()` atomically writes the immutable
    four-probe protocol and strict non-trading provenance flags.
  - `load_duration_aware_target_protocol()` verifies the file hash, internal
    protocol hash, exact frozen grid, eligibility rule, and safety flags.
- `src/trading_app/services/lock_duration_aware_target_protocol.py`
  - `lock_duration_aware_target_protocol()` verifies the controlling v2 quality
    audit and base multi-fidelity protocol, then freezes the semantic H1/H4
    duration grid before any v3 target outcomes are built.
- `src/trading_app/research/dynamic_target_labels.py`
  - `RiskBoundaryProbe` now carries its own past-only risk-scale field and
    maximum horizon.
  - `build_dynamic_target_records()` builds each LONG/SHORT probe using its own
    H1/60-minute or H4/240-minute scale and purges folds by that probe's horizon.
  - `icmarkets_same_trading_date_eligible()` rejects a declared path that
    reaches broker-local midnight without reading future prices or quotes.
- `src/trading_app/services/dynamic_target_development_dataset.py`
  - `build_dynamic_target_development_dataset()` optionally consumes the v3
    protocol, skips scheduled-closure-crossing entries, records eligibility on
    feature snapshots, and emits all four variants without selection.
  - `_target_config()` converts the hash-bound protocol grid into runtime label
    configuration; `_validate_duration_protocol()` prevents source mismatch.
- `src/trading_app/data_storage/dynamic_target_datasets.py`
  - `write_dynamic_target_dataset()` now records an explicit v2/v3 dataset
    source and schema while preserving immutable compressed tables and guards.
- `src/trading_app/research/dynamic_target_quality.py`
  - `audit_dynamic_target_quality()` now requires every side/probe to pass and
    measures missing paths only among deterministically entry-eligible rows.
  - `_audit_continuations()` validates each row against its probe-specific
    maximum horizon.
- `src/trading_app/services/dynamic_target_quality_audit.py`
  - `_verified_dynamic_dataset()` accepts and hash-verifies both v2 and v3
    dynamic-target datasets.
- `tests/test_duration_aware_targets.py`
  - fake-data tests cover scale/horizon separation, rollover eligibility,
    eligible-only missing-path accounting, protocol hashes, and immutability.
## Dynamic model-ready dataset files (17 July 2026)

- `src/trading_app/research/dynamic_model_rows.py`
  - `build_model_feature_snapshot()` joins context and microstructure available
    strictly before/at the checkpoint.
  - `build_entry_model_example()` separates known entry geometry from future
    path measurements and creates a non-trading path class.
  - `build_continuation_model_example()` separates observable open-position
    state from remaining future path measurements and rejects hindsight actions.
- `src/trading_app/data_storage/dynamic_model_contracts.py`
  - `write_dynamic_model_contract()` and `load_dynamic_model_contract()` enforce
    immutable hashes, all-variant retention, separate sides/tasks, and strict
    non-training/non-order flags.
- `src/trading_app/services/lock_dynamic_model_contract.py`
  - `lock_dynamic_model_contract()` verifies the successful v3 quality audit,
    exact target/microstructure artifacts, feature lists, and task definitions
    before any baseline is trained.
- `src/trading_app/data_storage/dynamic_model_datasets.py`
  - `write_dynamic_model_dataset()` writes normalized feature, entry, and
    continuation tables with deterministic gzip, hashes, provenance, and flags.
  - Features are stored once per checkpoint to avoid duplicating 146 values in
    every one of 2.39 million continuation examples.
- `src/trading_app/services/dynamic_model_dataset.py`
  - `build_dynamic_model_dataset()` verifies contract/source hashes, indexes
    quality-OK microstructure, streams all three normalized tables, and records
    side/probe/class/fold counts without fitting a model.
  - `_load_microstructure()` enforces unique chronology and the strict
    checkpoint-exclusive rule.
- `tests/test_dynamic_model_dataset.py`
  - Tests input/target separation, action rejection, immutable normalized
    storage, frozen contract hashes, all-variant retention, and safety flags.

## Dynamic baseline protocol files (17 July 2026)

### `src/trading_app/research/dynamic_baseline_protocol.py`

- `build_dynamic_baseline_protocol()` defines four side/horizon entry-path
  groups, eight side/probe hard-stop groups, eight side/probe continuation
  groups, TRAIN-only preprocessing, weights, validation metrics, rejection
  gates, and the one-branch TEST eligibility rule.
- `validate_dynamic_baseline_protocol()` rejects altered hashes, incomplete
  inventories, threshold search, unsafe chronology, multiple TEST branches, or
  any training/trading safety flag.

### `src/trading_app/data_storage/dynamic_baseline_protocols.py`

- `write_dynamic_baseline_protocol()` validates and atomically stores the
  immutable protocol and hash-bound manifest.
- `load_dynamic_baseline_protocol()` verifies hashes plus sealed
  TEST/HOLDOUT/prospective/training/order invariants.

### `src/trading_app/services/lock_dynamic_baseline_protocol.py`

- `lock_dynamic_baseline_protocol()` verifies the model-ready request, report,
  manifest, compressed-table hashes/counts, passed source status, features,
  probes, and safety flags before writing the protocol.
- `main()` exposes the offline command and prints model counts and safety state.

### `tests/test_dynamic_baseline_protocol.py`

- Tests task separation, duplicate path-target handling, per-entry continuation
  weighting, chronology/sealing, tamper rejection, source hash verification,
  immutable IDs, and protocol round-trip loading.

### Generated protocol

`data/research_protocols/xauusd/dynamic_models/`
`icmarkets-xauusd-dynamic-baseline-v1-20260717-01` is generated research state
outside Git. It defines an experiment; it contains no fitted model.

## Incomplete dynamic baseline runner files (17 July 2026)

- `src/trading_app/research/dynamic_baseline_training.py` currently contains
  the group fitting, weighting, metric, calibration, and gate machinery.
- `src/trading_app/data_storage/dynamic_baseline_artifacts.py` currently
  contains atomic fitted-model/report persistence.
- `src/trading_app/services/dynamic_baseline_research.py` currently contains
  dataset verification, feature joins, continuation partitioning, 20-group
  orchestration, and validation-only branch assessment.
- `tests/test_dynamic_baseline_research.py` fake-tests the fitting machinery and
  all-group orchestration.

These files compile and their fake tests pass, but the first real-data run was
interrupted before artifact creation. Treat this runner as incomplete pending a
fresh code audit and successful full real run; do not infer a model result.

## Completed dynamic baseline runner and artifact (17 July 2026)

This section supersedes the incomplete warning above.

- `src/trading_app/research/dynamic_baseline_training.py`
  - `ModelGroupRows` holds one numeric side/task group and its chronological
    roles without future-target features.
  - `fit_and_score_group()` performs TRAIN-only scaling/weighting, fits both
    frozen regularization values, scores both VALIDATION folds, records
    convergence, metrics, references, and every pass/fail check.
  - `_training_weights()` gives each continuation entry total base weight one
    before bounded class reweighting.
  - `_multiclass_metrics()` and `_hard_stop_metrics()` calculate discrimination,
    probability error, calibration, and favourable-lift diagnostics.
  - `branch_score()` implements the frozen coherent-branch ranking only after
    all three required groups pass.
- `src/trading_app/data_storage/dynamic_baseline_artifacts.py`
  - `write_dynamic_baseline_artifact()` atomically stores request, report, all
    fitted coefficients/scalers, hashes, and explicit sealed/trading flags.
- `src/trading_app/services/dynamic_baseline_research.py`
  - `run_dynamic_baseline_research()` verifies every source hash, loads shared
    past-only features, deduplicates path variants, partitions 2.39 million
    continuation rows, fits 20 groups, assesses coherent branches, and writes
    the immutable result.
  - `_load_entry_groups()` creates four path and eight stop-risk groups while
    rejecting disagreeing duplicate path labels.
  - `_partition_continuations()` and `_load_continuation_group()` bound memory
    by processing one of eight continuation groups at a time.
  - `main()` now flushes start/done progress for every C/fold fit.
- `tests/test_dynamic_baseline_research.py`
  - Tests learnable multiclass fitting plus complete 20-group fake orchestration,
    immutable IDs, saved model arrays, and sealed future/order state.

Generated artifact
`data/models/xauusd/dynamic_baseline/`
`icmarkets-xauusd-dynamic-baseline-research-v1-20260717-01` contains the real
rejected development result and fitted diagnostic coefficients. It is outside
Git and is not a trading model.

## Calibrated forecast-first path files (17 July 2026)

### `src/trading_app/research/calibrated_path_forecast_protocol.py`

- `build_calibrated_path_forecast_protocol()` freezes full-path LONG/SHORT
  endpoint, meaningful-opportunity, MFE, MAE, chronology, calibration,
  weighting, model complexity, metrics, and rejection gates before fitting.
- `validate_calibrated_path_forecast_protocol()` rejects target geometry chosen
  before forecasting, altered hashes, validation leakage, unsafe model
  selection, opened later evidence, P&L, shadow, or order state.

### `src/trading_app/data_storage/calibrated_path_forecast_protocols.py`

- `write_calibrated_path_forecast_protocol()` atomically stores the immutable
  protocol and hash-bound manifest.
- `load_calibrated_path_forecast_protocol()` verifies protocol and manifest
  hashes plus every sealed research/trading invariant before use.

### `src/trading_app/services/lock_calibrated_path_forecast_protocol.py`

- `lock_calibrated_path_forecast_protocol()` verifies the full executable-path
  dataset, context provenance, all hashes, quality status, row count and safety
  flags before creating the pre-training lock.
- `main()` exposes the offline protocol-lock command and prints target counts
  and safety state.

### `src/trading_app/research/calibrated_path_forecast.py`

- `CalibratedBinaryModel` keeps one fixed histogram-gradient ranker and its
  later-TRAIN Platt sigmoid calibrator together.
- `fit_calibrated_binary_candidates()` fits unweighted and bounded-balanced
  rankers on early TRAIN, calibrates both on later TRAIN, selects weighting only
  by later-TRAIN Brier, and scores untouched VALIDATION.
- `CalibratedRegressionModel` stores one path-magnitude regressor, later-TRAIN
  median bias correction, and calibrated 80th-percentile residual uncertainty.
- `fit_calibrated_regression()` fits early TRAIN and evaluates normalized
  endpoint/MFE/MAE magnitude against a TRAIN-median reference.
- `_binary_metrics()` and `_regression_metrics()` calculate ranking, proper
  scoring, calibration, magnitude error, reference ratios and uncertainty
  coverage; their gate helpers produce explicit pass/fail reasons.

### `src/trading_app/data_storage/calibrated_path_forecast_artifacts.py`

- `write_calibrated_path_forecast_artifact()` atomically writes request,
  report, trusted local joblib models, hashes and explicit closed
  TEST/holdout/prospective/trade/P&L/order flags.

### `src/trading_app/services/calibrated_path_forecast_research.py`

- `run_calibrated_path_forecast_research()` verifies the protocol/source,
  loads 86 point-in-time inputs from 10,867 full paths, performs nested
  chronology, fits six side/horizon packages, and writes the immutable result.
- `_load_forecast_data()` keeps future targets outside the feature matrix and
  derives endpoint, meaningful-path and normalized magnitude targets.
- `_nested_masks()` creates early-TRAIN fit, horizon-purged later-TRAIN
  calibration, and untouched outer VALIDATION masks.
- `main()` prints progress for every fold/side/horizon/target and the final
  eligibility result.

### `tests/test_calibrated_path_forecast.py`

- Tests protocol tamper/safety rejection, later-TRAIN probability calibration,
  validation-independent weighting selection, full synthetic orchestration,
  immutable artifacts, hash binding, and sealed trading/later evidence.

### Generated artifacts

- `data/research_protocols/xauusd/path_forecasts/`
  `icmarkets-xauusd-calibrated-path-forecast-v1-20260717-01` is the immutable
  pre-training design.
- `data/models/xauusd/calibrated_path_forecast/`
  `icmarkets-xauusd-calibrated-path-forecast-research-v1-20260717-01` is the
  real rejected development result. It is not a trading model.

## Paired forecast-first microstructure files (17 July 2026)

### `src/trading_app/services/calibrated_path_forecast_dataset.py`

- `build_calibrated_path_forecast_dataset()` verifies the full-path and
  tick-microstructure source hashes, requires the same frozen protocol and tick
  source, indexes only quality-`OK` microstructure rows, and joins by exact
  checkpoint.
- `_load_microstructure()` rejects duplicate chronology and rejects any row
  whose latest allowed tick time is not exactly the exclusive checkpoint.
- `_verified_forecast()` and `_verified_microstructure()` reject altered,
  unsafe, trained, or later-evidence-open source artifacts before joining.
- `main()` exposes the offline immutable dataset command and prints source,
  joined, skipped, and feature counts. Missing optional zero-count keys are
  printed safely as zero.

### `src/trading_app/data_storage/calibrated_path_forecast_datasets.py`

- `write_calibrated_path_forecast_dataset()` atomically writes deterministic
  compressed paired rows, request, quality report, feature inventories,
  hashes, row/time bounds, and closed research/execution flags.
- It refuses overwrite and validates identifiers, chronology, feature
  completeness, finite numeric values, and exact context/microstructure
  separation.

### `src/trading_app/research/calibrated_path_forecast_protocol.py`

- `build_calibrated_path_forecast_protocol()` now records the immutable
  `information_set` as either `CONTEXT_ONLY` or
  `CONTEXT_PLUS_MICROSTRUCTURE`.
- Validation defaults old v1 protocols to `CONTEXT_ONLY`, preserving their
  readability while rejecting unknown information-set labels.

### `src/trading_app/services/lock_calibrated_path_forecast_protocol.py`

- `lock_calibrated_path_forecast_protocol()` now accepts either the original
  full-path dataset or the paired v2 dataset.
- `SOURCE_CONTEXT` selects the paired dataset's original context inventory;
  `CONTEXT_PLUS_MICROSTRUCTURE` selects the complete combined inventory.
- Both protocols remain bound to the exact same paired row file, targets,
  folds, gates, and safety state.

### `src/trading_app/services/calibrated_path_forecast_research.py`

- `run_calibrated_path_forecast_research()` records the frozen
  `information_set` in both request and report so context and enriched
  artifacts cannot be confused.

### `tests/test_calibrated_path_forecast_dataset.py`

- Tests exact checkpoint joining, degraded-microstructure exclusion,
  checkpoint-exclusive chronology, unchanged future targets, immutable
  persistence, and same-row context/enriched protocol locking.

### Generated paired artifacts

- `data/features/xauusd/calibrated_path_forecast_v2/`
  `icmarkets-xauusd-calibrated-path-forecast-v2-paired-20260717-01` contains
  the 10,867-row paired development dataset.
- `data/research_protocols/xauusd/path_forecasts/`
  `icmarkets-xauusd-calibrated-path-v2-paired-context-20260717-01` and
  `icmarkets-xauusd-calibrated-path-v2-microstructure-20260717-01` are the two
  frozen same-row information-set protocols.
- `data/models/xauusd/calibrated_path_forecast/`
  `icmarkets-xauusd-calibrated-path-v2-paired-context-research-20260717-01`
  and
  `icmarkets-xauusd-calibrated-path-v2-microstructure-research-20260717-01`
  contain the rejected paired results. Generated data/model artifacts remain
  outside Git and are not approved trading models.

## Event-information feasibility files (17 July 2026)

### `src/trading_app/event_data/__init__.py`

Defines the package boundary for point-in-time economic-event schemas and
future source adapters.

### `src/trading_app/event_data/schemas.py`

- `FieldAvailability` separates reconstructable, partially reconstructable,
  prospective-only, and zero-paid-blocked fields.
- `EventSourceDefinition` records owner, event families, official URLs,
  transports, authentication, history, timestamp, revision, consensus, legal
  retention, and review-date capabilities.
- `EventFieldRequirement` binds every normalized field to sources, purpose, and
  a leakage rule.
- `xauusd_official_event_sources()` returns the initial BLS, BEA, Federal
  Reserve, Census, and FRED/ALFRED register.
- `xauusd_event_field_contract()` freezes the ten allowed/blocked normalized
  field rules. In particular, system arrival is prospective-only and
  consensus is blocked unless a lawful timestamped provider is added later.

### `src/trading_app/research/event_data_feasibility.py`

`build_event_data_feasibility_report()` validates source/field identities,
counts capabilities, defines source priority, and produces the
`ZERO_PAID_EVENT_COLLECTION_FEASIBLE_WITH_LIMITS` decision without downloading
events or opening outcomes.

### `src/trading_app/data_storage/event_data_feasibility.py`

- `write_event_data_feasibility()` atomically stores request/report/manifest,
  hashes, and seven false safety flags; IDs cannot be overwritten.
- `load_event_data_feasibility()` verifies both file hashes and every safety
  flag before returning the artifact.

### `src/trading_app/services/event_data_feasibility_audit.py`

- `run_event_data_feasibility_audit()` combines the reviewed source register,
  field contract, and optional existing FRED/ALFRED evidence.
- `_macro_evidence()` uses the existing hash-verifying macro loader, records
  series/availability provenance, and explicitly denies schedule, exact-arrival,
  and consensus capabilities to FRED level data.
- `main()` exposes the offline VS Code PowerShell command and prints each
  feasibility boundary and safety state.

### `tests/test_event_data_feasibility.py`

Tests field availability, HTTPS/free/official source validation, false
consensus claims, hash-verified vintage evidence, immutable IDs, tamper
detection, closed research/trading flags, and the `python -m` CLI path.

### Generated audit

`data/research/xauusd/event_data_feasibility/`
`icmarkets-xauusd-event-data-feasibility-20260717-01` is generated immutable
research state outside Git. It is a source/collection feasibility decision, not
an event dataset or trading model.

## Normalized fake-first event pipeline files (17 July 2026)

### Additions to `src/trading_app/event_data/schemas.py`

- `MacroReleaseState` defines `SCHEDULED`, `RELEASED`, `REVISED`, and
  `CANCELLED`.
- `PayloadRetention` separates full-payload permission from metadata-only
  persistence.
- `RawEventMessage` owns provider identity, source-message identity, HTTPS URL,
  content type, bytes, trusted local receipt, retention mode, and SHA-256.
- `MacroRelease` implements the blueprint's normalized release shape with
  schedule observation, provider publication, local receipt, processing,
  actual/consensus/previous/revision values, payload binding, and revision ID.
- `MacroRelease.__post_init__()` enforces timezone, chronology, consensus
  provenance, arithmetic, finite-value, URL, and hash invariants.

### `src/trading_app/event_data/interface.py`

- `EventDataGateway` exposes only `collect()` and has no provider mutation or
  trading method.
- `MacroReleaseAdapter` exposes only `parse()` for an already-received message.

### `src/trading_app/event_data/fake.py`

- `FakeProviderPayload` represents a provider response before local receipt.
- `FakeEventGateway.collect()` serializes fake responses and stamps its injected
  clock before any adapter sees the payload.
- `FakeMacroReleaseAdapter.parse()` builds `MacroRelease` while taking trusted
  identity, URL, payload hash, and local receipt from the envelope rather than
  provider-controlled content.

### `src/trading_app/data_storage/macro_releases.py`

- `write_macro_release_batch()` validates unique raw IDs and event revisions,
  requires every normalized event to bind to a collected payload hash, writes
  deterministic JSONL and quality metadata, hashes all files, and refuses ID
  reuse.
- `load_macro_release_batch()` verifies source, safety flags, hashes, row
  counts, and normalized schema before returning data.
- A new immutable directory per collection cycle provides append-only history
  without rewriting earlier schedule/release versions.

### `src/trading_app/services/event_pipeline_selftest.py`

- `run_event_pipeline_selftest()` creates a fake CPI schedule and later release
  with a known two-second arrival delay and deliberately hostile payload
  receive timestamps.
- `_base_values()` keeps the event identity stable across versions and leaves
  consensus null.
- `main()` writes and reports the synthetic-only immutable batch.

### `tests/test_event_pipeline.py`

Tests interface use, collector-owned arrival, payload hash binding, consensus
provenance, actual-minus-previous arithmetic, metadata-only retention,
immutability, state versions, and closed provider/outcome/training/order flags.

### Generated self-test

`data/selftests/xauusd/event_pipeline/`
`icmarkets-xauusd-event-pipeline-smoke-20260717-01` contains the synthetic
schedule/release proof. It is generated state outside Git, not real BLS data and
not a model.

## Official BLS schedule adapter files (17 July 2026)

### `src/trading_app/event_data/bls.py`

- `BlsIcsGateway.collect()` downloads only the official BLS ICS URL and stamps
  trusted local arrival before parsing.
- `BlsIcsScheduleAdapter.parse_with_quality()` unfolds ICS lines, parses
  VEVENT properties, selects CPI/PPI/Employment Situation, converts Eastern
  times to UTC, leaves actual/consensus null, and reports counts.
- `BlsIcsScheduleAdapter.parse_many()` implements the generic schedule-adapter
  boundary.
- `compare_bls_schedule_versions()` compares stable event UIDs between two
  immutable observations and classifies schedule changes.
- `_parse_bls_start()` handles ordinary UTC/TZID values plus BLS's historical
  Eastern-time `VALUE=DATE` quirk.
- `_download()` is the default standard-library HTTPS transport; tests inject
  a fake transport and never call BLS.

### Addition to `src/trading_app/event_data/interface.py`

`MacroScheduleAdapter` defines a read-only `parse_many()` interface for a
calendar message containing multiple normalized schedules.

### Changes to `src/trading_app/data_storage/macro_releases.py`

- `write_macro_release_batch()` accepts optional source-specific
  `collector_quality`.
- A boolean `real_provider_connected` may now be true for a real read-only
  source. HOLDOUT, prospective outcomes, ML training, P&L, and orders are still
  required to be false.
- `load_macro_release_batch()` validates the real-provider flag as a boolean
  and continues to verify all hashes, row counts, normalized schemas, and
  prohibited safety flags.

### `src/trading_app/services/bls_schedule_collect.py`

- `collect_bls_schedule()` coordinates the gateway, parser, optional prior
  version load, comparison, and immutable writer.
- `_parser()` defines `--collection-id`, `--output-root`,
  `--previous-batch`, and `--timeout-seconds`.
- `main()` prints parser/change/safety summaries and converts network, parsing,
  storage, and duplicate-ID problems into safe nonzero exits.

### `tests/test_bls_schedule.py`

Uses only injected byte responses. It tests receipt ownership, metadata-only
retention, family filtering, Eastern daylight/standard conversion, period
extraction when present, null actual/consensus, identical and conflicting
duplicates, cancellation, malformed ICS, network failure, immutable storage,
real-provider flags, and reschedule comparison.

### Generated real schedule batches

- `data/raw/events/bls_schedule/bls-xauusd-schedule-20260717-01`
- `data/raw/events/bls_schedule/bls-xauusd-schedule-20260717-02`

These generated, Git-ignored batches contain one raw-message metadata row,
69 normalized schedule rows, quality report, request, manifest, and hashes.
They contain no raw calendar body, actual values, consensus, market outcome,
model, P&L, shadow state, or order.

## BLS release-value contract files (17 July 2026)

### Additions to `src/trading_app/event_data/schemas.py`

`MacroRelease` can now carry `parent_event_id`, `measurement_id`, `series_id`,
`seasonal_adjustment`, `value_definition`, and `release_version_kind`.
`__post_init__()` requires this measurement metadata to be complete or absent
and requires every measurement release to contain an actual value. `to_dict()`
and `from_dict()` preserve the fields while remaining compatible with older
schedule-only rows.

### `src/trading_app/event_data/bls_release.py`

- `SeasonalAdjustment` distinguishes seasonally adjusted from unadjusted
  measurements.
- `BlsReleaseVersionKind` distinguishes first-release from future revision
  snapshots.
- `BlsMeasurementDefinition` is the typed unit/series/transformation/revision
  contract.
- `bls_xauusd_measurement_contracts()` returns four CPI, four PPI, and four
  Employment Situation definitions.
- `bls_measurement_contract_sha256()` generates the canonical contract hash.
- `BlsReleaseGateway.collect()` downloads one official family summary through
  an injectable transport and stamps trusted local receipt before parsing.
- `BlsReleaseSummaryAdapter.parse_with_quality()` binds the page to one frozen
  active schedule, verifies the official publication time, enforces a maximum
  300-second first-release lag, extracts the reference period, and requires
  all four family measurements.
- `_publication_time()` parses the official ET embargo time and converts it to
  UTC.
- `_extract_values()` uses separate strict patterns for CPI, PPI, and
  employment values.
- `_measurement_release()` emits typed first-release rows with parent event,
  series, units, adjustment, transformation, hash, and version.
- `_VisibleTextParser` excludes script/style content from provider-controlled
  HTML before matching.

### Addition to `src/trading_app/event_data/bls.py`

`bls_eastern_to_utc()` exposes the same Windows-safe BLS Eastern-time
conversion used by both schedule and release adapters.

### `src/trading_app/services/bls_release_contract_selftest.py`

- `run_bls_release_contract_selftest()` runs three fake official-shaped pages
  through the production contracts and parser.
- `_schedule()` supplies frozen synthetic schedule parents.
- `_cpi_html()`, `_ppi_html()`, and `_employment_html()` provide complete
  official-shaped test text.
- `main()` writes and summarizes the immutable synthetic artifact.

### `tests/test_bls_release_contract.py`

Tests the 12-item inventory and hash, fake transport, trusted arrival,
metadata-only retention, family parsing, signs, payroll units, adjustment
identity, periods, null consensus, complete-family atomicity, schedule and
publication matching, cancellation, late-arrival rejection, measurement
metadata integrity, immutable persistence, hashes, and closed execution state.

### Generated self-test

`data/selftests/xauusd/bls_release_contract/`
`icmarkets-xauusd-bls-release-contract-smoke-20260717-02` is the current
synthetic 12-value proof. It is generated Git-ignored state, not real BLS
release data and not a trading model.

## Prospective BLS first-release collector files (17 July 2026)

### `src/trading_app/services/prospective_bls_release_collect.py`

- `list_upcoming_bls_events()` loads and hash-verifies a real BLS schedule
  batch, filters active future events, and sorts them chronologically without
  contacting a release page.
- `select_bls_schedule_event()` requires one exact event ID and rejects fuzzy,
  missing, duplicate, cancelled, or unsupported selections.
- `collect_prospective_bls_release()` refuses early and expired calls, polls
  only from the scheduled second through at most 300 seconds, stamps each HTTP
  response locally through `BlsReleaseGateway`, retries stale/incomplete pages,
  and persists only a complete four-measurement parse.
- `_load_trusted_schedule_batch()` requires a hash-verified real-provider BLS
  schedule with no measurement rows and binds the new artifact to the schedule
  manifest SHA-256.
- `_validate_polling_parameters()` prevents an unbounded collection window or
  excessive polling interval.
- `main()` exposes separate `list` and `collect` PowerShell commands and prints
  explicit nontrading safety state.

### `tests/test_prospective_bls_release_collect.py`

Tests chronological listing, exact active-event selection, zero-network early
and late refusal, retry from a stale page to a complete page, all-or-nothing
failure for an incomplete page, immutable persistence, and rejection of a fake
schedule as authority for real collection.

### Generated state

No real BLS release-value batch was generated on 17 July 2026 because the next
selected event is scheduled for 7 August 2026. The verified existing schedule
lists that event as
`BLS:93d74a64-1477-4579-b110-b4981fb17f32` at 12:30 UTC.

The eventual successful artifact will be written below
`data/raw/events/bls_releases/`. Generated data remains outside Git.

## Federal Reserve FOMC event files (19 July 2026)

### `src/trading_app/event_data/fomc.py`

- `FomcCalendarGateway.collect()` downloads only the official FOMC calendar
  and stamps local receipt before parsing.
- `FomcMonetaryPolicyRssGateway.collect()` downloads only the official
  monetary-policy RSS feed with the same trusted-arrival rule.
- `FomcCalendarAdapter.parse_with_quality()` parses regular meeting rows,
  cross-month dates, SEP markers, notation votes, and published statement
  links.
- The calendar adapter marks the standard 2:00 p.m. Eastern statement time as
  `TENTATIVE_STANDARD_1400_ET`; it does not claim the calendar confirmed an
  exact future time.
- `FomcStatementRssAdapter.parse_with_quality()` filters the monetary-policy
  feed to exact `Federal Reserve issues FOMC statement` items, validates
  official HTTPS links/GUIDs/categories/dates, and preserves `pubDate`.
- `_FomcCalendarHtmlParser` limits extraction to official meeting-row classes
  rather than unrelated navigation text.
- `_meeting_dates()` supports ordinary and cross-month meeting dates.
- `_statement_date_from_url()` restricts statements to the official Federal
  Reserve monetary press-release path.
- No function extracts statement prose, sentiment, direction, or a trade.

### `src/trading_app/services/fomc_event_collect.py`

- `collect_fomc_schedule()` writes a metadata-only immutable meeting batch.
- `collect_fomc_statement_feed()` writes official historical publication
  metadata while preserving the current local receipt time.
- `main()` provides the `schedule` and `feed` PowerShell commands and prints
  the chronology and closed-trading boundaries.

### `tests/test_fomc_event.py`

Tests arrival ownership, retention, regular/SEP/cross-month/notation parsing,
tentative-time identity, conflicting duplicates, exact statement filtering,
official URL/GUID/date checks, future-publication rejection, immutable
persistence, and closed training/order state using injected fake HTTP.

### Generated real metadata

- `data/raw/events/fomc_schedule/fomc-xauusd-schedule-20260719-01`
- `data/raw/events/fomc_statement_feed/fomc-xauusd-feed-20260719-01`

The schedule batch contains one raw metadata row and 56 normalized regular
meetings covering 2021–2027. The feed batch contains one raw metadata row and
four 2026 FOMC statement-publication records. These are generated Git-ignored
artifacts, not model or profitability evidence.

## Prospective FOMC statement coordinator files (19 July 2026)

### `src/trading_app/services/prospective_fomc_statement_collect.py`

- `FomcProspectiveWindow` stores the exact selected event, UTC open/close
  times, prerequisite manifest hashes, and latest baseline receipt.
- `FomcProspectiveWindow.state_at()` reports `WAITING`, `OPEN`, or `EXPIRED`
  using a timezone-aware clock.
- `prepare_fomc_statement_window()` hash-verifies schedule and baseline
  batches, requires real Federal Reserve sources, selects one exact active
  statement, requires `TENTATIVE_STANDARD_1400_ET`, proves target absence, and
  rejects a baseline captured after polling opened.
- `fomc_statement_status()` performs those checks and prints readiness without
  contacting the Federal Reserve.
- `collect_prospective_fomc_statement()` refuses outside the window, polls only
  official monetary-policy RSS while open, retries old/malformed responses,
  accepts only the exact event ID, validates provider/local timestamps, and
  writes one all-or-nothing immutable metadata batch.
- `_validate_window_parameters()` caps the pre-window at 15 minutes,
  post-window at 30 minutes, and poll interval at 60 seconds.
- `_require_real_batch()` prevents a synthetic artifact from authorizing a
  real prospective claim.
- `main()` exposes the `status` and `collect` commands.

No function reads statement prose, infers sentiment or direction, opens
market outcomes, trains a model, calculates P&L, invokes MT5, or sends orders.

### `tests/test_prospective_fomc_statement_collect.py`

Uses fake official-shaped HTML/RSS and an injected mutable clock. It tests
hash-bound network-free status, early/late zero-network refusal, old-feed
retry, exact target-only persistence, target-already-present refusal,
late-baseline refusal, deadline rollback, immutable flags, and chronology.

### Generated state

No prospective statement batch exists yet because the 29 July event has not
occurred. The existing schedule and pre-event baseline passed hash verification
and produce `WAITING` for the 17:55–18:15 UTC window. Future successful
metadata will be generated below
`data/raw/events/fomc_prospective_statements/` and remain outside Git.

## Deterministic event-regime context files (19 July 2026)

### `src/trading_app/event_data/regimes.py`

- `EventRegime` defines `NORMAL`, `PRE_EVENT_LOCKOUT`, `EVENT_WINDOW`, and
  `POST_EVENT_STABILIZATION`.
- `EventImpactPolicy` is the typed positive-duration contract for one event
  family.
- `ScheduledEventWindow` stores one event's UTC schedule observation and
  expanded pre/event/post boundaries.
- `ScheduledEventWindow.regime_at()` uses exact half-open intervals.
- `EventWindowMatch` preserves every active event and its individual state.
- `EventRegimeContext` carries the overall state, block-new-entry flag, active
  events, and next event. It intentionally carries no direction probability.
- `default_xauusd_event_policies()` returns explicit non-fitted BLS/FOMC v1
  windows.
- `build_scheduled_event_windows()` ignores cancelled events and rejects
  released or unsupported rows.
- `classify_event_regime()` applies the conservative overlap priority while
  retaining all contributing events.

This module is pure deterministic logic. It has no filesystem, HTTP, MT5,
price, outcome, model, P&L, or order dependency.

### `src/trading_app/services/event_regime_context.py`

- `load_effective_event_schedule()` loads and hash-verifies repeated
  `--schedule-batch` inputs, requires real providers, rejects schedules not
  known at the requested time, and selects the newest known event revision.
- `evaluate_event_regime()` joins validated schedules to the pure classifier
  and returns policies, provenance, counts, risk action, and false safety
  flags.
- `_validate_schedule_release()` accepts only BLS CPI/PPI/Employment schedule
  rows and tentative Federal Reserve FOMC schedule rows with no release-time
  numeric data.
- `_parse_at()` requires a timezone-aware ISO-8601 timestamp.
- `main()` prints either a concise operator result or full JSON.

The service reports `BLOCK_NEW_ENTRIES` but is not an order or execution
service. It cannot create a position.

### `tests/test_event_regime_context.py`

Tests explicit policies, every exact boundary, overlap priority, preservation
of overlapping explanations, real-provider requirements, latest-known
schedule selection, point-in-time leakage prevention, cancellation, and all
closed outcome/training/order flags.

### Generated state

This service writes no generated artifact. Real verification read and
hash-verified the existing BLS and FOMC schedule batches and evaluated five
timestamps. It made no network request and opened no price or outcome data.

## Reject-only event proposal gate files (29 July 2026)

### `src/trading_app/risk/event_proposal_gate.py`

- `EntryProposalAction` limits entry intent to LONG, SHORT, or NO_TRADE.
- `EntryProposal` stores proposal ID/time/source/action/reasons without any
  order fields.
- `EventGatedProposal` stores original/final action, decision code, event
  regime, active event IDs, and reasons.
- `EventGatedProposal.__post_init__()` independently rejects NO_TRADE
  escalation, LONG/SHORT reversal, a blocked result in NORMAL, and a
  directional result in a non-normal regime.
- `EventGatedProposal.to_dict()` explicitly records that direction creation,
  reversal, position management, and orders are false.
- `apply_event_entry_gate()` requires timestamp equality, preserves actions in
  NORMAL, and reduces directional actions to NO_TRADE in all event-risk states.

The module imports event context but no model, storage, price, MT5, simulator,
P&L, or execution module.

### `src/trading_app/risk/__init__.py`

Exports the four typed risk-gate interfaces. This creates a dedicated
deterministic risk package outside model/research code.

### `src/trading_app/services/event_proposal_gate_selftest.py`

- `run_event_proposal_gate_selftest()` creates one synthetic FOMC window and
  seven synthetic LONG/SHORT/NO_TRADE scenarios.
- It counts preserved directional intent, event rejections, NO_TRADE
  escalations, and direction reversals.
- `main()` prints concise output or full JSON.

It reads no files and writes no generated artifact.

### `tests/test_event_proposal_gate.py`

Tests symmetric LONG/SHORT behavior, all four event regimes, NO_TRADE
monotonicity, overlap/event reason preservation, timestamp mismatch,
constructor-level escalation/reversal rejection, inconsistent contexts, and
all closed real-data/training/MT5/order flags.

## Two-sided decision/event-gate adapter files (30 July 2026)

### `src/trading_app/risk/two_sided_event_adapter.py`

- `TwoSidedEventGateAudit` holds the complete original decision, copied entry
  proposal, and final gated proposal.
- `TwoSidedEventGateAudit.to_dict()` serializes the before/after record and
  explicit no-mutation/no-order invariants.
- `adapt_two_sided_decision()` maps only LONG/SHORT/NO_TRADE into the risk
  boundary, preserves the source snapshot, applies the event gate, and proves
  no score changed.
- `_validate_decision_shape()` fails closed when action, selected side, and
  selected utility contradict one another.

### `src/trading_app/data_storage/two_sided_event_gate_audits.py`

- `write_two_sided_event_gate_audit()` accepts synthetic inputs only, requires
  every real-data/training/execution flag to be false, writes atomically,
  records hashes, and refuses overwrite.
- `load_two_sided_event_gate_audit()` verifies source, closed flags, hashes,
  and decision count before exposing data.

### `src/trading_app/services/two_sided_event_gate_selftest.py`

- `run_two_sided_event_gate_selftest()` creates synthetic LONG, SHORT, and
  NO_TRADE decisions under normal and event-window contexts.
- `_decision()` uses the existing arbiter with synthetic examples only.
- `main()` writes and hash-verifies the immutable audit before printing counts.

### `tests/test_two_sided_event_gate_adapter.py`

Tests normal preservation, symmetric event rejection, NO_TRADE preservation,
score/probability/utility immutability, malformed decision rejection,
immutable IDs, hash verification, and tamper detection.

### `src/trading_app/risk/__init__.py`

Also exports `TwoSidedEventGateAudit` and `adapt_two_sided_decision`.

## Normal-market evidence inventory files (30 July 2026)

### `src/trading_app/research/normal_market_evidence.py`

- `NormalMarketEvidence` is the typed summary of one verified artifact.
- `inspect_normal_market_artifact()`:
  - accepts only reviewed normal-market source schemas;
  - verifies every file declared by the manifest, including model binaries;
  - never deserializes or executes stored models;
  - rejects TEST/holdout/prospective/P&L/shadow/order access;
  - extracts the original status, gate failures, and key evidence.
- `_extract_conclusion()` contains explicit source-specific readers for
  two-sided linear/boosted, dynamic baseline, calibrated path forecast,
  stability audit, and target-formulation audit.
- `build_normal_market_inventory()` counts rejected/promoted models, records
  cross-artifact lessons, and recommends a protocol family only when the
  complete model-plus-diagnostic basis exists.

### `src/trading_app/data_storage/normal_market_evidence_inventories.py`

- `write_normal_market_evidence_inventory()` writes request/report atomically,
  records hashes, enforces closed flags, and refuses overwrite.
- `load_normal_market_evidence_inventory()` hash-verifies the stored inventory
  before returning it.

### `src/trading_app/services/normal_market_evidence_inventory.py`

- `DEFAULT_ARTIFACTS` lists the eight reviewed ICMarkets inputs.
- `run_normal_market_evidence_inventory()` inspects each input, builds the
  conclusion, and writes the immutable inventory.
- `main()` supports the default catalog or repeated `--artifact` overrides and
  prints model status plus the protocol-only next action.

### `tests/test_normal_market_evidence_inventory.py`

Tests exact rejection extraction, complete-basis recommendation, the reviewed
legacy dynamic-report source alias, unrelated source mismatch, source artifact
tampering, sealed-evidence rejection, immutable IDs, stored-report tampering,
and closed execution state.

### Generated artifact

`data/research/xauusd/normal_market_evidence/`
`icmarkets-xauusd-normal-market-evidence-20260730-01`

It reports prior research evidence. It contains no new model, outcomes, P&L,
MT5 session, or order capability.

## Regime-adaptive protocol files (30 July 2026)

### `src/trading_app/research/regime_adaptive_protocol.py`

- `build_regime_adaptive_protocol()` binds evidence/dataset hashes and freezes
  chronology, event restrictions, regime support, targets, model, comparators,
  rejection gates, and closed state.
- `validate_regime_adaptive_protocol()` compares those sections with frozen
  constants, so rehashing cannot conceal changed experimental rules.
- `_CHRONOLOGY` defines rolling April/May and May/June folds.
- `_REGIME_SUPPORT` defines FIT-only regimes, percentiles, PSI, and NO_TRADE.
- `_TARGET_CONTRACT` preserves separate LONG/SHORT entry, stop, continuation.
- `_MODEL` fixes one no-search model family; `_GATES` freezes rejection.

### `src/trading_app/data_storage/regime_adaptive_protocols.py`

- `write_regime_adaptive_protocol()` writes one atomic immutable protocol.
- `load_regime_adaptive_protocol()` verifies manifest, external/internal hash,
  and all no-training/no-execution flags.

### `src/trading_app/services/lock_regime_adaptive_protocol.py`

- `DEFAULT_EVIDENCE` and `DEFAULT_DATASET` identify reviewed real inputs.
- `lock_regime_adaptive_protocol()` verifies the evidence recommendation,
  request/quality/table hashes, features, coverage, and safety before writing.
- `main()` provides the lock command.

### `tests/test_regime_adaptive_protocol.py`

Tests chronology, partial-July exclusion, event/drift NO_TRADE, mutation after
rehashing, missing features/dates, wrong evidence, tampering, immutability, and
closed training/orders.

### Generated protocol

`data/research_protocols/xauusd/regime_adaptive/`
`icmarkets-xauusd-regime-adaptive-v1-20260730-01`

This is a design artifact, not a model or trading approval.

## Regime-adaptive dataset adapter files (1 August 2026)

### `src/trading_app/research/regime_adaptive_dataset.py`

- `ScheduleSnapshot` carries one verified provider schedule and the timestamp
  when it became knowable.
- `assign_fold_role()` assigns FIT/calibration/validation while purging targets
  that cross a frozen boundary.
- `build_fold_references()` derives all regime thresholds, p01/p99 support,
  and PSI reference bins from FIT rows only.
- `annotate_snapshots()` creates checkpoint/fold/horizon annotations without
  reading future targets.
- `event_context_at()` requires both BLS and Federal Reserve schedule coverage
  to be known at the checkpoint; later snapshots cannot authorize old rows.
- `regime_id()` combines session, H1 volatility tertile, and H1 efficiency
  tertile. It does not require an upward trend and is symmetric for LONG/SHORT.
- `_drift_at()` compares the preceding available 24 hours with FIT-only bins.

### `src/trading_app/data_storage/regime_adaptive_datasets.py`

- `write_regime_adaptive_dataset()` writes request, FIT support references,
  compressed checkpoint annotations, quality report, and manifest atomically.
- `load_regime_adaptive_dataset()` verifies hashes and every closed safety
  capability before later code may consume the index.
- The compact index avoids duplicating millions of existing target rows;
  future training code joins by checkpoint time, fold, and horizon.

### `src/trading_app/services/regime_adaptive_dataset.py`

- `DEFAULT_PROTOCOL` selects the locked 30 July protocol.
- `DEFAULT_SCHEDULES` selects the latest verified BLS/FOMC schedule snapshots.
- `build_regime_adaptive_dataset()` verifies source hashes, reads only 14,130
  feature snapshots, builds four fold/horizon annotation groups, and stores
  the result.
- `_load_schedule_snapshot()` preserves real receipt timestamps.
- `main()` prints status, counts, safety flags, and the exact next gate.

### `tests/test_regime_adaptive_dataset.py`

Tests boundary purges, partial-July exclusion, FIT-only support, two-provider
schedule coverage, unknown-event NO_TRADE, immutable storage, and tamper
detection.

### Generated artifact

`data/features/xauusd/regime_adaptive/`
`icmarkets-xauusd-regime-adaptive-adapter-v1-20260801-01`

The generated artifact contains 56,520 compact annotations and zero models,
orders, or P&L records. Its quality report records the event-schedule chronology
block explicitly.

## Historical event-schedule protocol files (1 August 2026)

### `src/trading_app/research/historical_event_schedule_protocol.py`

- `_SOURCE_RULES` freezes admissible BLS and Federal Reserve official evidence.
- `_TIME_SEMANTICS` keeps local retrieval, official publication/effective, and
  scheduled times separate.
- `_COVERAGE_RULES` requires complete BLS+FOMC evidence before `NORMAL` can be
  asserted; unknown/conflicting evidence remains NO_TRADE.
- `_RESEARCH_MODES` distinguishes promotion-capable strict as-of evidence from
  a diagnostic-only retrospective mask.
- `build_historical_event_schedule_protocol()` binds the real blocked counts
  and creates the frozen protocol.
- `validate_historical_event_schedule_protocol()` prevents post-result rule
  weakening even if the document is rehashed.

### `src/trading_app/data_storage/historical_event_schedule_protocols.py`

- `write_historical_event_schedule_protocol()` stores one atomic immutable
  protocol and refuses overwrite.
- `load_historical_event_schedule_protocol()` verifies its hash and closed
  data/model/execution flags.

### `src/trading_app/services/lock_historical_event_schedule_protocol.py`

- `DEFAULT_REGIME_PROTOCOL` and `DEFAULT_BLOCKED_ADAPTER` select the reviewed
  real inputs.
- `lock_historical_event_schedule_protocol()` verifies their binding and exact
  all-unknown event-context counts before writing.
- `main()` prints FOMC/BLS readiness and the next collector/audit gate.

### `tests/test_historical_event_schedule_protocol.py`

Tests strict-vs-diagnostic authority, fail-closed unknown state, frozen-rule
mutation, blocked-count validation, protocol/adapter provenance, immutable IDs,
hash verification, and tampering.

### Generated protocol

`data/research_protocols/xauusd/historical_event_schedule/`
`icmarkets-xauusd-historical-event-schedule-v1-20260801-01`

It contains rules and provenance only: no downloaded calendar payload, model,
price, outcome, P&L, MT5 session, or order.

## Historical event-schedule evidence files (2 August 2026)

### `src/trading_app/event_data/historical_schedules.py`

- `HistoricalScheduleGateway.collect()` restricts downloads to official HTTPS
  hosts, limits size, and stamps real local arrival after bytes arrive.
- `BlsHistoricalMonthlyAdapter.parse()` extracts one complete monthly
  CPI/PPI/Employment schedule and applies conservative as-of timing.
- `FomcHistoricalAnnouncementAdapter.parse()` validates the dated Fed release
  and extracts only the eight 2026 statement times.
- `_eastern_zone()` handles US Eastern conversion on Windows even without an
  optional IANA timezone database.

### `src/trading_app/research/historical_event_schedule_coverage.py`

- `audit_historical_schedule_coverage()` classifies each checkpoint as strict
  normal, scheduled-event lockout, or unknown and aggregates coverage.
- `_regime_at()` applies deterministic event windows without reading prices or
  outcomes.

### `src/trading_app/data_storage/historical_event_schedule_evidence.py`

- `write_historical_event_schedule_evidence()` atomically stores raw HTML,
  normalized events, compressed coverage, report, and hash manifest.
- `load_historical_event_schedule_evidence()` verifies every file and closed
  training/execution flag.

### `src/trading_app/services/historical_event_schedule_evidence.py`

- `collect_historical_event_schedule_evidence()` verifies locked provenance,
  collects only frozen URLs, parses events, audits coverage, and writes the
  immutable artifact.
- `_verify_bound_adapter()` rejects changed adapter inputs before collection.
- `main()` is the PowerShell entry point.

### `tests/test_historical_event_schedule_evidence.py`

Tests fake official HTTP/HTML parsing, missing-family rejection, FOMC year
filtering, date-only timing, event lockouts, full service persistence,
immutable IDs, safety flags, and tampering.

### Generated artifact

`data/research/xauusd/historical_event_schedule_evidence/`
`icmarkets-xauusd-historical-event-evidence-20260802-01`

It retains five pages, 20 events, and 14,130 checkpoint coverage rows. It has
no price values, targets, outcomes, model, P&L, MT5 session, or order path.

## Evidence-backed regime adapter files (2 August 2026)

### `src/trading_app/research/regime_adaptive_dataset.py`

- `eligibility_reason()` is the shared frozen priority order for chronology,
  event context, support, and drift gates.
- `integrate_historical_event_coverage()` joins one strict coverage record to
  every annotation timestamp and changes only event-dependent fields.
- `_event_context_from_historical_coverage()` validates known-normal,
  known-lockout, and unknown evidence before conversion.

### `src/trading_app/services/regime_adaptive_evidence_adapter.py`

- `build_regime_adaptive_evidence_adapter()` verifies base/evidence hashes,
  loads compact annotations only, integrates strict event evidence, proves
  non-event fields unchanged, and writes a new adapter without features,
  outcomes, or training.
- `_verify_non_event_fields_unchanged()` prevents accidental chronology,
  support, regime, or drift mutation.
- `_summarize_integrated()` reports eligibility and rejection counts by role,
  fold/horizon, month, and regime.
- `main()` is the PowerShell entry point.

### `tests/test_regime_adaptive_evidence_adapter.py`

Tests evidence-state conversion, gate precedence, missing/inconsistent
coverage rejection, artifact binding, immutable storage, role-level status,
and closed training/execution flags.

### Canonical generated artifact

`data/features/xauusd/regime_adaptive/`
`icmarkets-xauusd-regime-adaptive-event-evidence-v3-20260802-01`

The v3 artifact contains 56,520 annotations. It supersedes v2 because v3
reports FIT/calibration/validation eligibility separately. No source feature
values, targets, outcomes, model, P&L, MT5 connection, or order were opened.

## Regime support/drift diagnostic files (2 August 2026)

### `src/trading_app/research/regime_support_drift_audit.py`

- `audit_regime_support_and_drift()` validates annotations and reports frozen
  gate attrition by role and fold/horizon.
- `_scope()` independently measures event, regime, row-support, and drift
  survival; counts outside features; and summarizes PSI drivers and sample
  capacity.
- `_distribution()` reports fixed sample/PSI quantiles without retuning.
- `_interpret()` derives a diagnostic-only capacity status.

### `src/trading_app/data_storage/regime_support_drift_audits.py`

- `write_regime_support_drift_audit()` stores request/report/manifest
  atomically and refuses ID reuse.
- `load_regime_support_drift_audit()` verifies hashes and every no-retuning,
  no-training, and no-execution flag.

### `src/trading_app/services/regime_support_drift_audit.py`

- `run_regime_support_drift_audit()` verifies the canonical adapter, base
  adapter, historical event evidence, and locked protocol before auditing.
- It opens compact annotation metadata only, not source feature values or
  outcomes.
- `main()` is the PowerShell entry point.

### `tests/test_regime_support_drift_audit.py`

Tests feature attribution, sample-capacity bins, independent gate survival,
zero-overlap interpretation, lineage, immutable storage, closed capabilities,
and tampering.

### Canonical generated artifact

`data/research/xauusd/regime_support_drift_audits/`
`icmarkets-xauusd-regime-support-drift-v2-20260802-01`

The first audit is superseded because it lacks the UNKNOWN-drift cause
breakdown. The canonical v2 report contains no prices, targets, outcomes,
model, P&L, MT5 session, or order path.

## Revised regime drift-capacity protocol files (2 August 2026)

### `src/trading_app/research/revised_regime_drift_protocol.py`

- `build_revised_regime_drift_protocol()` accepts only the exact reviewed
  capacity evidence and freezes one session-level, trailing-seven-day,
  five-bin PSI replacement.
- `validate_revised_regime_drift_protocol()` compares all protected sections
  with code constants and validates the internal content hash, so a rehashed
  weaker protocol still fails.

### `src/trading_app/data_storage/revised_regime_drift_protocols.py`

- `write_revised_regime_drift_protocol()` writes `protocol.json` and
  `manifest.json` atomically, records SHA-256, and refuses overwrite.
- `load_revised_regime_drift_protocol()` verifies the manifest, protocol hash,
  frozen rules, and every closed-capability flag.

### `src/trading_app/services/lock_revised_regime_drift_protocol.py`

- `lock_revised_regime_drift_protocol()` hash-verifies the original regime
  protocol, canonical evidence-backed adapter, and support/drift audit before
  extracting the exact blocker measurements.
- `main()` locks a named artifact and prints the method, sample floors,
  unchanged thresholds, closed capabilities, and exact next action.

### `tests/test_revised_regime_drift_protocol.py`

Tests construction, preserved thresholds, evidence mismatch, rehashed rule
weakening, immutable storage, hash tampering, and source-lineage binding.

### Canonical generated protocol

`data/research_protocols/xauusd/revised_regime_drift/`
`icmarkets-xauusd-revised-drift-capacity-v1-20260802-01`

This artifact contains rules and hashes only. It contains no feature values,
targets, outcomes, model, P&L, MT5 session, or order path.

## Revised regime drift adapter/capacity files (2 August 2026)

### `src/trading_app/research/revised_regime_drift_adapter.py`

- `build_revised_drift_references()` joins FIT annotations to hash-bound
  feature snapshots and creates five-bin references by fold/horizon/session.
- `apply_revised_drift()` recalculates each evaluation checkpoint strictly from
  prior rows and replaces only drift plus its dependent eligibility fields.
- `revised_eligibility_reason()` keeps chronology, event, and row-support gate
  priority and maps insufficient drift capacity to NO_TRADE.
- `summarize_revised_drift()` reports reference/current capacity, drift states,
  PSI distributions/drivers, combined gate survival, and every fixed
  fold/horizon/role minimum.
- `_evaluation_histories()` builds rolling prefix counts, making repeated
  seven-day PSI windows efficient without changing their mathematics.

### `src/trading_app/services/revised_regime_drift_adapter.py`

- `build_revised_regime_drift_adapter()` verifies revised/original protocols,
  the canonical evidence adapter, source manifest, and feature file hashes.
- It opens only five required feature values; outcome files remain unopened.
- `_verify_only_drift_and_eligibility_changed()` rejects any alteration to
  chronology, event, regime, support, side, horizon, or checkpoint identity.
- `main()` is the PowerShell entry point.

### `tests/test_revised_regime_drift_adapter.py`

Tests stable/shifted PSI, strict-before-checkpoint behavior, reference-capacity
failure, every 500-row minimum, lineage, immutable output, and closed outcome,
training, and execution flags.

### Canonical generated artifact

`data/features/xauusd/regime_adaptive/`
`icmarkets-xauusd-regime-adaptive-revised-drift-v1-20260802-01`

It contains 56,520 revised compact annotations plus FIT references and a
capacity quality report. It contains no target/outcome records, model, P&L,
MT5 session, or order path. Its result closes this fixed-reference
regime-adaptive branch.

## Weekly rolling walk-forward protocol files (2 August 2026)

### `src/trading_app/research/rolling_walk_forward_adaptation_protocol.py`

- `build_rolling_walk_forward_adaptation_protocol()` validates the exact closed
  branch measurements, source time coverage, and required feature inventory,
  then freezes seven weekly folds, support/drift rules, forecast tasks, model
  families, promotion gates, and deterministic risk ownership.
- `validate_rolling_walk_forward_adaptation_protocol()` compares every protected
  design section with code constants and validates the internal content hash.
- `_aware()` prevents naive timestamps from entering the frozen chronology.

### `src/trading_app/data_storage/rolling_walk_forward_adaptation_protocols.py`

- `write_rolling_walk_forward_adaptation_protocol()` atomically writes
  `protocol.json` and a SHA-256 manifest and refuses overwrite.
- `load_rolling_walk_forward_adaptation_protocol()` verifies the manifest,
  protocol, frozen rules, and all no-data/no-training/no-execution flags.

### `src/trading_app/services/lock_rolling_walk_forward_adaptation_protocol.py`

- `lock_rolling_walk_forward_adaptation_protocol()` verifies the closed adapter,
  revised and original protocols, source feature artifact, evidence adapter,
  and historical event evidence before calling the pure builder.
- `_verify_manifest_files()` and `_file_records()` hash-check direct records and
  nested official raw-page records.
- `main()` exposes the VS Code PowerShell command.

### `tests/test_rolling_walk_forward_adaptation_protocol.py`

Tests the seven-fold chronology, independent sides, deterministic risk,
rehashed mutation rejection, exact predecessor evidence, immutable IDs, hash
tampering, and source/event lineage.

### Canonical generated protocol

`data/research_protocols/xauusd/rolling_walk_forward_adaptation/`
`icmarkets-xauusd-weekly-rolling-adaptation-v1-20260802-01`

This artifact contains rules and hashes only. It contains no feature values,
targets, outcomes, model, P&L, MT5 connection, or order path.

## Weekly rolling metadata feasibility files (2 August 2026)

### `src/trading_app/research/rolling_walk_forward_metadata.py`

- `assign_weekly_role()` assigns FIT, calibration, validation, purge/embargo,
  and excluded roles without allowing a prediction horizon to cross the final
  validation boundary.
- `build_weekly_metadata()` validates one-to-one feature/event coverage,
  derives each fold's support reference from FIT only, and applies inherited
  chronological session drift rules.
- `summarize_weekly_metadata()` reports eligibility by fold, horizon, role,
  and session and enforces every locked 2,000/500/500 minimum.
- `_build_support_reference()` derives FIT-only regime tertiles and p01-p99
  support; `_event_context()` enforces strict known/unknown/lockout semantics.

### `src/trading_app/data_storage/rolling_walk_forward_metadata.py`

- `write_rolling_walk_forward_metadata()` atomically writes `request.json`,
  compressed checkpoint annotations, references, report, and manifest, while
  refusing unsafe flags or ID reuse.
- `load_rolling_walk_forward_metadata()` verifies every SHA-256 file record and
  every target/training/P&L/MT5/order closure.

### `src/trading_app/services/rolling_walk_forward_metadata.py`

- `run_rolling_walk_forward_metadata()` verifies all bound protocol, feature,
  event, closed-branch, and drift-rule hashes; it opens only feature snapshots
  and strict event coverage before writing the immutable result.
- `_read_gzip_rows()` reads the two permitted JSONL inputs; `main()` prints the
  capacity decision and explicit safety flags.

### `tests/test_rolling_walk_forward_metadata.py`

Tests time-boundary protection, stable-data gate success, missing event-row
rejection, immutable/hash-verified storage, tamper detection, source lineage,
and proof that targets, outcomes, training, P&L, MT5, and orders stay closed.

### Canonical generated artifact

`data/features/xauusd/rolling_walk_forward_metadata/`
`icmarkets-xauusd-weekly-rolling-metadata-v1-20260802-01`

It contains 197,820 compact fold/horizon annotations. Its status is
`WEEKLY_ROLLING_METADATA_GATE_FAILED_BRANCH_CLOSED`; it is evidence for closing
this weekly branch before prediction labels or model training, not a trained
model artifact.

## Weekly rolling branch closeout files (2 August 2026)

### `src/trading_app/research/rolling_walk_forward_closeout.py`

- `build_rolling_walk_forward_closeout()` creates the decision only after
  checking the exact protocol, failed metadata status, 30 failure records,
  lineage hashes, and sealed target/training/execution fields.
- `_validate_protocol()` enforces the original all-fold failure action.
- `_validate_metadata()` rejects passed results, missing failures, mismatched
  IDs, or opened target/training paths.
- `_require_sealed()` centralizes the no-target/no-outcome/no-execution rule.

### `src/trading_app/data_storage/rolling_walk_forward_closeouts.py`

- `write_rolling_walk_forward_closeout()` writes immutable `request.json`,
  `report.json`, and `manifest.json` files atomically and refuses ID reuse.
- `load_rolling_walk_forward_closeout()` validates safe relative paths, file
  hashes, closeout identity, closed status, and every safety flag.

### `src/trading_app/services/close_rolling_walk_forward_branch.py`

- `close_rolling_walk_forward_branch()` verifies the existing protocol and
  metadata artifacts through their loaders, binds their current SHA-256 hashes,
  and writes the closeout without reading feature or outcome values.
- `main()` prints the result, failure count, sealed flags, and next action.

### `tests/test_rolling_walk_forward_closeout.py`

Tests the exact decision, false-closeout rejection, unrelated-lineage
rejection, target/training safety, immutable IDs, hash tampering, and service
lineage binding.

### Canonical generated closeout

`data/research/xauusd/rolling_walk_forward_closeouts/`
`icmarkets-xauusd-weekly-rolling-closeout-v1-20260802-01`

This small decision artifact contains hashes and conclusions, not feature
values, targets, outcomes, models, P&L, MT5 state, or orders.

## Information-direction selection files (2 August 2026)

### `src/trading_app/research/information_direction_selection.py`

- `evaluate_information_directions()` evaluates longer event/microstructure,
  prospective execution, reused two-year price/macro, and intraday cross-asset
  directions using fixed metadata thresholds and prior-use evidence.
- `_validate_evidence()` requires the weekly closeout and sealed prospective
  outcomes before any direction can be selected.
- `_coverage_days()` validates timezone-aware timestamps and computes inclusive
  evidence coverage.

### `src/trading_app/data_storage/information_direction_decisions.py`

- `write_information_direction_decision()` atomically persists immutable
  request, report, and manifest files and refuses ID reuse.
- `load_information_direction_decision()` validates safe paths, SHA-256 hashes,
  IDs, source type, all safety flags, and the no-training decision.

### `src/trading_app/services/select_information_direction.py`

- `select_information_direction()` reads only manifests and already generated
  reports, verifies all relevant file hashes, builds normalized evidence, runs
  the pure evaluator, and writes the result.
- `_verify_tick_manifest()` and `_verify_m1_manifest()` hash-check compressed
  feature files without parsing their values.
- `_verify_macro_manifest()` ensures macro features performed no training or
  orders; `_verify_manifest_files()` validates prior-model/readiness lineage.
- `main()` prints all four direction decisions and the next action.

### `tests/test_information_direction_selection.py`

Tests current no-go selection, sufficient-evidence protocol readiness, sealed
prospective outcomes, required predecessor closure, immutable/tamper-detecting
storage, and metadata-only service operation.

### Canonical generated decision

`data/research/xauusd/information_direction_decisions/`
`icmarkets-xauusd-information-direction-v1-20260802-01`

The selected direction is an intraday cross-asset availability probe only. The
artifact contains no feature values, targets, outcomes, new model, P&L, MT5
session, or order path.

## MT5 cross-asset availability files (3 August 2026)

### `src/trading_app/schemas.py`

- `MT5DemoIdentity` carries only non-secret server/company/currency/trade-mode
  identity.
- `BrokerSymbolMetadata` represents safe broker catalog fields.
- `BarHistoryAvailability` represents capped native-bar counts and boundaries;
  `AvailabilityState` distinguishes available from unavailable history.

### `src/trading_app/mt5_gateway/interface.py`

- `MT5MarketDataGateway.get_demo_identity()`, `list_symbol_metadata()`, and
  `probe_bar_availability()` extend the read-only protocol. The protocol still
  contains no order submission method.

### `src/trading_app/mt5_gateway/real.py`

- `MT5ReadOnlyGateway.get_demo_identity()` omits account login and name.
- `list_symbol_metadata()` wraps MT5 `symbols_get()`.
- `probe_bar_availability()` wraps `copy_rates_from_pos()`, accepts only
  M1/M5/M15/H1, caps reads at one million rows, retains only count/boundaries,
  and restores hidden-symbol visibility after each read.

### `src/trading_app/mt5_gateway/fake.py`

- The fake gateway accepts deterministic demo identity, catalog metadata, and
  bar fixtures and returns the same availability schema without MT5.

### `src/trading_app/research/cross_asset_availability.py`

- `classify_cross_asset_symbols()` uses exact alias roots to prevent `DXYZ`
  stock or silver-company names from masquerading as DXY/XAGUSD context.
- `summarize_cross_asset_availability()` records category/timeframe coverage
  and explicitly refuses model readiness.
- `availability_record()` converts typed metadata to JSON-safe values.

### `src/trading_app/data_storage/cross_asset_availability.py`

- `write_cross_asset_availability()` writes immutable `request.json`,
  `candidates.jsonl`, `report.json`, and `manifest.json` files atomically.
- `_reject_price_rows()` prevents OHLC/bid/ask/last values from entering this
  metadata-only artifact.
- `load_cross_asset_availability()` checks safe paths, hashes, IDs, and every
  no-training/no-order flag.

### `src/trading_app/services/mt5_cross_asset_probe.py`

- `probe_mt5_cross_asset_availability()` performs the complete read-only demo
  workflow and writes the immutable result.
- `_validate_settings()` locks this first probe to XAUUSD research and IC
  Markets demo settings.
- `_verify_broker_identity()` prevents broker mixing without credentials.
- `main()` prints aliases and M1/M5/M15/H1 availability.

### Tests

- `tests/test_cross_asset_availability.py` tests exact classification, summary
  meaning, fake end-to-end service/storage, and price-field rejection.
- `tests/test_real_mt5_gateway.py` tests real-wrapper identity/catalog/history
  metadata and terminal-state restoration.
- `tests/test_fake_mt5_gateway.py` tests the matching fake methods.

### Canonical generated artifact

`data/research/xauusd/cross_asset_availability/`
`icmarkets-xauusd-cross-asset-availability-20260803-02`

It records six exact aliases and 24 successful availability checks. The
earlier `...-01` artifact is intentionally retained as a superseded record of
the false-positive classifier discovered during the first real probe.

## Cross-asset collection protocol files (3 August 2026)

### `src/trading_app/research/cross_asset_collection_protocol.py`

- `REQUIRED_SYMBOLS` freezes DXY, 10-year Treasury, silver, and US500 context;
  `AUXILIARY_SYMBOLS` freezes 30-year Treasury and US30 diagnostics.
- `build_cross_asset_collection_protocol()` records source roles, M1-only raw
  collection, UTC as-of alignment, age limits, missingness, immutable chunks,
  chronology, coverage gates, futures rolls, and prohibited actions.
- `validate_cross_asset_collection_protocol()` protects the internal hash,
  exact source selection, XAUUSD-only trading scope, no future access, no
  unaudited splicing, fail-closed quality action, and sealed capabilities.
- `_validate_availability()` requires successful M1/M5/M15/H1 evidence for all
  six symbols before a protocol can be built.
- `_source_contract()` preserves whether a feed is required/auxiliary, its
  semantics, and whether it is an expiring futures alias.

### `src/trading_app/data_storage/cross_asset_collection_protocols.py`

- `write_cross_asset_collection_protocol()` atomically writes immutable
  `protocol.json` and `manifest.json` files and rejects ID reuse.
- `load_cross_asset_collection_protocol()` validates safe paths, file SHA-256,
  protocol identity/content hash, and no-price/no-training/no-order flags.

### `src/trading_app/services/lock_cross_asset_collection_protocol.py`

- `lock_cross_asset_collection_protocol()` loads the corrected availability
  bundle through its hash-verifying loader and builds the frozen protocol.
- `_availability_inventory()` binds all four availability file hashes and the
  measured status without opening market prices.
- `main()` prints selected sources, derivation, roll-audit, and safety status.

### `tests/test_cross_asset_collection_protocol.py`

Tests exact required/auxiliary roles, no substitution, M1 derivation, futures
roll and as-of constraints, failed evidence, rehashed source mutation,
immutable IDs, tamper detection, exact availability lineage, and proof that
the service uses neither MT5 nor price/outcome/model paths.

### Canonical generated protocol

`data/research_protocols/xauusd/cross_asset_collection/`
`icmarkets-xauusd-cross-asset-collection-v1-20260803-01`

The protocol contains rules and hashes only. It authorizes building a raw M1
collector but explicitly blocks feature joining, fold assignment, targets,
training, P&L, shadow mode, and orders until the raw quality/roll gate passes.

## Cross-asset raw M1 collector files (3 August 2026)

### `src/trading_app/schemas.py`

- `BrokerSymbolMetadata.start_time` and `.expiration_time` hold safe,
  broker-reported UTC contract boundaries without account identifiers.
- `MarketBar.source_time_raw` retains the original MT5 time field alongside
  the normalized UTC bar time.

### `src/trading_app/mt5_gateway/real.py`

- `MT5ReadOnlyGateway.list_symbol_metadata()` converts MT5 `start_time` and
  `expiration_time` epochs into optional aware UTC datetimes.
- `MT5ReadOnlyGateway.get_bars_range()` performs a read-only native-timeframe
  request, normalizes server time, and restores a previously hidden symbol.
- `_bar_from_row()` records the original MT5 bar epoch in
  `MarketBar.source_time_raw` for timestamp auditing.
- `_optional_epoch_attr()` treats absent/nonpositive contract epochs as missing
  rather than inventing dates.

### `src/trading_app/research/cross_asset_availability.py`

- `_symbol_record()` includes safe contract start/expiration timestamps in the
  metadata-only availability evidence.

### `src/trading_app/data_storage/cross_asset_m1.py`

- `prepare_cross_asset_collection()` creates or verifies the exact immutable
  request bound to one collection ID.
- `write_cross_asset_m1_chunk()` atomically writes one symbol and seven-day
  interval to `bars_m1.jsonl.gz` plus a manifest; symbol mixing and non-M1 rows
  are rejected.
- `load_cross_asset_m1_chunk()` verifies path, SHA-256, and closed safety flags
  before an existing chunk can be resumed.
- `scan_cross_asset_collection()` hash-verifies all saved chunks.
- `write_cross_asset_progress()` writes `collection_report.json` with expected,
  saved, remaining, bar-count, quality, symbol, and failure summaries.
- `_bar_record()` persists normalized UTC boundaries, retrieval time, original
  MT5 source time, OHLC, volume, spread, and non-tradeable context role.

### `src/trading_app/services/mt5_cross_asset_m1.py`

- `collect_cross_asset_m1()` verifies the protocol and IC Markets Standard demo
  identity, requires futures contract dates, resumes verified chunks, and caps
  how many new requests one invocation may attempt.
- `_collect_one()` converts a successful MT5 range to one immutable chunk and
  records unavailable/failed requests without fabricating rows.
- `_metadata_by_symbol()` rejects missing aliases and futures without contract
  start/expiration metadata before bar requests.
- `cross_asset_collection_status()` refreshes hash-verified progress without
  opening MT5.
- `main()` exposes `collect` and `status`. The module has no order method.

### Tests

- `tests/test_cross_asset_m1.py` covers compressed persistence, raw timestamps,
  symbol-mixing rejection, tamper detection, bounded resumption, offline status,
  unavailable history, missing expiry, and no order path.
- `tests/test_real_mt5_gateway.py` covers safe contract timestamps and original
  source bar time in the real MT5 wrapper.

### Generated collection location

`data/raw/mt5/xauusd/cross_asset_context/<collection-id>` contains
`request.json`, per-symbol chunks, and `collection_report.json`. No canonical
real collection was created by the implementation; the operator runs the first
capped six-request smoke batch.

## Cross-asset futures inventory files (6 August 2026)

### `src/trading_app/research/cross_asset_contract_inventory.py`

- `contract_root()` recognizes only exact `DXY`, `UST10Y`, and `UST30Y` roots
  with valid delimiters; lookalike prefixes are excluded.
- `build_contract_inventory()` converts safe symbol metadata into contract rows
  and family summaries for the locked development interval.
- `_family_summary()` merges metadata date intervals and reports whether a
  potential chain covers the interval. It explicitly leaves bar-history and
  trading-day overlap verification false.

### `src/trading_app/data_storage/cross_asset_contract_inventories.py`

- `write_contract_inventory()` writes an atomic immutable metadata-only bundle
  containing `request.json`, `contracts.jsonl`, `report.json`, and
  `manifest.json`.
- `load_contract_inventory()` checks safe relative paths, SHA-256 hashes,
  identity, and no-price/no-target/no-training/no-order flags.
- `_reject_prices()` prevents OHLC/bid/ask/last values from entering this
  catalog artifact.

### `src/trading_app/services/mt5_cross_asset_contract_inventory.py`

- `inventory_mt5_cross_asset_contracts()` verifies IC Markets Standard demo
  configuration and the locked protocol, reads `list_symbol_metadata()`, builds
  the inventory, and writes it without calling bar or tick history.
- `_identity_record()` retains only safe demo server/company/currency/mode
  fields and explicitly excludes account login and name.
- `main()` exposes the metadata-only VS Code PowerShell command and prints each
  futures root's status.

### Updated collector diagnostics

- `data_storage.cross_asset_m1.write_cross_asset_progress()` now preserves the
  most recent run result when `status` refreshes totals.
- `services.mt5_cross_asset_m1.collect_cross_asset_m1()` writes a durable
  `COLLECTION_PREFLIGHT` failure before re-raising initialization, identity,
  symbol, or futures-metadata errors.

### Tests

- `tests/test_cross_asset_contract_inventory.py` covers exact root matching,
  complete and incomplete metadata chains, no-price service behavior, immutable
  hashes, tamper detection, and no order path.
- `tests/test_cross_asset_m1.py` now proves both successful and failed last-run
  diagnostics survive an offline `status` refresh.

### Generated artifact location

`data/research/xauusd/cross_asset_contract_inventory/<inventory-id>`.

No real inventory artifact was created during implementation because the local
MT5 terminal was closed.

## Hybrid cross-asset source protocol files (6 August 2026)

### `src/trading_app/research/cross_asset_hybrid_protocol.py`

- `build_hybrid_context_protocol()` converts verified source evidence into one
  exact, immutable collection-only contract.
- It requires FRED `DTWEXBGS` and `DGS10`, allows `DGS2` and `DFII10` as
  auxiliary slow context, and requires MT5 `XAGUSD` and `US500` with `US30` as
  auxiliary intraday context.
- It records the rejected `DXY_U6`/`UST10Y_U6`/`UST30Y_U6` futures route and
  forbids contract splicing.
- `validate_hybrid_context_protocol()` recalculates the content hash and
  enforces chronology, source roles, quality gates, and sealed capabilities.

### `src/trading_app/data_storage/cross_asset_hybrid_protocols.py`

- `write_hybrid_context_protocol()` writes immutable `protocol.json` and
  `manifest.json` files atomically.
- `load_hybrid_context_protocol()` verifies safe paths, SHA-256, protocol
  identity, content integrity, and no-training/no-order flags before returning
  the contract.

### `src/trading_app/services/lock_cross_asset_hybrid_protocol.py`

- `lock_cross_asset_hybrid_protocol()` verifies the real futures inventory,
  corrected MT5 availability evidence, and point-in-time FRED vintage snapshot,
  then writes the hybrid protocol.
- `_load_fred_evidence()` verifies artifact hashes and metadata without reading
  FRED observation values.
- `main()` exposes the offline protocol-lock command. It does not initialize
  MT5, download data, train a model, calculate P&L, or expose order functions.

### `tests/test_cross_asset_hybrid_protocol.py`

- Covers exact source roles, futures-route rejection, chronology and safety
  flags, mutation rejection, evidence-hash binding, storage tamper detection,
  and absence of MT5/network/order behavior.

### Generated evidence and protocol locations

- Real inventory: `data/research/xauusd/cross_asset_contract_inventory/`
  `icmarkets-xauusd-contract-inventory-20260806-01`.
- Locked protocol: `data/research_protocols/xauusd/cross_asset_hybrid/`
  `icmarkets-xauusd-hybrid-context-v1-20260806-01`.

The generated artifacts are ignored research data, not Git-tracked source
files. The inventory result is
`HISTORICAL_CONTRACT_CHAIN_NOT_DISCOVERED`; the protocol status is
`LOCKED_HYBRID_COLLECTION_ONLY_QUALITY_AUDIT_REQUIRED`.

## Hybrid MT5 collection and quality files (6 August 2026)

### `src/trading_app/services/mt5_hybrid_context_m1.py`

- `collect_hybrid_context_m1()` collects only XAGUSD, US500, and US30 from the
  locked protocol in resumable seven-day M1 chunks.
- `_locked_mt5_sources()` converts protocol source roles to collection fields
  and fails if another symbol appears or a context symbol becomes tradeable.
- `hybrid_context_collection_status()` performs an offline hash-verified
  progress refresh.
- `main()` provides `collect` and `status`; the module contains no order path.

### `src/trading_app/research/hybrid_context_quality.py`

- `analyze_hybrid_chunk()` validates one symbol's M1 chronology, measures gaps
  and UTC-session counts, and derives only complete M5/M15/H1 buckets.
- `build_hybrid_quality_report()` calculates per-symbol chunk coverage and the
  common XAUUSD/XAGUSD/US500 trading-day count against frozen gates.
- A partial collection always returns
  `PARTIAL_COLLECTION_QUALITY_NOT_DECIDABLE`; thresholds cannot be relaxed after
  seeing results.

### `src/trading_app/data_storage/hybrid_context_quality.py`

- `load_verified_hybrid_chunk()` verifies the raw gzip hash, protocol identity,
  symbol identity, chunk identity, and non-tradeable row flag.
- `write_hybrid_quality_artifact()` writes immutable derived M5/M15/H1 gzip
  files plus request, report, per-chunk manifests, and top-level hashes.
- `load_hybrid_quality_artifact()` verifies all stored hashes and sealed
  training/trading capabilities.

### `src/trading_app/services/hybrid_context_quality_audit.py`

- `audit_hybrid_context_quality()` binds the hybrid collection to the existing
  native XAUUSD M1 request and chunk hashes, performs a memory-bounded two-pass
  audit, and persists the result.
- `_xauusd_days()` opens only the hash-verified XAUUSD price source and extracts
  UTC trading dates; it does not open labels, targets, outcomes, or models.
- `_compact()` discards price arrays after the report summary pass so full
  history does not remain in RAM.

### `tests/test_hybrid_context_collection_quality.py`

- Proves only the three permitted symbols are requested, status is offline and
  resumable, partial data cannot pass, complete higher-timeframe buckets are
  written, tampering is detected, and no order method exists.

### Generated artifacts

- Raw resumable collection:
  `data/raw/mt5/xauusd/cross_asset_context/`
  `icmarkets-xauusd-hybrid-m1-development-01`.
- Immutable partial audit:
  `data/research/xauusd/hybrid_context_quality/`
  `icmarkets-xauusd-hybrid-quality-smoke-20260806-01`.

Generated market-data and audit artifacts are ignored by Git. The source code
does not persist broker login, account number, password, or API key.

## Hybrid FRED point-in-time audit files (7 August 2026)

### `src/trading_app/research/hybrid_fred_asof.py`

- `audit_hybrid_fred_asof()` uses leakage-safe as-of selection at each ordered
  checkpoint and measures strict availability separately from maximum-age
  freshness.
- Required-series coverage controls the gate; auxiliary-series failures are
  reported but cannot silently change the frozen decision.
- Reports observation dates, age ranges, and counts only. It does not return or
  persist selected macro values.

### `src/trading_app/data_storage/hybrid_fred_asof.py`

- `write_hybrid_fred_asof_audit()` atomically writes immutable `request.json`,
  `report.json`, and `manifest.json` files.
- `load_hybrid_fred_asof_audit()` verifies both hashes and every sealed
  target/outcome/training/P&L/shadow/order capability.
- `sha256_file()` exposes the same streaming hash implementation for binding
  source artifacts.

### `src/trading_app/services/hybrid_fred_asof_audit.py`

- `run_hybrid_fred_asof_audit()` requires a passed full MT5 quality artifact,
  verifies the exact locked FRED snapshot, reconstructs common trading dates,
  applies the eight-day freshness contract, and writes the decision.
- `_common_checkpoints()` reads hash-verified XAUUSD, XAGUSD, and US500 M1 bars
  and uses the earliest XAUUSD bar per common date as the checkpoint.
- `main()` prints per-series availability/freshness without printing values.

### `tests/test_hybrid_fred_asof_audit.py`

- Covers fresh and stale required data, passed-MT5 evidence binding, no value
  persistence, immutable output, tamper detection, no training, and no orders.

### Generated artifact

`data/research/xauusd/hybrid_fred_asof/`
`icmarkets-xauusd-hybrid-fred-asof-20260807-01`.

The artifact status is
`FRED_ASOF_QUALITY_GATE_FAILED_STOP_BEFORE_FEATURE_JOIN`. It preserves the real
v1 failure and cannot be overwritten by a later source formulation.

## Hybrid source protocol v2 files (7 August 2026)

### `src/trading_app/research/hybrid_source_protocol_v2.py`

- `build_hybrid_source_protocol_v2()` validates the v1 source failure, passed
  MT5 quality, complete DGS10 freshness, and slower DTWEXBGS cadence before
  assigning new source roles.
- `validate_hybrid_source_protocol_v2()` enforces exact required sources,
  unchanged eight-day DTWEXBGS eligibility, explicit stale-to-missing behavior,
  no stale forward fill, no intraday dollar trigger, and sealed outcomes.
- `_validate_evidence()` ensures v2 is based only on source-quality evidence and
  cannot be created if DGS10 or strict chronology failed.

### `src/trading_app/data_storage/hybrid_source_protocols_v2.py`

- `write_hybrid_source_protocol_v2()` writes immutable `protocol.json` and
  `manifest.json` files atomically.
- `load_hybrid_source_protocol_v2()` verifies storage hash, protocol content
  hash, identity, and no-feature/no-training/no-P&L/no-order flags.

### `src/trading_app/services/lock_hybrid_source_protocol_v2.py`

- `lock_hybrid_source_protocol_v2()` loads and hash-binds the canonical v1
  protocol, full MT5 quality artifact, and v1 FRED audit.
- `main()` exposes the offline lock command and prints required sources and the
  explicit DTWEXBGS stale-data action.
- The service opens no raw prices, macro values, targets, or outcomes.

### `tests/test_hybrid_source_protocol_v2.py`

- Covers exact source roles, unchanged freshness, stale-to-missing behavior,
  DGS10 evidence rejection, protocol mutation, storage tampering, no training,
  and no orders.

### Generated artifact

`data/research_protocols/xauusd/hybrid_source_v2/`
`icmarkets-xauusd-hybrid-source-v2-20260807-01`.

The artifact status is `LOCKED_V2_SOURCE_QUALITY_PASSED_FEATURE_BUILD_ONLY`.
This authorizes a feature-quality build, not model training or trading.

## Paired hybrid feature files (7 August 2026)

### `src/trading_app/research/hybrid_features.py`

- `ContextBar.completed_at` converts each M5/M15/H1 start into the earliest
  checkpoint at which that complete bar is legal to use.
- `CompletedBarAsOf.latest()` performs a single-pass backward-as-of market join
  and rejects duplicate or backward context chronology.
- `_MacroSeriesState.history()` makes only FRED versions whose `available_at`
  has passed visible at a checkpoint.
- `generate_paired_hybrid_rows()` preserves the exact existing XAUUSD control
  mapping and adds a separate hybrid context mapping at the same checkpoint.
- `_add_market_features()` writes availability/staleness/age plus normalized
  return, range, body, volume, and spread fields only while a bar is fresh.
- `_add_macro_features()` measures freshness from economic observation date,
  not revision date, and nulls values older than eight days.
- `hybrid_context_feature_names()` fixes the ordered 98-feature treatment
  extension so accidental schema drift fails.

### `src/trading_app/data_storage/hybrid_features.py`

- `iter_verified_base_feature_rows()` verifies the existing XAUUSD request and
  gzip hashes, then streams its 51-feature rows.
- `derived_context_bar_iterators()` verifies every derived manifest and bar
  hash before creating chronological XAGUSD/US500/US30 streams.
- `write_paired_hybrid_feature_dataset()` writes immutable request, compressed
  rows, quality report, hashes, schemas, and sealed capability flags.
- `load_paired_hybrid_feature_dataset()` detects tampering without opening
  labels or outcomes.

### `src/trading_app/services/hybrid_feature_dataset.py`

- `build_hybrid_feature_dataset()` hash-binds the v2 protocol, XAUUSD base
  features, full MT5 context quality, preserved v1 FRED audit, and exact FRED
  snapshot, then streams the paired join.
- `_validate_bindings()` rejects source substitution, failed MT5 quality,
  incorrect FRED evidence, trained inputs, or order-enabled inputs. It reads
  the hash-bound legacy XAUUSD `request.json` for safety flags because the
  older manifest predates those fields.
- `main()` exposes the offline command and prints row/feature counts and sealed
  outcome/training/order status.

### `tests/test_hybrid_feature_dataset.py`

- Proves incomplete future bars and future macro revisions are excluded.
- Proves stale market/macro values become null with explicit age/flags.
- Regresses the rule that a recent revision cannot make an old observation
  fresh.
- Covers non-chronological input rejection, legacy safety metadata, immutable
  output, tamper detection, no training, and no orders.

### Generated artifact

`data/features/xauusd/hybrid_context/`
`icmarkets-xauusd-hybrid-features-v2-20260807-01`.

The generated dataset is ignored by Git. It has 636,670 rows, 562 dates, 51
control features, 98 added context features, and status
`PAIRED_FEATURE_QUALITY_PASSED_ABLATION_LOCK_ALLOWED`. It contains no targets,
outcomes, TEST/holdout/prospective outcomes, model, P&L, or order capability.

## Paired hybrid ablation protocol files (7 August 2026)

### `src/trading_app/research/hybrid_ablation_protocol.py`

- `build_hybrid_ablation_protocol()` freezes the 50-feature price control,
  148-feature treatment, shared target contract, Standard-account costs, five
  chronological folds, nested calibration, fixed boosted model budget, paired
  metrics, rejection gates, and no-trading safety state.
- `validate_hybrid_ablation_protocol()` rejects altered feature counts/order,
  unpaired rows/targets, one-sided direction scope, fold changes, nonzero
  Standard commission, unequal search budgets, result-driven threshold rescue,
  unsafe capability flags, or content-hash changes.
- `FOLDS`, `SIDES`, and `HORIZONS` are the canonical frozen experiment axes.

### `src/trading_app/data_storage/hybrid_ablation_protocols.py`

- `write_hybrid_ablation_protocol()` writes `protocol.json` and
  `manifest.json` atomically and refuses protocol-ID reuse.
- `load_hybrid_ablation_protocol()` verifies the storage hash, internal content
  hash, identity, and every target/outcome/training/P&L/shadow/order seal.

### `src/trading_app/services/lock_hybrid_ablation_protocol.py`

- `lock_hybrid_ablation_protocol()` verifies the real paired feature artifact,
  binds its exact hashes and metadata, and writes the rulebook without opening
  compressed feature rows.
- `_validate_feature_source()` requires passed feature quality, identical
  control/treatment checkpoints, the unchanged treatment definition, and safe
  provenance.
- `main()` exposes the offline lock command and prints folds, feature counts,
  and sealed capabilities.

### `tests/test_hybrid_ablation_protocol.py`

- Covers the exact 50/148 paired design, LONG/SHORT 15/60/240 forecast-first
  scope, five folds, M1-screening limitations, mutation rejection, insufficient
  source rejection, immutable storage, tamper detection, real-service source
  binding, unsafe-source rejection, no training, and no orders.

### Generated artifact

`data/research_protocols/xauusd/hybrid_ablation/`
`icmarkets-xauusd-hybrid-ablation-v1-20260807-01`.

The generated protocol is ignored by Git. Its status is
`LOCKED_BEFORE_PAIRED_HYBRID_ABLATION`; it contains no feature rows, targets,
outcomes, trained model, P&L, trade plan, shadow action, or order path.

## Paired M1 path-screening target files (7 August 2026)

### `src/trading_app/research/hybrid_ablation_targets.py`

- `HybridTargetStats` collects selection, censor, class, month/session, and
  fold-support counts without retaining all rows in memory.
- `M1PathCursor` streams chronological M1 bars and keeps only the bounded
  future window required by the current checkpoint.
- `generate_hybrid_ablation_target_rows()` selects UTC five-minute/base-OK
  checkpoints and emits one target record shared by both experiment arms.
- `_build_horizon_target()` enforces the broker-local closure rule, exact M1
  continuity, past-only range scaling, and fold roles for 15/60/240 minutes.
- `_side_target()` calculates LONG and SHORT independently using recorded BID
  OHLC, spreads, one-tick slippage per side, and zero Standard commission.
- `_fold_roles()` excludes labels whose future path crosses a frozen boundary.

### `src/trading_app/data_storage/hybrid_features.py`

- `iter_verified_paired_hybrid_rows()` now verifies request, quality, and gzip
  hashes, enforces strict checkpoint chronology, and streams the 636,670-row
  paired artifact for downstream target/model joins.

### `src/trading_app/data_storage/hybrid_ablation_targets.py`

- `write_hybrid_ablation_target_dataset()` atomically writes compressed shared
  rows, request, quality report, hashes, and capability flags.
- `build_hybrid_target_quality_report()` reports path completeness, censor
  causes, binary class balance, month/session coverage, and each frozen fold's
  minimum support.
- `load_hybrid_ablation_target_dataset()` detects tampering and rejects any
  unexpected TEST/holdout/prospective/training/P&L/trading capability.
- `iter_verified_hybrid_ablation_targets()` is the hash-verified stream the
  later paired model runner will consume.

### `src/trading_app/services/hybrid_ablation_target_dataset.py`

- `build_hybrid_ablation_target_dataset()` binds the exact locked protocol,
  paired feature manifest, IC Markets M1 request, all 24 chunk manifests, point
  and tick size before target construction.
- `_validate_sources()` rejects broker/account/symbol/time normalization,
  chunk-quality, identity, hash, point, or tick-size drift.
- `_iter_verified_m1()` delegates every raw chunk and bar-file hash check to
  the existing typed M1 loader.
- `main()` exposes the offline build and prints completeness plus sealed-state
  flags; it has no MT5 initialization or order path.

### `tests/test_hybrid_ablation_target_dataset.py`

- Covers independent LONG/SHORT outcomes on one shared path, recorded spread
  and slippage behavior, missing-minute and scheduled-closure censoring,
  fold-boundary purging, immutable storage, tamper detection, no training, and
  no orders.

### Generated artifact

`data/features/xauusd/hybrid_ablation_targets/`
`icmarkets-xauusd-hybrid-ablation-targets-v1-20260807-01`.

The ignored artifact contains 104,121 selected checkpoints on 464 dates. Its
status is `PAIRED_M1_TARGET_QUALITY_PASSED_MODEL_FIT_ALLOWED`; it contains
development screening targets but no trained model, TEST/holdout/prospective
outcome access, P&L, trade plan, shadow action, or order capability.

## Paired hybrid model-ablation files (7 August 2026)

### `src/trading_app/research/calibrated_path_forecast.py`

- The partition guards now permit `NaN` model inputs because scikit-learn
  histogram gradient boosting handles missing values natively. Infinity and
  invalid targets still fail closed. This preserves the locked stale-to-null
  context policy instead of inventing an imputation value.
- `fit_calibrated_binary_candidates()` and `fit_calibrated_regression()` remain
  the single reused implementation for rank fitting, later-TRAIN calibration,
  metrics, and absolute gates.

### `src/trading_app/research/hybrid_ablation_models.py`

- `selected_binary_metrics()` retrieves only the weighting variant selected
  on later TRAIN.
- `paired_binary_checks()` compares treatment against control on AUC, Brier,
  and log loss while also requiring treatment absolute gates.
- `paired_regression_checks()` compares normalized treatment/control MAE while
  retaining treatment absolute magnitude gates.
- `summarize_side_horizon()` applies the frozen four-of-five plus final-two
  package rule.
- `summarize_branch()` requires at least one passed LONG and SHORT package.

### `src/trading_app/data_storage/hybrid_ablation_model_artifacts.py`

- `load_or_write_work_unit()` writes one atomic hash-bound result per
  arm/fold/side/horizon/target and safely resumes it after interruption.
- `write_hybrid_ablation_model_artifact()` writes immutable request, report,
  hashes, and sealed capabilities without serializing a rejected model.
- `load_hybrid_ablation_model_artifact()` verifies report/request integrity and
  all TEST/holdout/prospective/P&L/shadow/order seals.
- `binding_hash()` ties every resumable unit to the exact protocol and source
  artifacts.

### `src/trading_app/services/hybrid_ablation_model_research.py`

- `LoadedPairedAblationData` stores one float32 treatment matrix; the control
  is a view of its first 50 columns, guaranteeing identical rows.
- `load_paired_ablation_data()` streams exact hash-verified feature/target
  joins, preserves context nulls as `NaN`, and keeps censored horizons out of
  all fit/evaluation roles.
- `_nested_masks()` creates chronological rank-fit, later-TRAIN calibration,
  and validation masks with a horizon-sized purge.
- `_fit_all_groups()` executes/resumes the 300 frozen work units and constructs
  paired fold/package reports.
- `_validate_bindings()` rejects altered protocols, features, targets, quality
  status, or unsafe trained inputs.
- `run_hybrid_ablation_model_research()` writes the final non-trading research
  conclusion; `main()` exposes the offline command.

### `tests/test_hybrid_ablation_model_research.py`

- Covers absolute-plus-paired binary/regression gates, final-two package and
  two-sided branch rules, native `NaN` model handling, exact checkpoint joins,
  censored role exclusion, nested-boundary purge, resumable work hashes,
  immutable final reports, and sealed trading capabilities.

### Generated artifact

`data/models/xauusd/hybrid_ablation/`
`icmarkets-xauusd-hybrid-ablation-model-v1-20260807-01`.

The ignored artifact status is
`HYBRID_CONTEXT_ABLATION_REJECTED_ON_DEVELOPMENT`. It stores metrics and the
research conclusion, not a deployable model. No LONG or SHORT package passed;
TEST, holdout, prospective outcomes, P&L, trade plans, shadow mode, and orders
remain closed.

## End-to-end decision research-reset files (9 August 2026)

### `src/trading_app/research/end_to_end_decision_protocol.py`

- `build_end_to_end_decision_protocol()` freezes the corrected blueprint-aligned
  research design: M5 flat scans, M1 open-position supervision, independent LONG
  and SHORT forecasts, path distributions, dynamic geometry, specialist models,
  meta-policy, deterministic risk, lifecycle actions, chronology, and economic
  success requirements.
- `validate_end_to_end_decision_protocol()` prevents the design from being
  mutated into fixed-horizon exits, mandatory higher-timeframe alignment,
  post-result rescue, premature training, or trading authorization.
- `ACTIONS`, `SIDES`, and `PATH_HORIZONS_MINUTES` define the shared action and
  path representation used by the next dataset contract.

### `src/trading_app/data_storage/end_to_end_decision_protocols.py`

- `write_end_to_end_decision_protocol()` atomically writes `protocol.json` and
  `manifest.json`, refuses overwrite, and records immutable hashes.
- `load_end_to_end_decision_protocol()` verifies the stored file, internal
  content hash, protocol identity, and every sealed evidence/trading flag.

### `src/trading_app/services/lock_end_to_end_decision_protocol.py`

- `lock_end_to_end_decision_protocol()` uses the verified rejected hybrid model
  artifact and authoritative blueprint as hash-bound inputs to the reset.
- `_validate_rejected_result()` requires the exact rejected status, no passed
  LONG/SHORT package, and closed TEST/holdout/prospective/P&L/shadow/order flags.
- `main()` exposes the offline lock command and prints the only authorized next
  action.

### `tests/test_end_to_end_decision_protocol.py`

- Tests the complete two-sided dynamic contract, M5/M1 clocks, non-mandatory
  higher-timeframe context, dynamic lifecycle, forbidden forced exits,
  post-result-rescue rejection, immutable storage/tamper detection, real-service
  binding shape, and unsafe-prior-artifact rejection.

### Generated artifact

`data/research_protocols/xauusd/end_to_end_decision/`
`icmarkets-xauusd-end-to-end-reset-v1-20260809-01`.

This ignored artifact is a no-training design lock. It contains no market rows,
targets, models, P&L, shadow decisions, credentials, or orders.

## Decision-episode dataset-contract files (10 August 2026)

### `src/trading_app/research/decision_episode_contract.py`

- `build_decision_episode_contract()` defines flat M5 decisions, side-correct
  bid/ask prices, past-only geometry, WAIT probes, multi-horizon entry paths,
  M1 supervision rows, censoring, walk-forward chronology, broker costs, quality
  gates, and the next no-target capacity audit.
- `validate_decision_episode_contract()` protects the Standard zero-commission
  rule, LONG/SHORT executable sides, fixed geometry inventory, non-forced target
  zones, no-hindsight labels/actions, development-only historical role, sealed
  prospective evidence, and no-training boundary.
- `SIDES`, `ENTRY_HORIZONS_MINUTES`, `SUPERVISION_HORIZONS_MINUTES`,
  `STOP_GEOMETRIES`, and `WAIT_PROBES` are the frozen shared inventories.

### `src/trading_app/data_storage/decision_episode_contracts.py`

- `write_decision_episode_contract()` writes immutable `contract.json` and
  `manifest.json` atomically and refuses an existing contract ID.
- `load_decision_episode_contract()` verifies the file hash, identity, internal
  contract hash, and all source/target/model/trading safety seals.

### `src/trading_app/services/lock_decision_episode_contract.py`

- `lock_decision_episode_contract()` loads and hash-verifies the end-to-end reset,
  binds both reset files and the internal reset hash, and writes the new contract
  without reading source data.
- `_validate_reset()` requires the exact reset status/next action and rejects any
  opened target, later-evidence, model, P&L, shadow, MT5, or order flag.
- `main()` exposes the offline lock command.

### `tests/test_decision_episode_contract.py`

- Covers M5/M1 row clocks, correct LONG/SHORT bid/ask sides, frozen geometries,
  entry horizons, zero Standard commission, non-forced exits, no hindsight
  supervision action, inspected-history chronology, premature-training rejection,
  immutable storage/tamper detection, reset binding, and unsafe reset rejection.

### Generated artifact

`data/research_protocols/xauusd/decision_episode_contract/`
`icmarkets-xauusd-decision-episode-contract-v1-20260810-01`.

The ignored artifact contains only the hash-bound contract and manifest. It has
no source prices, labels, trained model, P&L, credentials, or order operation.

## Decision-episode source-capacity files (10 August 2026)

### `src/trading_app/research/decision_episode_capacity.py`

- `extract_bar_start_time()` extracts and validates only the UTC timestamp token
  from an M1 JSONL line, so OHLC/spread values remain unopened.
- `analyze_timestamp_capacity()` derives eligible M5 checkpoints, hourly seeds,
  monthly/fold capacity, forward-path completeness, closure/gap censor classes,
  tick overlap, supervision upper bounds, and pass/fail gates from timestamps.
- `CAPACITY_GATES` freezes the minimum sample, fold, fidelity, and 2-240-minute
  completeness requirements; 1,440 minutes is diagnostic only.

### `src/trading_app/data_storage/decision_episode_capacity_artifacts.py`

- `write_decision_episode_capacity_artifact()` atomically writes immutable
  request, report, and manifest files with SHA-256 hashes and safety flags.
- `load_decision_episode_capacity_artifact()` checks identity, file hashes, and
  all no-target/no-training/no-trading invariants before returning an artifact.

### `src/trading_app/services/decision_episode_capacity_audit.py`

- `run_decision_episode_capacity_audit()` verifies the locked episode contract,
  IC Markets Standard source requests, M1 timestamps, and tick metadata before
  writing a capacity decision.
- `_scan_m1_timestamps()` verifies source manifests and bar-file hashes while
  extracting no price fields.
- `_scan_tick_metadata()` hash-verifies compressed payloads but opens no tick
  records; `_verified_tick_request()` verifies the request content hash.
- `main()` exposes the offline command and prints counts plus safety seals.

### `tests/test_decision_episode_capacity_audit.py`

- Tests timestamp-only extraction, chronology/alignment failures, checkpoint and
  horizon counts, tick overlap, immutable storage/tamper detection, and a full
  synthetic service run that deliberately uses nonnumeric unopened price text.

### Generated artifact

`data/research/xauusd/decision_episode_capacity/`
`icmarkets-xauusd-decision-episode-capacity-v1-20260810-02`.

This ignored artifact records source capacity only. It contains no decoded
prices, target values, trained model, P&L, credentials, MT5 session, or order.

## Graph-first plan-refinement documentation (12 August 2026)

No runtime, test, configuration, generated-data, or `.env.example` file was
added by this refinement.

- `docs/current_project_handoff.md` records the current state, agreed causal
  price-action registry, unchanged safety boundary, and exact next gate.
- `docs/xauusd_research_plan.md` records the graph-first hypothesis, controlled
  starter families, pattern-representation rule, ablation order, explicit
  deferrals, and the fact that no revised model has yet been trained.
- `docs/project_commands.md` records that this planning step adds no operator
  command and that the development-build protocol command is not implemented.
- `docs/project_file_map.md` records this documentation-only scope so a future
  task does not mistake the discussion for implemented feature code.

The authoritative blueprint already requires compact feature families,
multi-scale swings with confirmation delays, support/resistance, equal highs and
lows, breakouts/retests, technical transformations, chronology, and ablation.
Therefore `docs/trading_system_blueprint.tex` was reviewed but not changed.

## Setup-layer plan-refinement documentation (12 August 2026)

The same four documentation files now also preserve the combined architecture:

- `docs/current_project_handoff.md` records setup families, lifecycle states,
  broad-model coexistence, distributional forecasts, and the unchanged next gate;
- `docs/xauusd_research_plan.md` records causal setup definitions, probabilistic
  regime context, required ablations, and why TP-before-SL remains only one
  specialist diagnostic;
- `docs/project_commands.md` records that no operator command exists for this
  documentation-only refinement;
- `docs/project_file_map.md` prevents future tasks from mistaking the setup layer
  for implemented runtime code.

No runtime module, test, `.env.example`, generated dataset, model artifact, or
immutable protocol was changed by this step. The blueprint was again left
unchanged because its specialist/meta-policy, `WAIT`, path, and dynamic-risk
sections already authorize this combined design.


Private local October 23 audit note (exclude from publication): Private diagnostic artifact: `data/p2/reports/extra_link_rejection_20261023.json` records message 18209 linking rejection and an isolated saved-sequence reproduction; no new runtime files. See current_project_handoff.md for evidence.


October26 private diagnostic: `data/p2/reports/signal_audit_20261026/report.json` contains saved message decisions, today native attempts and management confirmations. No new runtime module.


<!-- management-unsent-20261030-start -->
## October 30: unsent SL/TP repair files

- p2/demo/management_execution.py:check_send_time distinguishes pre-send expiry
  and stale quote; automatic runner can retry a proven unsent check.
- p2/demo/native_broker.py:records NOT_SENT proof before continuing, bounded
  refresh attempts, preserves uncertain sends and original risk/deadline checks.
- p2/demo/management_retry.py:revalidates ownership and supersession for no-send
  records as well as explicit broker rejections.
- p2/demo/provisional.py:records both detail-allocation outcomes and preserves
  aliases after a known-unsent timing rejection.
- tests/test_p2_management_unsent.py:12 native adapter timing/failure tests.
- tests/test_p2_management_unsent_stream.py:9 full-controller BUY/SELL streams.
- docs/p2_management_unsent_recovery.md:behavior,184 distinct test results,
  unchanged settings, saved-incident recovery and deployment limitations.

Runtime paths above are under src/trading_app. Private test evidence remains
under data/p2/reports/management_unsent_20261030, outside Git.
<!-- management-unsent-20261030-end -->


## Product UI — November 5, 2026
Product UI: web/portal/navigation.py shared navigation; tables.py SQL paging and URL state; options.py scoped AJAX choices; static/portal/panel.css and panel.js custom shell/widgets; test_tables.py large-data/tenant tests.

New product files: trading/catalogue.py and product_brokers CLI implement owner database catalogue; operations/host_setup.py and product_host_setup CLI implement named machines without changing existing limits; operations/test_existing_enrollment.py covers in-place terminal adoption. Portal broker_catalogue/host_setup templates share panel_base/sidebar.

November5 product UI continuation: `web/portal/tables.py` supports independent prefixed SQL page state; `web/portal/options.py` provides scoped AJAX options. `web/operations/setup_status.py` builds read-only account setup inventory; `product_setup_status.py` exposes the same service via CLI; `portal/setup_status.html` renders owner next-step links. `operations/test_setup_status.py`, `billing/test_payment_paging.py`, `portal/test_tables.py` cover bounded retrieval, tenant isolation and no activation. `docs/product_project_start_commands.md` is the short product start/status guide.

Product credential setup: web/operations/account_credentials.py and management/commands/product_account_credential.py create/reuse exact single-account encrypted keys without exposing secrets. tests cover idempotency, wrong/shared scope, running/unverified account rejection and browser creation. Product account_adapter.py explicitly binds bounded multi-child groups and preserves registered IC Markets identity while selecting its canonical execution profile; account_launcher.py applies that profile. Root adapter/controller tests exercise three-group capacity and follow-up instructions.


November5 product-only transport files:
- web/operations/gateway_tls.py: encrypted localhost TLS material, configuration inspection and loopback gateway.
- web/operations/management/commands/product_gateway_tls.py: init/status/serve operator commands.
- web/operations/test_gateway_tls.py: real TLS trusted/untrusted/wrong-host and protected-key regression tests.
- src/trading_app/p2/demo/account_authorization_client.py: mandatory verified TLS with optional explicit product CA, no insecure fallback.
- web/operations/account_supervisor.py: forwards only the configured product CA path to isolated account workers.

- src/trading_app/services/p2_product_collector.py: login-only action authenticates a separate product session, always disconnects, never starts collection or orders.
- tests/test_p2_product_collector_login.py: separate session, disconnect-on-failure and required transport regressions.


## Product Studio UI replacement - November 5

- web/portal/static/portal/panel.css: shared graphite/violet panel, compact forms/controls/tables, responsive navigation.
- web/portal/static/portal/maintenance.css and web/templates/admin/: maintenance admin shell, table serials and matching appearance; Django permissions retained.
- web/portal/templatetags/presentation.py: continuous display row numbers for product and maintenance lists.
- web/portal/tables.py: SQL paging defaults/minimum 10; 25/50/100 optional.
- web/portal/templates/portal/workspace.html and views.py: overview preview/composition, shared page rendering and paged host directory.
- web/portal/test_tables.py and test_browser.py: serials, table limits, layout width and 11-route/three-viewport browser matrix.
- docs/product_ui_redesign_v2.md: design scope, phases and test results.


## Reference-led panel components (November 5)

- web/portal/static/portal/themes.css: Glacier blue and saved original reference
  graphite/lime tokens; source values/provenance documented in product_ui_reference_redesign.md.
- web/portal/static/portal/theme.js: allowlisted browser theme preference and
  accessible appearance controls, with storage failure fallback; no API calls.
- web/portal/static/portal/panel.css: inset shell, bordered row cards, custom
  fields/selects/calendar, separate filter/pagination surfaces and responsive layout.
- web/portal/templates/portal/icons.html: local SVG navigation icons, no external requests.
- panel_header.html/sidebar.html/mobile_navigation.html: shared panel navigation.
- panel.js/page_size.html: progressive 10/25/50/100 chips with native fallback.
- maintenance.css/auth.css: matching maintenance and authentication views.


8.2 R8: portal/broker_snapshots.html separates account summary, captured positions and history; portal/templatetags/presentation.py precise_number formats broker prices/volumes without rounding. portal/test_presentation.py checks money/precision/UTC rendering. themes.css/theme.js supply Ivory jade and retained Reference lime. panel.css preserves all section containers even with tables.


8.2 R9: panel.css separates entry-form width rules from table-filters and resets internal Select2 search decoration. test_browser.py test_report_filters_full_width_and_multiselect_without_nested_input verifies empty/selected/submitted/removed account selections and filter geometry at four widths.


## Populated product UI audit — November 6, 2026
- web/portal/tests_ui_fixtures.py: synthetic populated UI records, isolated test DB only; no worker or broker calls.
- web/portal/test_browser.py: page inventory, viewport/clipping checks, screenshots and permission-selector interaction regression.
- docs/product_ui_audit_20261106.md: 8.2 R10 findings, fixes, commands, evidence and limits.


### November 6 update — owner Telegram connection (8.6c.3b)

The owner can complete Telegram sign-in at **Operations → Telegram connection**
(/controllers/telegram/), including phone, login code, optional two-step password,
retry and status. The owner guide describes the screen. Real Telegram sign-in
still requires the owner's private input in the browser. Product account activation
and controlled broker tests follow separately.

web/portal/telegram_login.py and portal/telegram_connection.html implement the owner screen. src/trading_app/services/product_telegram_login.py performs bounded authentication steps using the product session lock. tests/test_product_telegram_web_login.py covers challenge transitions.


portal/controllers.html and portal/operations.css define the Operations page and its equal-height desktop panels. Browser evidence is under data/product_platform/browser/operations/.


web/portal/templates/portal/member_pages.html, package_list.html and web/portal/static/portal/page_layouts.css define the member pages and explicitly grouped card rows. The per-page templates choose their own layout. Responsive browser evidence and page inventory: docs/product_panel_layouts.md.


web/portal/static/portal/telegram_connection.js submits the owner forms inline. web/portal/templates/portal/telegram_fields.html renders their current state for the full page and partial updates.


account_workspace.css, accounts_heading.html and account_checklist.html implement account onboarding hierarchy and readable status guidance. The account_issue_label presentation filter maps diagnostic codes to explanations.


portal/account_register_fields.html supplies the shared modal form. portal/account_register.html, account_steps.html, account_readiness.html, account_credentials_form.html and account_setup.js implement browser-based registration, staged connection and in-place results. operations/enrollment.py returns the reason for declined verification without changing its eligibility checks.

portal/packages.html, billing_editor.html, packages.css and packages.js implement the owner's billing tabs, paged catalogue and task-specific editors. payment_quotes.html, payment_receipts.html and payment_routes.html share the existing payment displays with the subscription page.

Owner demo components (November 6): p2_owner_console.py controls the original Exness process, p2_owner_evidence.py reads private journal evidence, portal/legacy_console.py exposes the owner screen, operations/publisher_setup.py validates publish-only credentials, and product_demo_console_acceptance.md records their acceptance boundaries.

Product account code map (Nov 7) — Account activation, host supervision and terminal preparation live in web/operations/automation.py, managed_host.py and terminal_activation.py; web/trading/lot_rules.py and account_removal.py handle per-account edits and deletion. web/scripts/demo_pair_acceptance.py runs isolated signed demo sequences. See [acceptance](product_account_self_service.md).

Telegram product, November 7 — web/operations/enrollment_probe.py verifies mode, identity, permissions and symbol capabilities. approval_renewal.py extends an explicitly delegated existing approval under its account key. publisher_setup.py selects reviewed channels. web/operations/management/commands/product_broker_policy.py publishes an owner-reviewed broker policy. src/trading_app/p2/demo/product_source.py binds product quotes to a verified gold contract. account_messages.py freezes decision evidence for portal/templates/portal/signal_history.html. Product database migrations operations/0023–0025 and trading/0005 store decisions, capabilities, renewal delegation and provisional identities.

Shared base onboarding — web/operations/provisioning.py pins the base and creates private account folders. automation.py selects reviewed policies. enrollment.py verifies server/login identity across broker labels. mt5_directory.py searches the signed terminal's company directory. enrollment_probe.py handles fresh/retried connections. web/scripts/demo_pair_acceptance.py and shared_base_browser.py exercise real terminal setup from Chromium in a disposable database.
Dispatch timing uses web/operations/terminal_resources.py, the product_terminal_resources command and account_messages.py for first native attempt evidence.


### November 7 local acceptance and lost-reply fix
- `web/scripts/demo_pair_acceptance.py`: fresh shared-base execution preflight, isolated two-role worker recovery, lifecycle testing and flat-only terminal cleanup.
- `web/scripts/demo_acceptance_probe.py`: read-only exact-demo identity, exposure, permissions and clock-correct quote check; cannot send orders.
- `tests/test_demo_acceptance_probe.py`: wrong identity/mode, stale/invalid quote, exposure and permission regression coverage.
- `src/trading_app/p2/demo/native_broker.py`: confirms exact management effects after a missing send response before deciding whether to halt; no blind resend.
- `tests/test_p2_account_controller.py`: eight BUY/SELL restart, EXTRA/details, SL/close and failure-sequence variants.
- `web/operations/terminal_resources.py`: bounded timing summary that excludes invalid legacy timestamps.
- `docs/product_local_acceptance_20261107.md`: current real-demo evidence and explicit remaining acceptance gates.

## November 7 — shared execution and automatic rollover files

- `web/operations/account_mode.py`: exact registered Demo/Real enrollment code.
- `web/operations/credential_rollover.py`: lease-bound successor key issuance, immutable manifest replacement, lost-response retry and predecessor retirement.
- `web/worker_gateway/migrations/0003_credential_rollover.py`: key predecessor and handover timestamp schema.
- `web/operations/runtime_lease.py`, `web/worker_gateway/api.py`: pass the authenticated key identity into rollover; retain policy/scope checks.
- `src/trading_app/p2/demo/account_runtime.py`, `account_launcher.py`, `account_emergency.py`: adopt the successor in normal and closure-only workers.
- `account_adapter.py`, `product_source.py`, `engine.py`, `native_broker.py`, `group_reservations.py`: shared mode-bound broker execution; legacy demo commands remain demo-only.
- `tests/test_p2_account_modes.py`, `tests/test_p2_account_terminal_mode.py`, `web/operations/test_credential_rollover.py`: shared execution/failure tests, permission-mode checks and concurrent key handover.
- `docs/product_shared_execution_20261107.md`: outcome, final validation, commands and remaining acceptance by category.


## November 8 — clean-base acceptance record

- `docs/product_clean_base_acceptance_20261108.md`: completed stale-reference cleanup, unchanged-policy proof, executed test commands/results and explicit remaining owner/customer panel acceptance. Private reset evidence and database backups stay outside Git.


## November 8 — cold terminal startup and status checks

- `web/operations/enrollment_probe.py`: bounded protected startup, dated terminal journals and vendor update handover/deferral shared with permission activation.
- `web/operations/trading_terminal_probe.py`: exact-account cold activation, protected credentials across permission restart and sanitized startup diagnostics; no order submission.
- `tests/test_p2_account_terminal_startup.py`: cold/restart/failure/exposure/journal/update regressions. `test_p2_account_terminal_mode.py` also checks that existing-terminal initialize receives no blind login credentials.
- `web/operations/account_activity.py` and `test_activity_clock.py`: compare heartbeat timestamps against read completion; preserve future/stale, pause and lease rejection.
- `docs/product_clean_base_acceptance_20261108.md`: actual three-account owner/customer panel results, limits, commands and remaining whole-tree recovery work. Private evidence and encrypted test fixture remain under ignored data/product_platform.


## November 8 — account process recovery files

- `web/operations/managed_host.py`: scheduler-owned startup on Windows, advisory-lock host ownership and heartbeat during bounded recovery.
- `web/scripts/product_host_recovery.ps1`, `product_task_hidden.py`, and `web/operations/management/commands/product_managed_host.py`: hidden, unlimited-lifetime host task; starts only for committed activated-account intent.
- `web/operations/automation.py`: saves activation intent before asking Windows to start the host.
- `web/operations/account_supervisor.py` and `account_auto_recovery.py`: owned-child failure diagnostics, bounded reconciliation/restart, fresh-observer gating and healthy-run retry reset. Temporary child output is discarded after extracting a bounded safe code.
- `web/operations/terminal_activation.py` and `trading_terminal_probe.py`: exact approved terminal restoration with protected login and empty chart profile; no order submission.
- `web/operations/fleet.py`: recovery requests a fresh read without stealing an in-progress observer lease.
- Recovery tests: `test_account_supervisor.py`, `test_account_auto_recovery.py`, `test_managed_host_recovery.py`, `tests/test_p2_account_terminal_startup.py`, `web/scripts/test_product_task_hidden.py`.
- `docs/product_recovery_20261108.md`: fault-test outcomes, limitations, panel instructions, commands and remaining phases. Private actual-account evidence stays under ignored `data/product_platform/acceptance/recovery_20261108/`.


2026-11-19 — 8.4f · web/trading/exness_report.py signs read-only report requests. web/trading/partner_verification.py binds full client UUIDs to profiles. Migration 0009 preserves existing worker continuity. web/trading/test_partner_verification.py covers claims, retries, permissions and concurrency. [Phase 8.4f runbook](product_exness_partner_verification.md)

2026-11-19 — 8.4f / 8.7: web/operations/readiness.py contains the bounded owner partner-report check; the product_readiness command and /help/exness/ POST view use the same service. web/portal/static/portal/partner_readiness.js displays the result inline. [Verification runbook](product_exness_partner_verification.md) The existing `src/trading_app/p2/signals/evidence_audit.py` JSON/HTML report now joins receipt, preparation, native send count and confirmation-to-deadline timing by exact revision and allocation. Missing evidence stays unknown.

2026-11-19 — Local 8.6g / 8.8c: `src/trading_app/services/p2_amendment_latency.py` summarizes UTC windows, `p2/signals/evidence_audit.py` links native intents, `p2/demo/provisional.py` records preparation and preview durations, and `tests/test_p2_amendment_latency.py` checks coverage and denominators. [Amendment timing runbook](product_amendment_latency.md)

2026-11-21 — `web/portal/static/portal/panel_actions.css` styles labelled panel actions; `account_controls.html` groups per-account actions; the owner trial link in `account_access_status.py` opens the inline extension form in `web/billing/templates/billing/customer.html`, submitted through `web/billing/portal.py` using audited trial extension and revision checks.

2026-11-21 — `web/portal/templates/portal/extension_dialog.html` provides the shared owner dialog. `web/portal/static/portal/extension_dialog.js` handles focus, dismissal, scoped save and feedback. `extension_dialog.css` provides entrance, exit, backdrop and reduced-motion styles.

2026-11-21 - Owner package actions: `web/billing/commercial.py` validates, serializes and audits catalogue actions; `web/billing/portal.py` and `billing/package_action.html` implement owner-only confirmation. `portal/packages.html`, `portal/packages.js` and `portal/packages.css` expose the controls and update the filtered catalogue. `product_billing.py` provides the equivalent command.

2026-11-21 - `web/billing/forms.py` defines separate trial, monthly grace, and profit-sharing forms. `web/billing/portal.py` scopes each owner settings route. `web/billing/templates/billing/settings.html` and `web/billing/static/billing/plan-settings.css` present each task, current terms, keyboard switch and feedback. `web/billing/commercial.py` merges the submitted policy fields under a database lock.

2026-11-21 - The populated Plans list is rendered by `web/portal/templates/portal/packages.html`; `web/portal/static/portal/packages.css` controls its desktop table, narrow card layout and filters. `web/portal/test_browser.py` verifies actual column and action alignment.

2026-11-21 - web/billing/catalogue.py owns authenticated offer comparison, confirmed purchases and the owner sales inbox. billing/offers.html and billing/sales.html render those journeys. billing.0017 introduces fixed monthly pricing and sales requests. trading.0010 distinguishes the original Exness claim from other profiles presenting the same verified identity. web/trading/partner_verification.py checks for outstanding original-profile dues.

8.4f / 8.3: web/operations/enrollment_probe.py records broker permission alongside authenticated identity. web/operations/enrollment.py runs the partner check after real login proof. web/operations/automation.py rechecks a restricted login before execution setup, and web/portal/recovery_feedback.py explains broker-disabled trading.

8.4f / 8.3: web/portal/views.py rejects a newly proved conflict during Add account. web/trading/account_removal.py discards that new registration while preserving the cross-profile identity link.

- `web/billing/catalogue.py` and `web/billing/templates/billing/offer_cards.html` serve public and panel offers, sign-in handoff and the owner preview.
- `web/billing/account_choices.py` allocates trading slots under the subscription lock and delivers queued activation requests on the assigned host. `web/billing/test_account_choices.py` covers duplicate receipts, queued recovery and competing slot reservations.

- `web/scripts/check_paid_host_connection.py` checks a test receipt against real read-only Exness evidence in a disposable local database. `web/operations/management/commands/product_managed_host.py` handles paid starts from idle Windows hosts and `web/operations/managed_host.py` checks new paid starts while managing existing workers.

2026-11-23 · Account deletion. `web/trading/account_removal.py` validates and commits removal. `web/operations/terminal_cleanup.py` scopes process and folder cleanup to the assigned Windows slot. `operations.0027_terminal_cleanup` persists retries. `product_account_delete` shares the panel checks. `web/operations/test_terminal_cleanup.py` covers slot release, file locks, isolation and recovery. [Runbook](product_account_self_service.md#terminal-cleanup-and-retry).

November 23, 2026 · Opening equity and balance are recorded in src/trading_app/p2/demo/native_broker.py. New-ledger and restart coverage lives in tests/test_p2_zero_margin_recovery.py. Customer-visible activation failures use web/portal/recovery_feedback.py and the account_setup.js and account_workspace.css assets.

November 23, 2026 · account_launcher.py and recovery_inspection.py support a private per-account no-orders.acceptance file for flat-account startup acceptance. When the file is present at process launch, the wrapper checks it before any MT5 submission or order check, including previously retrieved callables. Remove the file only at the end of the test. Existing running workers require a fresh launch for this safeguard.

## November 23 · Customer and billing navigation

- `web/billing/commercial.py` implements transactional owner edits to the catalogue and paid allowances. `portal.py` handles the forms, authorization and scoped customer history.
- `web/billing/templates/billing/{edit_package,customer_identity,allowance_editor,service_history}.html` provide the package editor, current package, customer actions and paginated subscription history.
- `web/portal/templates/portal/{customers_table,page_finder}.html` show customer records and role-specific navigation. `web/portal/static/portal/{page_finder.js,workspace_navigation.css}` implement searchable pages and current-page sections, and responsive presentation.
- `web/portal/test_browser.py` checks the populated page inventory and admin edits in Chromium. `web/billing/test_commercial.py` verifies authorization, stale edits, existing receipts and versioned terms.


## Windows slot lifecycle

`web/operations/terminal_capacity.py` releases and reacquires account-owned terminal capacity and coordinates read-only verification on released accounts. Migration `web/operations/migrations/0028_parked_terminal.py` records which installations are released and preserves their prior enabled state. `web/operations/host_setup.py` joins reservation, Windows process and account information for the owner. `web/operations/test_terminal_cleanup.py` covers shutdown, reactivation, host-limit enforcement and resumable deletion.


## MT5 activation permission diagnostics

`web/operations/mt5_permissions.py` maps account trading and Expert Advisor permission to distinct results. `enrollment_probe.py` records both flags and `trading_terminal_probe.py` applies the same interpretation at activation. `operations/account_access_status.py` builds the persistent card notice and `portal/recovery_feedback.py` maps the activation response to the same wording.

## Shared panel editing and visual QA

- `web/portal/static/portal/panel_edits.js` enhances marked edit forms with a named native dialog, keyboard focus handling and a disclosure fallback.
- `web/portal/static/portal/panel_review.css` styles those editors, compact actions, billing summaries, account-specific screens and the mobile hosting inventory. The maintenance console uses `maintenance.css`.
- `web/portal/static/portal/host_reload.js` handles the machine name and capacity forms as well as the separate service reload confirmation. `portal.views.host_setup` returns scoped save results for the editor.
- `web/portal/test_browser.py` renders the role-and-page inventory and checks dialog bounds, focus, unchanged row height, clipping, action labels and responsive card alignment.

The account status poller in `web/portal/static/portal/account_setup.js` coalesces refreshes requested during an existing read and fetches the updated state afterward. The customer partner-verification browser test holds the first response across a verification decision and checks both the displayed reason and the activation control.

`web/accounts/views.py` defines `session_denial` for the protected API, panel access checks and public navigation. `web/billing/catalogue.py` supplies the public templates with the signed-in user's normal landing URL. `SESSION_EXPIRE_AT_BROWSER_CLOSE` in `web/config/settings.py` controls the lifetime of newly issued session cookies.
## Website policy publishing

- `web/billing/website_policies.py` handles public rendering, owner access, contact details, rich-text sanitization and version checks.
- `web/billing/policy_defaults/` contains the initial policy documents. `web/billing/management/commands/seed_website_policies.py` copies missing documents into the database.
- `web/billing/templates/billing/policy_*.html` contains the public reader, the policy directory and the owner editor. The public stylesheet is `web/portal/static/portal/public/policies.css`.
- `web/portal/static/portal/policy_editor.js`, `policy_admin.css` and `vendor/quill-2.0.3/` supply the locally hosted rich-text editor. `web/billing/test_website_policies.py` checks publishing, access, contact details and the browser workflow.

The TradeHum wordmark and small-size icon are in `web/portal/static/portal/public/tradehum-logo.svg` and `tradehum-favicon.svg`. The editable About page starts from `web/billing/policy_defaults/about.html`.

The signup catalogue lives in `web/accounts/countries.json`; `web/accounts/management/commands/seed_countries.py` loads it. The names and 4:3 SVG flags are from flag-icons 7.3.2 (249 ISO entries, MIT license in `web/portal/static/portal/flags/LICENSE`). The public country selector uses `signup_country.js` and `signup_country.css` in `web/portal/static/portal/`.

## November 25 — prepaid monthly billing

- `web/billing/migrations/0021_prepaid_monthly_cycles.py` records invoice issuance separately from the service period and enforces one pending or scheduled package change per subscription.
- `web/billing/test_prepaid_cycles.py` covers early and late payment, the effective allowance, calendar anchoring, duplicate receipts and delayed billing jobs.

## Authenticator sign-in and recovery

`web/portal/templates/portal/auth_challenge.html` uses the shared sign-in layout for enrollment, verification and backup recovery. `verify_login.html` provides one native one-time-code field. `web/portal/static/portal/auth_challenge.css` draws its six digit slots, and `web/portal/static/portal/auth_code.js` highlights the insertion point and accepts a complete pasted code, including a space between digit groups.
`web/billing/static/billing/offer_palette.css` styles the panel package catalogue. Shared navigation colors live in web/portal/static/portal/themes.css, and the TradeHum logo comes from web/portal/templates/portal/sidebar.html. Only `web/billing/templates/billing/offers.html` loads it.
`web/billing/templates/billing/profit_offer.html` and `web/billing/static/billing/profit_offer.css` render the profit-sharing card inside the public and panel package comparison grids, including its fee disclosure and selection action. All figures, including the example daily fee, use `align_terms` from `web/billing/public_offers.py`.

- `web/portal/templates/portal/overview.html` renders the role-specific Overview header, shortcuts and account summary. `workspace.html` includes it for the Overview route.
- `web/portal/static/portal/overview.css` styles the responsive Overview. `themes.css` supplies the default TradeHum panel palette and the alternative appearance.


- web/portal/static/portal/motion.css supplies interaction transitions across the website and panels. web/portal/static/portal/disclosure.js handles disclosure animations on older browsers. portal/motion_assets.html loads both assets.

- web/portal/templates/portal/favicon.html supplies the shared browser-tab icon from web/portal/static/portal/public/tradehum-favicon.svg.


- web/billing/migrations/0022_tradehum_public_brand.py updates the existing branded package label and published policy copy. web/billing/policy_defaults/ provides the matching copy for new installations.


The account detail layout lives in `web/portal/templates/portal/account_detail.html`. It uses the shared trading controls and `account_management_links.html` for account actions. `web/portal/static/portal/account_workspace.css` sets the desktop and phone layouts. The existing scoped enrollment lookup in `web/portal/views.py` supplies the verification label.


The live collector in `src/trading_app/services/p2_product_collector.py` starts the recovery-aware PublisherOutbox under its existing writer lock. `src/trading_app/p2/demo/account_publisher.py` owns timestamp quarantine, the private receipt_review batches and queue commits. `tests/test_p2_account_publisher.py` exercises the previous blocked batch, fresh-only delivery, lost acknowledgements and crash retries.

- web/config/local_tunnel.py recognizes the configured local ngrok agent’s HTTPS forwarding for the Django website. web/portal/test_local_tunnel.py covers transport validation and the registration POST.

- web/portal/templates/portal/partner_recheck.html renders the account-specific recheck button and last check time shared by account cards and the connection screen. portal.views.account_partner_recheck validates access and calls the existing trading.partner_verification.check service.


2026-11-25 · 8.4f / 8.7. The shared in-place check handler lives in `web/portal/static/portal/inline_checks.js`. The public and panel templates load it through `web/portal/templates/portal/motion_assets.html`. Its animation is in `motion.css`. The affiliation button in `partner_recheck.html` posts to `account_partner_recheck`, which returns the scoped account result. The account polling code updates eligibility after the check.


The MT5 connection page uses account_connection.html for the page heading and trading controls, account_steps.html for the refreshed account and affiliation sections, and account_readiness.html for the two prerequisite reports. These templates live in web/portal/templates/portal. The responsive layout is in web/portal/static/portal/account_workspace.css.


### 2026-11-25 · Billing overview and invoice checkout

The billing overview and invoice templates are in `web/billing/templates/billing/` (customer.html, summary.html and invoice.html). The final payment screen uses crypto.html and the invoice-checkout route. Provider availability is evaluated in web/billing/crypto_views.py.


### 2026-11-25 · Direct payment and renewal

billing/presentation.py chooses the customer payment destination. billing/catalogue.py, portal.py and operations_views.py handle purchase and renewal navigation. templates/billing/invoice.html and static/billing/billing.css render the responsive TradeHum invoice with charge, credit and remaining balance.


### 2026-11-25 · Payment invoice and provider handoff

billing/pay_button.html is the common CSRF-protected direct payment form. billing/invoice_charges.html renders charge lines on the detail and checkout pages. crypto.html, billing.css and billing.js provide the responsive checkout and print view.


### 2026-11-25 · Panel card and button colors

Both panel palettes are defined in web/portal/static/portal/themes.css. Secondary button and hover styles live in panel.css. The populated page audit in web/portal/test_browser.py inspects computed card and button backgrounds under both appearances.

Dark-header actions, including Manage packages, use the shared neon-lime accent and hover colors. The customer directory rules live in `workspace_navigation.css`. The browser route audit compares visible action backgrounds with the active theme tokens.

Panel error fills, ink and borders are defined in themes.css. Account, billing and maintenance styles consume those values. The browser inventory checks alerts, invoice badges and trade direction labels as well as buttons.

The two navigation links in account_management_links.html use the account-tool styles in panel_actions.css. The destructive action has its own appearance.

web/portal/static/portal/severity.css defines the shared translucent scarlet fills, readable text, borders, hover and keyboard focus used by delete controls and error sections. Public pages, customer and owner panels, and maintenance pages load it through motion_assets.html.
## Monthly package editors

`web/billing/forms.py` defines `MonthlyPlanForm` for creation and revision. Both dialogs render `billing/monthly_plan_form.html`, read the pricing choices from `PackageVersion.mode`, and use `billing/monthly-plan.js` for the account-count field. Creating submits to the existing package action. Editing submits to the versioned revision service. The catalogue, editor and Quill browser tests cover both paths.

Package editor paste handling lives in `web/billing/static/billing/card-paste.js`, loaded by `billing/card_editor_assets.html`. The clipboard regression in `web/billing/test_card_descriptions.py` exercises both sources in the package guide and the shared catalogue output.

For per-package promotions, see [package discounts](billing_change_impact.md#package-discounts). `billing/models.py` owns unit pricing and invoice snapshots. `billing/templatetags/card_text.py` and `billing/package_price.html` format the shared catalogue price. `billing/static/billing/discount-preview.js` supplies the owner preview. Migrations 0031 and 0032 add the optional fields and the complete-campaign constraint.

## Seasonal package cards

The three card template consumers are `billing/public_packages.html`, `billing/offer_cards.html`, and `billing/profit_offer.html`. Each obtains a single dated quote from `billing/templatetags/card_text.py` and passes it to `billing/package_price.html`. Only a discounted quote supplies the article's `data-season`. The shared `billing/seasonal_cards.css` reads that attribute and uses eight WebP decorations in `billing/static/billing/seasons/`. Check the homepage, public pricing, customer packages, and the read-only owner preview. See [billing change impact](billing_change_impact.md#seasonal-card-artwork).

Package editing and USD pricing are owned by `web/billing/commercial.py`. The monthly and profit-sharing forms, creation API, owner settings, edit route, Django admin and CLI share the catalogue rules. Migration 0035 groups older edits and preserves billing references. See [the change map](billing_change_impact.md#editing-a-catalogue-package).

Invoice deadlines are projected by `billing/presentation.py` for the billing register, summary, invoice detail and checkout. The views in `billing/portal.py` and `billing/crypto_views.py` read the same annotated deadline. See [first payment](billing_change_impact.md#invoice-deadline-and-first-payment).

Checkout review presentation flows from billing/presentation.py through billing/portal.py and billing/crypto_views.py into the summary, register, header, invoice and checkout templates. Regression coverage is in test_billing_navigation.py and test_customer_access_pilot.py.

The billing customer view in web/billing/portal.py supplies initial_invoice, awaiting_activation, subscription_label and can_open_first_payment to billing/customer.html and billing/customer_identity.html. BillingNavigationTests covers customer and owner views.

Initial subscription display is shared by billing/presentation.py, billing/views.py, billing/portal.py and billing/catalogue.py. Consumers include portal/customers_table.html, portal/billing.html, billing/public_packages.html, billing/offer_cards.html and billing/profit_offer.html. billing/test_billing_navigation.py and billing/test_crypto_browser.py exercise those entry points.

The customer and owner customer-billing screens share the overview in `web/billing/templates/billing/customer.html`, its identity and summary partials, and `web/billing/static/billing/customer_billing.css`. The view sets `is_billing_overview` for the shared panel header. Package identity, invoice state and allowed actions come from the existing billing view and presentation helpers. Layout edits affect both screens without changing settlement, jobs or existing records. Cover both with the responsive crypto browser test and the owner directory/allowance browser test.

The first-payment display in billing/presentation.py also feeds portal/views.py::_account_plan_redirect for registration, editing and activation. The registration modal uses portal/account_register_fields.html. Customer entitlement and account creation still run through billing/customer_access.py and trading/services.py.

First-payment replacement display uses billing/presentation.py, the customer identity and invoice templates, portal billing/directory templates, and the account registration gate. Receipt details are shown in billing/crypto_views.py and its checkout template for sandbox testers and ordinary sandbox checkouts alike. Regression: BillingNavigationTests.test_unpaid_first_package_replaced_before_sandbox_checkout.

## Subscription payment and change screens · 27 November

The shared invoice projection, checkout handoff, cancellation/resumption and same-price change affect the surfaces and tests listed in [the billing change map](billing_change_impact.md). Changes to provider progress should be checked against the invoice register, document, checkout, sidebar/header actions, subscription summary and registration gate.
## Windows capacity

Hosted checkout (`billing/crypto.py`) and manual quotes (`billing/payments.py`) have no fleet-capacity gate. The verification inbox no longer queries the fleet. Verified settlement and the billing job reconcile paid allowances. Account registration enforces the slot limit and records the customer-specific shortage after rolling back the failed draft. Existing checkout incidents resolve during reconciliation. Coverage includes `test_capacity_reservations`, `test_nowpayments` and `test_payments`.

Owner shortcuts for Windows terminal limits, reservations, billing and operations are defined in `web/portal/navigation.py`. The shared sidebar, page finder and mobile drawer consume that list. The terminal limits shortcut lands at the machine selector on Windows hosting.

* `web/operations/capacity.py` and migration `0029_windows_capacity_reservations` own the booking ledger and shortage records. Registration, provisioning, parking, host resizing and billing must use the same physical-plus-reserved inventory.
* `web/operations/capacity_alerts.py` owns recipient validation, the delivery queue and retries. `web/billing/jobs.py` runs reconciliation and delivery.
* `web/portal/capacity.py`, `portal/capacity.html` and `hosting_capacity.css` provide the owner dashboard. Signup and the shared panel header display customer notices. `operations.test_capacity_reservations` covers the backend and owner access.


## Signal execution repair · December 1

The [December 1 signal repair](signal_repair_plan_20261201.md) connects the workflow grammar in `reviewed_language.py`, causal selection in `entry_context.py` and `provisional.py`, ownership checks in `workflow_binding.py`, timing in `controller.py`, `engine.py` and `native_broker.py`, and panel reporting in `account_messages.py` and `web/portal/activity_copy.py`.

## Owner terminal capacity breakdown · December 2

Windows capacity display: operations/capacity.py defines booking eligibility and occupancy; operations/host_setup.py reports machine counts and terminal inventory. portal/capacity.py groups that inventory and WindowsSeat records by user and machine. The two owner screens are portal/capacity.html and portal/host_setup.html. host_reload.js updates the machine row after edits. Existing reservations, customer access and background allocation jobs use the existing admission logic. Regression coverage is in operations.test_capacity_reservations and portal.test_browser.

On the owner capacity dashboard, portal/capacity.py combines registration entitlement, registered account count and operations/capacity.py booking_plan. The same planner serves two paths: read-only panel previews and transactional reservation reconciliation. Only reconciliation writes seats and sends shortage notices. No migration or customer action is needed. The same reservation and Chromium tests cover the updated screen.

## Platform entry permissions · December 2

`operations/entry_control.py` owns explicit changes. `portal/views.py`, `close_all.html` and `trade_controls.js` render and update the setting. `portal/navigation.py` and `panel_header.html` surface the pause on trading screens. `operations/close_all.py` and `services.py` keep the two exposure requests and simulations independent. `automation.py` and `entry_access.py` separate starting workers from permission to open positions. The gateway, grant client, worker engine/controller and panel activity copy preserve owner denials. [Regression coverage and existing-data behavior](trade_controls_and_signal_dispatch_20261202.md#independent-entry-permissions--december-2).

The owner Trade controls screen uses `portal/trade_notice.html` for each of its three forms. `trade_controls.js` maps permission responses and batch results to notices, and `trade_controls.css` owns their appearance and motion. The browser regression is in `portal/test_browser.py`. This is a presentation change with no data migration or worker changes.

Gold target selection is owned by `p2/demo/engine.py::allocation_targets`. Its two consumers are new entry preparation in `candidate` and later short-call protection in `p2/demo/provisional.py::amend_details`. Market, limit and replacement entry plans use the selected pair. No panel, billing, schema or existing-record changes. [Three-target gold signals](trade_controls_and_signal_dispatch_20261202.md#three-target-gold-signals).

Compound stop and add has two decisions. `p2/signals/workflow.py` recognizes complete clauses. `p2/demo/provisional.py` identifies the parent and gates the add-on. `workflow_execution.py` checks that the stop resolves to that parent before freezing ticket ownership. `account_messages.py` reports each target result to the existing gateway contract. `portal/activity_copy.py` renders it on the customer and owner Signal history screen. Existing decisions remain historical. [Stop change followed by extra entries](trade_controls_and_signal_dispatch_20261202.md#stop-change-followed-by-extra-entries).
## December 3 demo latency and single-account acceptance

`p2/demo/native_broker.py` uses one bound ledger per full snapshot or locked reconciliation scan. The snapshot verifies ledger stability before accepting it. Standalone evidence reads remain independent. Both demo and live native adapters share the method. No database schema, screens, grants, or price limits change. Race, controller, workflow, account adapter and quote tests cover this path. `web/scripts/demo_pair_acceptance.py` accepts one exact approved owner demo as the source for the isolated entry-stop test.


Monitoring snapshot reuse: engine.reconcile_with_snapshot supplies the validated snapshot and state to the controller. engine.reconcile keeps the original return shape for recovery and other callers. No persistent schema change. The controller stream regression checks one monitoring snapshot per reconciliation with two open positions.
The MT5 registration wait notice is selected in `web/operations/capacity.py`. `web/trading/services.py` supplies the paid subscription from the registration access check. Monthly and profit-sharing tests in `web/billing/test_nowpayments.py` cover the account readiness message, and the registration browser test in `web/portal/test_browser.py` covers trial wording.

Customer readiness email uses the existing billing worker, capacity request and delivery tables. `operations/capacity.py` queues a message when a waiting customer's reservation becomes available. `operations/capacity_alerts.py` and `operations/account_ready_email.html` deliver the registration link. Owner delivery status appears under Windows hosting → Capacity alerts. `operations.test_capacity_reservations` covers notification timing, repeated runs, retries and registration before delivery.

## Windows installer pairing

Two owner entry points (the Windows hosting form and `product_host_setup approve-pairing`) call `operations.remote_hosts.approve_pairing`. The gateway in `worker_gateway/api.py` serves two new endpoints for the public bootstrap and approval polling. `worker_release.py` packages `Start TradeHum.cmd`, `worker_download.py` and deployment metadata. The Windows client downloads the existing protected worker release and starts the existing boot-task installer. Migration 0007 adds one nullable approval field on HostConnection. Invitation replacement, revocation and successful enrollment clear it. One owner screen changes. Customer screens and trading jobs have no new inputs. The gateway service in `deploy/compose.lan.yaml` also mounts the public CA. Coverage is in `operations/test_worker_release.py`. [Deployment steps](lan_worker_phase3.md)

Lab owner MFA setup spans the Phase 1 bootstrap and example environment, the verification view and template, and the first-login regression tests in `accounts/test_web_login.py`. A missing key on a new lab generates a new isolated secret. Existing authenticator data requires the original key. See [LAN setup](lan_worker_phase3.md).

## Hosting overview

The owner sidebar and the host and capacity pages link to `/controllers/hosting/`. `portal/hosting_overview.py` groups unresolved CapacityNotice records by customer, joins settled package invoices, and reads actual eligible WindowsSeat reservations and occupied TerminalSlot accounts for the current page. Fleet totals use enabled machines, recent heartbeats and the enrolled remote identity. Both tables use database pagination. Manage server filters the existing host controls to the selected machine. No allocator, payment or trading action is triggered by reading this screen. Regression tests live in `operations/test_capacity_reservations.py` and `operations/test_host_setup.py`.


Main fleet enrollment: worker_release.inherit_main_configuration selects matching reviewed templates and policies from WEB_WORKER_REFERENCE_HOST. remote_hosts.enroll_host validates them before committing enrollment. The first signed heartbeat after an outage triggers capacity.reconcile after commit. capacity.accepting_hosts controls new reservations, seat use and ready-mail eligibility while booking_plan retains existing promises. Owner screens are Windows hosting, Servers & waiting customers and Capacity alerts. Windows-Setup supports a specifically retired empty host. Regression coverage is in test_worker_release, test_remote_hosts, test_capacity_reservations, test_gateway_tls, test_host_setup and test_provisioning.

Windows host transfer: deploy/windows/Install-Worker.ps1 archives the verified empty retired worker during owner-approved pairing. deploy/windows/test_worker_archive.py checks real Windows lock and archive collision behavior. Only the installer in the main gateway release changed.

### 2026-12-09 · Directory and history pagination
Rule owners: portal/tables.py (stable database paging and independent page URL parameters), portal/templatetags/presentation.py (continuous row number), and portal/options.py (role-scoped searchable selectors). Operations/host_setup.py separates the terminal inventory query from process/status formatting; the portal host page filters and slices in SQL before formatting. The capacity preview still computes a global booking plan and customer shortages; its displayed pages and global totals have distinct scopes. The capacity projection reads compact terminal fields and streams them. Slot state, billing records, allocation rules and worker jobs require no migration. Owner and customer callers include Windows hosting, capacity, provisioning, resources, report collection, customer access, extension requests, billing processing, daily profit, refund evidence, activation account selection, cleanup notices, configuration and security activity. Regressions in operations/test_host_setup.py and portal/test_repair_pages_browser.py cover 500 installations, SQL slicing, continuous serials, searching across hosts, authorized options and the mobile last-page workflow.

## Native Linux service names · 12 December

The five named units in `deploy/linux/` own native process identity and launch configuration; `deploy/central.py` selects each role. The Linux service contract documents installation, legacy instance conflicts and the routine update command. Coverage: `deploy/linux/test_service_units.py`. Application data and API routes have no migration for this change.

## 13 December · Partner admission and owner hosting controls

| Rule owner | Callers, UI and persistence | Regression coverage |
| --- | --- | --- |
| `web/trading/admission.py`, `exness_report.py`, `partner_verification.py` | Three paths into screening via registration service, type correction and legacy deferred dispatch. Two ingress surfaces for registration, the API and Add account. Connection details suppress duplicate waiting notices. `PartnerAdmission` is provisional only. A fresh response and verified broker login still drive the permanent claim. | `trading.test_admission`, partner verification, identity, deferred capacity and registration browser checks |
| `web/portal/hosting_overview.py`, `views.host_setup` | Windows terminal limits and Servers & waiting customers. Three independently paged tables. The owner’s `hosting/limits.html` shows in-use slots divided by the machine limit alongside the standalone limit. `host_reload.js` updates usage on refresh and both limits on save. No changes to stored data, jobs, customer screens or allocation. | 37-server browser fixture, cleanup, inline limit edits and capacity reservations |
| `web/operations/notifications.py` | Notification settings, legacy capacity dashboard and CLI share validation and audit. Owner sidebar, dedicated form, dialog styles and script. Two producers and two delivery paths for capacity and free trial alerts. | `operations.test_notifications`, reservation and trial delivery suites, desktop/mobile settings and rejection dialogs |

See [billing effects](billing_change_impact.md#13-december--customer-admission-and-owner-alerts).

## 16 December · Phase 3 · Activation and payment methods

`web/operations/execution_readiness.py` owns the allowlisted service checks and role-specific copy. Two presentation callers use those explanations, `account_access_status.access_status` for the Accounts, detail and MT5 connection controls and `portal.views.account_automation` for form and AJAX errors. `managed_host.require_execution_services` enforces the same flags. `automation.preset_for` distinguishes an assigned terminal missing policy from exhausted capacity. The background retry and CLI keep their existing checks. Tests cover `test_account_access_status`, `test_remote_hosts` and the browser cases in [project commands](project_commands.md).

`web/config/settings.py` and `web/.env.example` add an opt-in Bitcoin flag. Four callers use `billing.nowpayments.enabled_networks` for configuration, preparing a payment, deciding whether to offer a choice and rendering the choices. `billing/crypto_views.py` and `billing/templates/billing/crypto.html` cover one shared checkout screen for owners and customers. The billing CLI uses the same adapter. See [billing impact](billing_change_impact.md). No data rewrite, schema change, scheduler change or new worker protocol.

## Team management · change impact

- Member layout — `web/team/static/team/team.css` centers the owner’s Permissions and Activity history pages that include `team/member.html`. The editor fills that column. `web/team/templates/team/base.html` versions the asset. `web/team/test_browser.py` checks alignment at four widths. No changes to customer screens, stored grants, jobs or data.

- Rules live in `web/team/policy.py` (32 feature definitions, 18 with 23 explicit actions), `services.py` (primary owner, invitation and membership lifecycle), `access.py` (session boundary), `data.py` (scoped safe columns) and `commands.py` (confirmation and locked writes). Existing domain services still validate operational actions. The operator CLI shares the owner service.
- Four owner surfaces cover the directory, invitation, member editor with status confirmations and history. The invitation acceptance page and three team surfaces cover onboarding, workspace, feature tables and action review. Navigation and template consumers are in `web/portal` and `web/team/templates`. Styles and tab refresh are in `web/team/static`. No customer billing portal or unrestricted owner screen is delegated.
- `web/accounts` integrates session flags, sign-in, MFA, email code exclusions, Django admin and verification filters. `web/billing` and `web/portal` filter team identities from customer selection. `web/config` installs the app, middleware and routes. `.dockerignore` includes the app in the image. The additive migration creates membership and event records. Existing accounts keep their roles. New logins use separate identities. No background job or new worker is installed. Accepted actions can trigger the existing domain jobs.
- Before extending access, review the [matrix](team_management.md), add a scoped projection and a specific action if required, then check authorization, direct URLs, stale writes, audit, page two and mobile layout. Regressions live in `web/team/test_access.py`, `test_browser.py`, `test_concurrency.py` and the existing product suites. The product test runner includes team.

The populated browser audit now covers the team directory and invitation screen at three widths. It separately checks standalone checkout navigation, uses the current report guide layout and checks the shared offer palette on the package pages. The only billing appearance changes are two controls in `web/billing/static/billing/offer_palette.css` and the matching stylesheet version in `offers.html`.

## P2 · Existing customer role and personal trading access

- `web/team/services.py` owns direct enrollment and invitation acceptance. The customer search in `team/views.py` shares Select2 formatting and pagination with `billing/customer_access_views.py`. Only the primary owner can query candidates and add members. Both the dashboard and `team_access promote` use the same locked service. See [Team management](team_management.md).
- `web/team/access.py` permits verified members to use their personal customer pages after authenticator sign-in. Shared commands still require explicit permissions. `team/data.py` filters privileged targets for delegated decisions, including refunds and trial approvals.
- `web/team/allowance.py` owns eligibility and display counts. `trading/services.py` assigns a marker only to a newly admitted real Exness login, and `trading/migrations/0012_team_included_account.py` protects it with a partial unique constraint and a broker/type check. The migration defaults all existing rows to ordinary access. No payment records change.
- Capacity, setup and activation recheck access in `operations`. Paid plan changes, profit calculation, trial release and invoice activation exclude included logins. [Billing impact](billing_change_impact.md) and [the trading and billing audit](trading_billing_audit_20261126.md) describe the boundaries. See `team/test_personal.py`, `team/test_access.py` and `team/test_browser.py` for the regression cases.
