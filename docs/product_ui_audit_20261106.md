# Populated UI audit — November 6, 2026

## Local PC — 8.2 R10
Scope: current colours retained; UI templates, stylesheet fixes and isolated
PostgreSQL/Chromium tests only. No demo controller, broker session, risk policy,
ML file or real customer data modified. No worker commands are executed by the
visual inventory. Synthetic terminal paths do not point to real installations.

The inventory covers all named product workspace routes for owner/customer,
account-specific connection/configuration/runtime/intents pages, operational
pages, public/authentication entry pages, every registered maintenance model
list, populated detail forms and permitted user/package/policy add forms.
MFA enrollment/verification, valid email/reset links and operational form behavior
are also covered by the existing functional browser suite.

Data includes 14 accounts, paginated trade history, broker snapshots/positions,
packages, invoices, wallet quotes/QRs, pending receipts/extensions, hosts, slots,
worker/preparation history, replay messages/results and unsent rehearsal intents.
Long labels, references and selected account lists are included. Tests open
expandable sections so their forms are reviewed too.

### Findings and repairs
- Six operational screen families separated explicit labels from their controls
  into different grid items. Grouped each label/control in one grid item. Enhanced selects use a separate
  label within that wrapper so Select2 option text cannot pollute accessible names.
- Populated receipt-review forms made mobile pages overflow and compressed long
  reference text. Added a bounded desktop table and vertically stacked mobile
  review cards with complete controls and labels.
- Maintenance fields and dual-list selectors were clipped inside hidden-overflow
  fieldsets. Constrained the inner row wrappers and responsive selectors; kept
  desktop fields bounded. Restored visible transfer arrows and delete-button height.
- Tablet maintenance dashboard columns were too narrow; Recent actions now stacks below the main section.
- Secondary navigation/context links ran together. Added wrapping spacing.
- Long action labels/check descriptions could stretch narrow panels. Constrained
  controls, preserved wrapping and aligned checkbox text.
- Package create forms were confined to an unnecessarily narrow dashboard column.
  Balanced billing columns and responsive field grids.
- Quote amounts/timestamps displayed storage padding. Applied existing readable
  precision/date filters only to presentation, without changing payment values.

### Evidence
Before-fix inventory detected 20 layout findings across viewport variants. The
second pass caught six maintenance pages with internally clipped fields despite
no viewport overflow; those were repaired too. The focused two-test rerun passed in 83.699 seconds,
including 210 viewport visits with no detected overflow, clipped controls or
detached grid labels. The broader regression result is recorded below. Generated manifest and screenshots live under:
`data/product_platform/browser/full-ui-audit/`.

### Run and verify
Use the existing Django project command; no migration or environment change:
```powershell
.\web\.venv\Scripts\python.exe web/manage.py runserver 127.0.0.1:8000
```
Open http://localhost:8000/ and Ctrl+F5 once to refresh versioned assets.

Full UI/functional regression (isolated database):
```powershell
.\web\.venv\Scripts\python.exe web/scripts/test_product.py portal tests.test_browser_foundation billing.test_payment_paging operations.test_setup_status
```
Success is an `OK` result with no system-check issues. The inventory manifest lists
exact role/URL/width/image combinations; generated images use fixture data only.

## Live server
No deployment performed. Production browser/device and external-integration
acceptance remain separate from this local UI audit.

## Payment + email
Payment screens reviewed using synthetic quotes and receipts; no payment or email
sent. Existing hosting/domain/provider dependencies are unchanged.

### Regression findings
The first broader run passed 73/75 tests. Two browser journeys found that nesting
Select2 inside a label polluted its accessible name (Account / Template host).
Changed those select fields to a shared wrapper with a separate associated label;
no locator weakening or business-logic change was used to hide the failures.

