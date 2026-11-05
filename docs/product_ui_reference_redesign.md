# Reference-led panel redesign - November 5, 2026

## Local PC
- 8.2 R5: reproduce the owner-provided eSIM reference shell, row cards, filter bands,
  separate pagination surfaces, custom controls and readable type. Implemented and tested locally.
- 8.2 R6: retain the reference graphite/lime palette and add Glacier blue as a
  selectable preset. Both are in themes.css; the header Appearance menu selects
  them and stores only a browser preference. No account policy setting is touched.
- 8.2 R7: desktop/tablet/mobile journeys across owner/customer/account operation
  pages, theme persistence, row shapes, sorting and server paging. Passed locally.

## Reference and palette provenance
Read-only reference: E:/Work and Projects/NSU/freelancing_projects/esim_website.
Inspected design_reference/components/tokens.css and panel.css, plus
base_template/static/assets/css/nomadly_design.css and nomadly_table.css.
The reference project was not modified. Its actual graphite override is #2f3337
(not the earlier #0e100f token). Saved reference: canvas #f0f2ea, white surfaces,
header band #e7e9e1, line #dde1d2, lime #c9f73a and soft lime #f1fbd6.
Glacier: canvas #f0f3f6, sidebar #2c343d, accent #b9ddf7, band #e5ebf1.

Shell: inset rounded fixed sidebar and sticky rounded header, 14px gutters,
18px surfaces. Tables remain semantic HTML with border-collapse:separate,
0/3px row spacing, rounded end cells, bordered row cards and a muted header band.
Default 10 rows and server-side sorting/filtering/pagination stay intact.
No reference-brand logo, product data, exports or unsupported operations are copied.

## Live server
No deployment performed. Deploy versioned templates/static assets together.

## Payment + email
Existing screens restyled only; provider/email behavior unchanged.

## Running
Use the existing Django server at http://localhost:8000/overview/ or /accounts/.
Select Appearance -> Ivory jade or Reference lime. No npm and no migration.
Commands remain in product_project_start_commands.md.

## Verification
70 tests passed in 227.586 seconds against isolated PostgreSQL and Chromium:

```powershell
.\web\.venv\Scripts\python.exe web/scripts/test_product.py portal tests.test_browser_foundation billing.test_payment_paging operations.test_setup_status
```

This checks authentication, permissions, customer/owner navigation, payment
screens, account setup, server paging, selects and date controls. The expanded
redesign journey checks 21 routes at 1440, 768 and 390 pixels (63 page/viewport
checks), bounded desktop fields, no page overflow, row geometry, serials,
10/25 row choices and palette persistence. It also passed separately after the
final tablet/maintenance styling corrections. Screenshots use test fixtures,
not real customer or broker data, under data/product_platform/browser/reference-panel/.
Desktop screenshots also show both presets at 1920 x 1080.

No eSIM project files, trading processes, risk settings, ML, credentials or
product database records were changed. This verifies the UI, not trading or
deployment acceptance. No schema migration or new environment variable is needed.


## 8.2 R8 - section repair and Ivory jade
The owner found populated broker reports missing their card surfaces. The shared
`.panel:has(>.table-scroll)` rule wrongly removed the container whenever a table
was present. Removed that rule globally: mixed forms/text/tables retain their
section border, padding and background on every panel page.

The shared broker report now has an account header and capture timestamps, an
account summary, captured positions, and captured history. Money uses two decimals;
prices and lots lose padding/scientific notation without rounding meaningful digits.
Dates show readable UTC with no internal microseconds. All changes are display-only.

The new default is Ivory jade: warm ivory #f4f3ee, white cards, charcoal #252e2b,
deep jade #176b57 with white action text, pale jade #e8f3ed, and muted stone table
headers #eeeee6. Mint #a5dfc4 is used for accent text on dark authentication panels.
Reference lime stays available. Retired Glacier browser selections fall back to
Jade; an explicitly saved Reference selection remains unchanged.

Six targeted formatting/authentication/browser tests passed (51.410 seconds).
The 21-route responsive journey now asserts section surfaces/borders/padding,
not just page visibility. Populated broker reports are checked at 390, 768 and
1440 pixels on Overview and Accounts, with a direct account report check too.
Screenshots: data/product_platform/browser/section-repair/.
Broader regression: all 72 tests passed in 239.826 seconds using the command above. Django system check: no issues. The screenshots were inspected at desktop and phone widths.

Calculated palette contrast: white/jade 6.41:1; muted/ivory 4.82:1; sidebar text/charcoal 8.98:1; mint/charcoal 9.27:1. These cover the principal text pairs, not a claim of a complete accessibility audit.


## 8.2 R9 - full-width filters and account multiselect (November 6)
The owner's first Reports visit exposed two visual defects missed by the earlier
visibility/overflow checks: the general 1080px form cap had higher specificity
than the filter rule, and generic input borders decorated Select2's internal
search field as a second input. The form cap now excludes table-filters; filter
surfaces fill their containing section while ordinary entry forms remain bounded.
The Select2 internal search is undecorated, with one outer control border, a focus
ring, and wrapping selected-account chips. Applies to shared controls on all pages.
Ivory jade and Reference lime are unchanged.

New browser acceptance checks empty and two-account selection at 1920/1440/768/390,
full filter width against its container, the absence of the nested border, chip
wrapping, selection persistence after submission, removal, and populated results.
Actual screenshots inspected: data/product_platform/browser/report-filters/.
Validation command:
```powershell
.\web\.venv\Scripts\python.exe web/scripts/test_product.py portal.test_browser.TemplateBrowserTests.test_report_filters_full_width_and_multiselect_without_nested_input portal.test_browser.TemplateBrowserTests.test_numbered_tables_select_search_and_custom_calendar portal.test_browser.TemplateBrowserTests.test_studio_redesign_compact_forms_serials_and_responsive_screens portal.test_tables
```
No broker connections, orders, risk settings or ML changes. No new run command;
refresh /trades/ with Ctrl+F5 to load the versioned CSS. Result recorded below.

Result: all 14 tests passed in 68.541 seconds; Django system check clean. Includes the 21-route x 3-width shared panel journey and SQL paging/filter/privacy checks. Desktop and phone screenshots inspected.


## 8.2 R10 — populated whole-panel audit (November 6)
Current colours retained. Added a synthetic-data browser inventory across 70
owner/customer/public page-role combinations at desktop, tablet and phone widths.
Fixed detached operational labels, mobile receipt reviews, clipped maintenance
fields/selectors, compact desktop fields, tablet maintenance dashboard columns
and wrapping secondary navigation. See [product_ui_audit_20261106.md](product_ui_audit_20261106.md)
for exact coverage, results and limitations.
