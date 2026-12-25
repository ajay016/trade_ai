# Marketing Analytics

Open **Customer management → Marketing Analytics** in the [local workspace](http://127.0.0.1:8000/workspace/marketing/) or the [production workspace](https://tradehum.com/workspace/marketing/) after rollout. Only the primary owner has access by default. Under **Workspace settings → Team management → Permissions → Customer management**, grant Marketing Analytics read access to view aggregate results, or write access to enter costs as well. General billing permissions do not grant this access.

## Optional Facebook Sales measurement

Set only the numeric `WEB_META_PIXEL_ID` in the Linux website environment. Leave it blank locally. The live file is `/etc/tradehum/web.env` (also linked as `/opt/tradehum/web/.env`). Collect static assets and restart `tradehum_web` for a release. Clearing this setting and restarting the website disables the integration. There are no changes to checkout processing, worker releases, tasks or the database schema.

1. Open [registration](https://tradehum.com/register/) in a fresh browser. No Meta script should load before Allow. The choice lasts 90 days for that browser. Decline or withdraw via [Ad privacy](https://tradehum.com/ad-privacy/). DNT and Global Privacy Control override Allow.
2. In Meta Events Manager, select **TradeHum Website → Test events**. A consenting visit to registration, pricing or the home page can send PageView. Only the clean measurement document loads the SDK, with automatic configuration off. Its only permitted query parameter is a validated Facebook click ID on a public visit. No advanced matching fields are supplied. Meta still receives browser and connection information. The frame shares the website origin and is not a separate security boundary.
3. A customer who allowed measurement before registering can trigger CompleteRegistration after email verification. Package and billing pages check for it in the original browser. If the email opens in another browser, the original **Check your inbox** tab also checks for a verified signup when the visitor returns and periodically for ten minutes. The second browser receives no permission from the first. The waiting tab cannot sign in or send purchase events. Closing it before verification can still prevent measurement unless the customer returns to billing in the consenting browser.
4. Purchase requires a positive USD package charge, a credited finished NOWPayments production receipt and its matching invoice reference. Trial requests, sandbox credits, staff, team members, testers, invoices under review or already adjusted and profit fees are excluded.
5. The browser checks on the payment return page, when polling changes to success and on subsequent billing visits for seven days. Only activity since opt-in qualifies. A stable opaque event ID and eight-day local replay markers limit duplicates. If the visitor blocks Meta, declines, clears storage or never returns, provider totals can differ. A later refund does not undo an event in Meta. Reconcile sales against TradeHum billing. No server-to-server forwarding is configured.

### Diagnosing a missing registration

Compare verified signups in Marketing Analytics with CompleteRegistration in the correct Meta dataset for the same dates. Account creation, email confirmation, Pixel delivery and ad attribution are separate steps. Events Manager includes visits from other sources. The site does not retain a consent ledger for past signups.

In a consenting signup session the waiting tab uses a clean, same-origin frame at `/ad-measurement/registration/`. A 204 is expected before verification or without eligible consent and matching proof. A 200 supplies a verified registration event to the browser. Only Meta can confirm delivery. Never copy a verification URL or customer data into a report. Use genuine events to confirm live measurement, and keep test purchases and simulated signups out of production.

### Verify in VS Code

Open the repository and select the web virtual environment. The isolated local PostgreSQL test cluster must be running. The test runner uses test data and in-memory mail. Its Chromium test intercepts all external requests, so no test conversions go to Meta.

```powershell
web\.venv\Scripts\python.exe web\manage.py check
web\.venv\Scripts\python.exe web\scripts\test_product.py marketing accounts.test_identity billing.test_nowpayments billing.test_payments billing.test_payment_providers billing.test_billing_navigation --keepdb --parallel 1
```

Look for zero system check issues and an OK test result. For a connection timeout, check the isolated PostgreSQL service on port 55438. For a missing browser executable, install the repository's Playwright Chromium browser. A passing SDK stub test verifies calls in the browser. Only Events Manager can confirm receipt by Meta. Use genuine customer events for final attribution checks.

## Tracking a campaign

1. Start with the appropriate public destination. Use a different source for each platform and one shared campaign name for comparable ads. For example, use [Facebook](https://tradehum.com/register/?utm_source=facebook&utm_medium=paid_social&utm_campaign=launch&utm_content=feed) or [Instagram](https://tradehum.com/register/?utm_source=instagram&utm_medium=paid_social&utm_campaign=launch&utm_content=reel). Append parameters with `&` when the destination already has a query string.
2. Use `organic` for unpaid posts, `paid_social` for social ads, or `channel` for Telegram. Use short campaign and content names beginning with a letter, then letters, numbers, underscores or hyphens (48 characters maximum, no seven consecutive digits). Never put names, emails, logins or secrets in tags. Unsupported sources appear as Direct / unknown unless a recognized referral is available.
3. A first visit to a public landing page creates the campaign. Select its name for individual content tags, first purchases, renewals and other paid upgrades. Later payments go to the original signup date and source. Enter the **actual cost** for a UTC date in **Daily campaign spend**. Use one currency (USD or GRAM) per campaign. The form records costs only. Entering a replacement requires confirmation and preserves the prior total for audit.
4. Compare costs per verified signup and per unique payer within the same currency. Missing spend or no conversions produces a dash. Zero spend is explicit. A partial spend history can understate costs. There is no automatic exchange rate conversion, ad-platform sync, or customer-level export.

## What is counted

- Visits count public, signed-out GET requests on accepted pages, consolidated across navigation and reloads for 30 minutes. A different tagged link starts another visit. Common crawlers, prefetch requests, DNT and Global Privacy Control are skipped. A browser can clear cookies or block them, so visits are estimates. A return visit can fall outside a registration date range.
- Two signed, HTTP-only, same-site cookies store placement numbers shared by visitors. `th_visit` refreshes for 30 minutes. `th_source` holds the first known placement for up to 30 days and is cleared on registration. The client cannot set an unsigned ID. This first-party report operates independently of the optional Meta Pixel.
- Daily counts and campaign/spend history are kept for reporting. The signup reference is removed when the customer is deleted. Reports then omit that signup. No historical source is invented for existing users. Counts exclude staff, team users and registered sandbox testers. Verification and approved trials use the existing identity and trial records.
- Only positive, settled USD package invoices with a production crypto or recorded manual reference contribute. One payment allocation per invoice prevents duplicate webhook credit. Discounts are already reflected. Subtract recorded refunds once, exclude fully refunded invoices and count the earliest remaining paid invoice per customer as the first purchase. A provider refund still awaiting a verified billing adjustment is not yet deducted. Trading profits and daily profit share are excluded. Mixed currencies are never added to USD.
- [Public channel](https://t.me/s/TradeHumOfficial) links map to `telegram / channel / welcome`. The [pin](https://t.me/TradeHumOfficial/3) uses `pin_signup`, `pin_pricing`, `pin_trial`. The description uses `bio`. Posts 5 through 13 use `post_05` through `post_13`, and [14](https://t.me/TradeHumOfficial/14) uses `repost_home`. Short `?tg=` codes are accepted only on their listed paths in `web/marketing/tracking.py`. The repost template uses the equivalent full UTM tags. These links identify channel traffic. A click after seeing a paid Telegram placement cannot be separated from an organic channel visit.

## Local checks and release

Open the `trade_ai` repository in VS Code and select `web\.venv\Scripts\python.exe`. No new environment variable or API key is required. Use PowerShell from that folder. The first three commands check Django, migration consistency and Docker configuration. Migrate creates the marketing tables. With Docker Desktop running, recreate the local web stack to pick up the new source mount.

```powershell
.\web\.venv\Scripts\python.exe web/manage.py check
.\web\.venv\Scripts\python.exe web/manage.py makemigrations --check --dry-run
docker compose config --quiet
.\web\.venv\Scripts\python.exe web/manage.py migrate marketing --noinput
.\web\.venv\Scripts\python.exe web/manage.py collectstatic --noinput
docker compose up -d --build web nginx
```

If the isolated cluster on port 55438 is stopped, start it first. Then run the tests. Expect OK, no pending model changes, and screenshots under `data/product_platform/browser/marketing/` with fictional customers. No real payments or messages are required.

```powershell
.\web\.venv\Scripts\python.exe web/scripts/local_postgres.py start --bin "E:\Software\PostgreSQL18\bin"
.\web\.venv\Scripts\python.exe web/scripts/test_product.py marketing accounts.test_identity operations.test_telegram_channel team.test_access team.test_personal team.test_browser portal.test_home portal.test_workspace portal.test_queue_badges billing.test_trial_requests billing.test_nowpayments billing.test_customer_access_cycle billing.test_customer_access_pilot billing.test_website_policies portal.test_auth_design portal.test_help_center team.test_concurrency --keepdb --parallel 1
```

The CLI uses the same daily spend service. Substitute the actual numeric primary owner and campaign IDs, date, currency and cost. Only add `--replace` to correct a current entry.

```bash
.venv/bin/python web/manage.py marketing_spend --owner-id OWNER_ID --campaign-id CAMPAIGN_ID --day YYYY-MM-DD --currency USD --amount 5.00
```

On the Linux server, verify the expected commit and service-user read access, migrate marketing and collect static files before reloading the web process. Confirm a signed-out page with a tagged link returns the two cookies and login redirect for the trial, then verify the owner dashboard and campaign detail with an authenticated session. A 404 on the dashboard indicates the route is unavailable. Missing CSS usually means the new static assets have not been collected. Keep ad buys, Windows workers, real payments and signup email delivery out of the smoke test.
