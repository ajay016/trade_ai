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
Select Appearance -> Glacier blue or Reference lime. No npm and no migration.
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
