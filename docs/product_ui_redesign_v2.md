# Product UI replacement — November 5, 2026

Historical iteration. Superseded by [product_ui_reference_redesign.md](product_ui_reference_redesign.md), based on the owner-provided eSIM panel.

Scope: replace the entire authenticated product visual system, not just spacing.
Keep trading behavior, risk policies, ML and permissions unchanged.

## Local PC
- 8.2 R1: new graphite/violet visual identity, navigation, compact command header,
  purposeful dashboard composition and shared operational shell. Implemented.
- 8.2 R2: compact multi-column forms, bounded desktop fields, custom controls,
  responsive tables and continuous server-rendered serial numbering. Implemented.
  Default/minimum page size is 10; optional sizes are 25, 50 and 100. Page-two
  serials begin at 11 when using 10 rows. Search and sorting remain server-side.
- 8.2 R3: apply consistently to every owner/customer/operation page and the Django
  maintenance admin; remove stale stylesheet ambiguity with asset versions.
  Implemented; authentication uses the same palette in its dedicated flow.
- 8.2 R4: test desktop/tablet/mobile browser journeys, page-two row numbers,
  form widths, tenant isolation and screenshots; fix failures and record results.
  Completed locally. Full run: 576 tests, with three outdated UI expectations
  (old color, logout label and 25-row page assumption). Those expectations were
  updated; all 18 affected/related tests passed in 31.291s. The other 573 tests
  passed in the full run. No remaining test failure from this change.

Browser evidence covers 11 owner/maintenance routes at 1440, 768 and 390 pixels,
plus existing customer, authentication, form-control and operations journeys.
Assertions verify no viewport overflow, desktop input widths at most 360px,
10-row defaults and page-two serials 11–20. Screenshots are local at
`data/product_platform/browser/studio-v2/`; desktop overview, maintenance users
and phone accounts were visually inspected after the compact-layout corrections.
Django migration check: no changes detected. No risk, broker/controller or ML
code/settings changed; no orders sent. This is UI acceptance, not trading acceptance.

### Design coverage
Graphite navigation, violet actions, lime brand accent, white surfaces and a
light neutral canvas replace the previous teal panel. Overview uses a short
six-account preview and links to the complete directory. Customer/admin screens,
worker setup, account configuration, hosting, subscriptions, reports and incident
history share bounded forms, compact tables and responsive navigation. Select2,
multiselect, date/range controls, buttons and pagination follow the same palette.
Native Django maintenance pages are themed without replacing their permissions
or CRUD behavior. No fake performance chart or sample production results added.

### Files and local commands
The shared design is `web/portal/static/portal/panel.css`; maintenance additions
are `maintenance.css` and `web/templates/admin/`. `presentation.py` supplies row
numbers, `tables.py` supplies bounded SQL pagination, and the portal templates
apply them. Overview and host-list presentation changes are in `portal/views.py`.

From the repository root:
```powershell
.\web\.venv\Scripts\python.exe web/manage.py runserver 127.0.0.1:8000
.\web\.venv\Scripts\python.exe web/scripts/test_product.py
```
The first command serves the website; the second uses the isolated PostgreSQL
test database and real Chromium journeys. Open `/overview/`, `/accounts/` and
`/admin/` on localhost:8000. Refresh existing tabs to load the versioned assets.

## Live server
No deployment changes. Deploy the tested templates/static files together and
collect static assets during the normal release.

## Payment + email
No integration or billing-rule changes. Payment screens receive the same design.
