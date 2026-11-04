# Sign-in design and two-step verification — November 5, 2026

Phase 8.2 sign-in UI and Phase 8.1 identity: shared Django-template authentication
design for the customer workspace and owner admin. Dark teal identity panel,
warm white form area, responsive phone/tablet layouts, labeled fields, keyboard
focus, password visibility controls, and consistent registration/recovery pages.
No external fonts, trackers or JavaScript framework required.

Both roles follow the same flow:

1. Open `/login/` (customer or owner workspace), or `/admin/` (owner only).
2. Enter email and password. The initial form has no authenticator field.
3. On first use, scan the private QR code with an authenticator app (or enter
   its setup key), then enter the generated six-digit code. Enrolled users see
   only a verification-code prompt after their password is accepted.
4. Verification opens the permitted workspace. Customer accounts cannot enter
   owner administration.

No authenticated session is granted at the password-only stage. The pending
challenge expires after five minutes, is bound to the account/password hash,
and stores any pending setup key encrypted. QR responses are session-protected
and non-cacheable. Existing MFA verification prevents code replay and limits
failed attempts. Enrollment cannot overwrite an existing device. Changing a
password invalidates its pending challenge. CSRF protection remains enabled.

The legacy setting `WEB_REQUIRE_ROOT_MFA=1` now protects both roles. It remains
enabled; the actual .env has not been edited. The legacy RootAuthenticator table
and root_mfa_version session key are retained to preserve existing enrollments.
Production cannot disable MFA with that environment variable. Existing customer
sessions without MFA must sign in and enroll before accessing protected pages.
The JSON API also requires MFA when enabled. Lost-device owner recovery retains
the documented server command; a customer self-service lost-device recovery flow
is not included in this change.

Start only the website from the project directory:

```powershell
.\web\.venv\Scripts\python.exe web/manage.py runserver 127.0.0.1:8000
```

Open http://127.0.0.1:8000/login/ and refresh an existing tab. No database
migration, trading restart, broker connection or risk change is required.

Tests use disposable PostgreSQL and Chromium; no real emails or orders:

```powershell
.\web\.venv\Scripts\python.exe web/scripts/test_product.py accounts portal.test_auth_design portal.test_home portal.test_browser.TemplateBrowserTests.test_identity_signup_verify_and_password_recovery portal.test_browser.TemplateBrowserTests.test_expired_session_and_owner_mfa tests.test_browser_foundation
```

Screenshots are saved locally under data/product_platform/browser/signin-*.png
and owner-signin-*.png at 360, 390, 768 and 1440 pixels. Secret setup screens are
not saved as screenshots. This change redesigns authentication screens; it does
not represent a complete redesign of every owner administration page.

Validation: the combined run covered 71 tests, with 70 passing and one browser
assertion checking the QR image before it finished loading. Corrected that test
to wait for the decoded image, then reran all 11 two-step/security/design tests:
11 passed in 5.297 seconds. All 71 distinct checks now have passing results.
Desktop, tablet and mobile screenshots were visually inspected. An earlier QR
dependency error was fixed by using the existing SVG image factory, with no new
dependency. No real email, trading action or production enrollment was performed.
