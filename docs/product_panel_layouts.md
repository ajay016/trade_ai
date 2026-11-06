# Phase 8.2 — panel layouts by page

Trades, Accounts and Overview use their existing templates and styles on the shared
workspace route. The new stylesheet loads only for the redesigned pages. Operations
keeps its previously tested layout and stylesheet.

| Local page | Layout and primary task |
|---|---|
| Customers | Searchable customer directory first, followed by a trial form alongside the extension request queue. |
| Packages | Published versions alongside the version editor, receiving instructions and quotes, then a separate receipt review table. |
| Subscription | Access and invoices share the first row. Available packages and payment instructions follow below. |
| Incidents | Scrollable account heartbeat list beside the incident search and diagnostic history. |
| Notifications | Recent account statuses above the personal activity timeline. Additional account statuses expand in place. |
| Profile | Account identity and access links. |
| More | Icon directory of permitted destinations. |
| Help | Customer task directory or an owner readiness checklist, according to role. |
| Account setup | Execution switches and per-account progress bars above the existing setup links. |
| Broker catalogue | Server directory beside the broker editor. |
| Windows hosting | Machine inventory first, with machine registration and gateway setup below. |
| Terminal preparation | Direct links to existing terminals, templates, account preparation and preparation status. |
| Report collection | Host collection control beside recorded collection status. |
| Resource measurements | Samples grouped by machine, with separate process cards. |
| Telegram and email | Telegram sign-in beside connection status. Email diagnostic action beside SMTP troubleshooting. |
| Message rehearsal | Routing, delivery history and interpretation sections with in-page navigation. |
| Account connection | Credentials and verification before separate entry and management prerequisite checks. |
| Account operations | Worker metrics, connection controls and separate request/event histories. |
| Account configuration | Credential and manifest intake side by side; recorded configurations below. |
| Trading worker | Distinct worker requests and closure-only controls with direct navigation to recovery and history. |
| Submission recovery | Native authorization and delivery context above the submission ledger. |
| Close all | Confirmation controls beside account results. |
| Maintenance | Model directory, searchable lists, grouped editable fields and compact read-only records. |

Rows size to the tallest card in their own rendered row. Narrow form layouts stack
in reading order. Changes affect presentation only.

## Browser evidence

The inventory visits populated owner/customer pages and maintenance forms at
1440, 768 and 390 CSS pixels. It checks control clipping, page overflow, section
link destinations, stylesheet isolation and the geometry of visible card pairs.
The manifest, screenshots, detected issues and measurements are saved locally in
`data/product_platform/browser/full-ui-audit/`.

## Final local results

All 76 UI and functional regression tests passed. The final populated audit passed in 94.532 seconds across 213 viewport visits (71 page/role combinations). It reported 0 issues.

| Chromium width | Side-by-side comparisons | Largest top/bottom difference |
|---|---:|---:|
| 1440px | 117 | 0px |
| 768px | 14 | 0px |
| 390px | 9 | 0px |

Results cover the synthetic fixtures and viewport sizes listed above. The account, trade and overview routes were checked for isolation from the redesign styles.

## Accounts update after owner screenshot

Accounts now has its own onboarding stylesheet and a prominent mint Add account
action at the top of the directory, individual account and connection pages.
The action opens the registration form before the directory. Connection status
uses a separate surface from the next step. Verified accounts hide credential
replacement by default. Missing credentials open the form, and rejected broker
logins lead to credential replacement. Entry and management checks show readable
reasons with diagnostic codes available on demand. Broker calls and access
checks use the existing services.

Browser evidence: data/product_platform/browser/account-onboarding/ (1440, 768,
390 CSS pixels). Existing demo verification is simulated for these tests.


### MT5 account dialog and staged verification

The Accounts header and card directory open Add account in a keyboard-accessible dialog. Demo and Real have separate server choices and instructions. Selecting an account type resets the previous server. The MT5 password is entered only during secure, prepared demo enrollment. Real accounts currently support reporting. A direct registration URL remains available.

Account cards have even one-pixel outlines. Registration, directory filtering, verification, credential submission and status refresh report results inline. The verification service explains a declined claim, including the next eligible check for a cooldown. Browser tests use isolated data and simulated broker responses.

November 6 validation: 102 panel, catalogue and enrollment tests passed. After fixing unlabeled controls, 36 final checks passed, including 219 populated page visits (73 route/role combinations at 1440, 768 and 390 px). The audit recorded zero missing control labels, overflow or alignment issues; the maximum edge difference across 158 side-by-side card comparisons was zero. The connection tests exercised simulated rejection, corrected credentials, timeout, success, cooldown and refresh. No live MT5 call or trade was needed.

The MT5 connection screen now puts the last failure, retry eligibility and primary action together, with broker identity alongside on desktop and below on smaller screens. Ten focused tests passed using synthetic broker responses, including a saved terminal-connection failure at 1920, 1440, 768 and 390 pixels. No broker call or controller action was performed.

The MT5 account summary shows the registered server, masked login and a password-presence indicator independent of the last verification result. A retry uses the existing protected credentials. Only an explicit replacement asks for the full matching login and new password. Status reads do not fetch or decrypt the protected secret. The 31 focused browser and enrollment checks passed using synthetic credentials.

### Plans and payments

The owner's Packages route opens the subscription plan catalogue. Monthly price, per-account or bundle terms, status and version are visible in each row. Plan name and status filters, sorting and pagination run on the server. The Invoices & quotes, Receipt reviews and Receiving methods sections have shareable links. Editors open on demand. Invalid submissions retain their values and display the server response. The customer subscription page and billing rules use the existing services.

Billing validation: 75 billing and portal tests passed, including all four billing sections at 1440, 768 and 390 px. The full panel audit recorded 228 visits and zero reported issues. The three final Chromium workflows passed with the final labels and layout. All payment records used for tests were synthetic.
