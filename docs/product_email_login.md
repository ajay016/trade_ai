# Email sign-in — November 5, 2026

Phase 8.1 identity correction: product login and Django admin use email and
password. Signup asks for email and password. Existing custom accounts.User,
account IDs and passwords are preserved; internal usernames still identify
accounts in management commands. Owner MFA, email verification, throttling and
CSRF checks remain enforced. No database migration or environment change needed.

From the repository directory, start only the website:

```powershell
.\web\.venv\Scripts\python.exe web/manage.py runserver 127.0.0.1:8000
```

Open http://127.0.0.1:8000/login/ or http://127.0.0.1:8000/admin/.
Use the email saved on your product account and your existing password. Both
customers and owners then complete authenticator verification on a separate
screen; first-time users are guided through setup. This email is independent of the SMTP
sender address. Refresh an already-open login page to see the new form.
If you forgot the owner password, reset it privately:

```powershell
.\web\.venv\Scripts\python.exe web/manage.py changepassword platformowner
```

Verification (disposable PostgreSQL, not the product or trading database):

```powershell
.\web\.venv\Scripts\python.exe web/scripts/test_product.py accounts portal.test_home portal.test_browser.TemplateBrowserTests.test_identity_signup_verify_and_password_recovery portal.test_browser.TemplateBrowserTests.test_expired_session_and_owner_mfa tests.test_browser_foundation
```

Result: **60 tests passed in 71.217 seconds**. Includes email case/whitespace,
existing-password preservation, username-only rejection, inactive/unknown users,
wrong passwords, owner MFA, CSRF and throttling, plus Chromium navigation for
signup/verification/password recovery, session expiry, owner login and Django
admin/customer isolation. Tests use local in-memory email, not real delivery.

No trading controller was started/restarted and no risk or ML settings changed.
Owner MFA enrollment remains an operator setup step if not already completed.