### Review limits
This is Chromium viewport testing with synthetic PostgreSQL records, supplemented
by visual inspection of contact sheets and full-size long/form-heavy pages. It is
not a physical-device Safari/Firefox test or production acceptance. Wide history
tables retain deliberate horizontal scrolling inside their table container.
Dangerous owner actions are not submitted to real accounts during this audit.

### Final broad result
All 75 tests passed in 357.229 seconds; Django system check reported no issues.
The final inventory contains 210 successful viewport visits (70 page/role
combinations x 1440/768/390) and an empty issues.json. Functional coverage includes
filters, multiselect persistence/removal, dates, SQL paging, serial numbers, CSV
privacy, mobile navigation, authentication, payment/extension forms and scoped
operational UI journeys with simulated/mocked effects only.
A final maintenance-heading readability adjustment uses the existing sidebar
text token; its focused responsive interaction result follows below.

Final focused maintenance test passed in 4.566 seconds at all three widths,
including group transfer both ways, field bounds and selected-heading text colour.
Screenshots: maintenance-controls-final-1440/768/390.png.


8.2 Operations follow-up. Workspace tools and host capacity share one desktop row with equal heights. Account workers appear before history. The geometry test measured 227.8 px for both cards at 1440 and 1920 px; at 768 and 390 px they stack at natural heights. Wide ledger and directory screens retain their own layouts. Populated navigation/viewport checks and the focused height test passed.

## 24 November 2026 · Local PC · 8.2 panel review

The Windows hosting directory shows reserved slots, the configured limit, heartbeat and machine actions together. Editing a limit or name opens a focused dialog. Saving updates the directory in place, and a rejected save keeps the form open with the reason. On a narrow screen the machine and slot records become labelled cards.

Customer and owner screens use compact editors for small changes including broker availability, saved credentials, allowances, trial and extension actions, receipt corrections and billing reviews. The subscription screen links each invoice directly. The daily statement labels its three financial figures. The signal history header identifies the account and links directly to collected broker deals. Operator command examples are collapsed on the operational screens. The maintenance console keeps its native permission checks and forms.

The screenshot inventory includes public access, the owner and customer workspaces, package and invoice details, and the registered maintenance models. It also includes the available add, change, password, delete-confirmation and history screens. Screenshots are generated with fixture accounts. Open `data/product_platform/browser/full-ui-audit/index.html` to inspect a page at each tested width. The Windows hosting editor screenshots are under `data/product_platform/browser/windows-slot-editor-<width>.png`.
Verification covered 106 owner, 25 customer and 9 public page visits at each of 1440, 768 and 390 CSS pixels (420 screenshots). The final page inventory reported zero issues. The combined suite passed 83 of 84 tests in one run. The remaining card test mocked activation without updating the state returned by its next poll. After the fixture recorded the requested state, the full card journey passed in 7.516 seconds. All 84 distinct tests have passing results across those runs. The local sign-in page, editor stylesheet and script returned HTTP 200. Broker execution, operational account changes and real payments were outside this UI test.

November 24 · Local PC · 8.2 / 8.4f. All 84 panel, billing browser and host setup tests passed together in 606.082 seconds. The first rerun exposed a dropped status refresh after Exness verification. Overlapping requests now share a follow-up read and the regression holds the stale response until the decision changes. The visual audit rendered 420 views and recorded no issues. No known coding or testing items remain for this local panel review. Evidence: data/product_platform/browser/panel-full-after-refresh-fix.log and data/product_platform/browser/full-ui-audit/.

November 24 · Local PC · 8.2 session navigation. The combined panel, customer billing, host setup and account identity suites passed all 173 tests in one run (754.704 seconds). The isolated browser checks covered both signed-in roles, signed-out routes, server-side expiry, incomplete MFA, cross-tab sign-out and a normal restart with the same Chromium profile. After reloading the local web process, anonymous HTTP checks confirmed private no-store responses on home and pricing and an Accounts redirect to login. Evidence: data/product_platform/browser/public-session-regression.log.
