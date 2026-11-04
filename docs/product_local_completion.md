# Local completion plan — November 5, 2026

Owner authorized continuation through local subphases, including controlled demo
tests. Preserve existing risk policies, accounts, reports, ledgers and ML work.
Do not infer live-money authorization from commercial-product requirements.
Owner reports MFA completed and both demo terminals open; verify current state
before broker tests. Credentials must never enter source, docs, logs or Git.

## Local PC

| Subphase | Work and acceptance | Status |
|---|---|---|
| 8.2 UI-1 | Custom design tokens and shared sidebar/navigation on EVERY authenticated panel page; desktop/tablet/phone browser checks | Implemented; operational navigation browser test passed at 390/768/1440px. Initial email-page inheritance omission fixed and retested |
| 8.2 UI-2 | Server-side table search, allowlisted stable sorting, bounded page size, numbered first/previous/next/last pagination with edge/current page windows | Implemented for accounts, customers, reports and incident paging; six database tests passed with 2,550 trades |
| 8.2 UI-3 | Custom-styled database-backed Select2 searches, multiselect, small fixed selects, date/date-range controls, forms, buttons, states and reduced-motion support | Implemented shared components; browser selection/calendar/multiselect passed; further screen rollout below |
| 8.2 UI-4–6 | Apply to account/customer/report/payment/incident lists and operational pages; large-data, role-isolation and browser acceptance | Planned |
| 8.4e.2 | Adopt existing reporting terminals into enrollment without duplicate accounts, copying profiles or changing broker/risk identity | Implemented; 41 enrollment/preparation tests passed; both installed demo accounts adopted and returned DEMO_LOGIN_VERIFIED, zero orders |
| 8.4 catalogue | Owner-managed broker/server catalogue; searchable choices; explicit Demo/Real registration and readiness states for both roles | Implemented; three catalogue unit tests plus browser owner/customer flow passed; local catalogue seeded from existing accounts |
| 8.6 hosting UI | Readable machine names, status/capacity/assignments; equivalent CLI for owner actions; no server-per-customer assumption | Implemented hosting setup/name screen+CLI, 28 host/fleet tests and browser flow passed; existing limits retained |
| 8.4f / 8.6c.3b | Secure per-account enrollment, precise configuration and local activation prerequisites | Existing components; integration left |
| 8.5e | Reconciliation and broker-to-bot attribution acceptance; unresolved evidence remains visibly unresolved | Partial |
| 8.6c.3c / 8.6e–f | Controlled multi-account demo sequences and close/recovery/failure acceptance | Local code/simulation exists; real acceptance left |
| 8.6g / 8.8c | Measured terminal load/latency and integrated local acceptance | Partial |
| 2.1–2.2 | Telegram message/trading-day evidence audit | Separate operational acceptance |

Design: unique product appearance, no Bootstrap/default component palette. Custom
tables and Select2/date/multiselect/button/form styling must use one design system.
Preserve query state across pages; tenant scope must precede filtering/counting.
No client download of thousands of rows for local pagination. Navigation, loading,
empty/error states and important Connect account actions must be obvious.
Example pagination: « ‹ 1 2 3 … 10 [11] 12 … 100 101 102 › ».

Test each subphase, fix failures, update status/commands before moving onward.
Never equate implemented code, simulated tests and actual broker acceptance.
If external evidence blocks one task, continue independent implementation.

## Live server

8.7c–f Windows deployment, private transport/TLS, service identity, monitoring,
backups and recovery; 8.8d–e actual reboot/logoff/load acceptance. Requires selected
hosting/domain. Local infrastructure should follow the same worker topology.
Website account setup is the normal workflow; CLI is an operator alternative.

## Payment + email

8.4d/8.4g Whop and crypto production integration after domain/hosting;
8.3g production billing scheduling/terms; 8.1d/8.8b actual delivery/recovery checks.
No real payment or unattended external email is implied by local UI tests.

ML belongs to the other chat. MetaApi and native Android remain deferred.

November 5 UI checkpoint: 34 browser/home regression tests ran; 31 passed initially. Three stale-navigation/duplicate-header failures were corrected. Targeted reruns passed (9 table/widget/navigation tests, plus the corrected registration/enrollment journeys in the previous run). Custom Select2 AJAX selection and calendar clicks passed in Chromium. Remaining operational/payment list conversions and whole-product acceptance are still pending. No broker orders or risk changes.

8.4e.2 actual checkpoint: both running demo terminals adopted in place, supplied credentials enrolled through hidden prompts into Windows DPAPI storage, both connection checks accepted with DEMO_LOGIN_VERIFIED and orders_sent=0. No risk policies or terminal files changed. Trading activation/acceptance is not implied.

Latest checks: owner MFA CONFIRMED. Both broker enrollments DEMO_LOGIN_VERIFIED. 45 combined UI/table/catalogue tests passed, followed by 3 adoption/multiselect/report browser tests and one hosting browser test. Resource sample: 2 MT5 terminals; approximately 134/139 MiB RSS; not sustained load or execution-latency acceptance. Entry checks still report SUBSCRIPTION_REQUIRED, EXECUTION_LEASE_REQUIRED and OWNER_ENTRIES_STOPPED. No execution configurations were created or enabled.
