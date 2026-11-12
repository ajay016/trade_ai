# Customer verification repair — existing Phase 8.1

## Local PC

Implemented: verification send/failure timestamps and status, an owner-only
send/resend action on Customers with immediate feedback and no page reload,
pending-verification guidance after a correct-password login, and correct success
messages after registration and confirmation. Admin resends serialize on the
customer row and use a one-minute cooldown; customer/unauthenticated/MFA-missing
requests cannot use the control. It does not activate accounts or grant access.
No trading, account entitlements, risk settings or ML changes.

Tests: 36 initial targeted tests passed; 151 broader identity/billing/browser
tests passed; final 12 focused concurrency/browser checks passed (overlap, not
199 unique tests). Chromium completed signup, rejected unverified login with an
accurate explanation, owner MFA, SMTP failure/resend feedback, email confirmation,
customer MFA and customer overview. Wrong-password verification, replay/expiry,
CSRF, disabled users, owner-only access and throttling have regression coverage.
Desktop 1440, tablet 768 and mobile 390 screenshots were reviewed. A narrow-screen
table made the resend button awkward to reach; customer rows now become cards at
those widths. No browser JavaScript errors or page-width overflow were detected. A final Chromium repeat also exercised the send-failure action on mobile and successful resend on desktop.

The final login privacy/verification suite also passed 15 checks after matching password work for unknown accounts.

These use disposable PostgreSQL on 55438 and in-memory email. They prove the
application flow, not delivery to a real mailbox. Local product customer remains
unverified until they confirm their actual email themselves.

### Use the panel

1. Sign in as the owner; open **Customers** (`/users/`).
2. Find the customer by email. Read the **Email verification** status and timestamps.
3. Click **Send verification email**, or **Resend verification email** if already sent.
4. The result appears beside the customer without reloading. Wait at least one
   minute before another resend. On network uncertainty, refresh to check status
   before retrying. On failure, correct the sender configuration first.
5. The customer opens the link, confirms their signup password, signs in and
   completes authenticator setup. Verified customers have no resend action.

“Sent” means the email server accepted the message. It does not mean delivered,
read or verified. Previous send history before this repair cannot be reconstructed;
“no recorded send” does not claim no historical email was ever sent.

### Optional operator commands

Run from the repository folder; replace CUSTOMER-UUID with the product public ID.

```powershell
.\web\.venv\Scripts\python.exe web/manage.py product_customer_verification --owner platformowner --customer CUSTOMER-UUID
.\web\.venv\Scripts\python.exe web/manage.py product_customer_verification --owner platformowner --customer CUSTOMER-UUID --send
.\web\.venv\Scripts\python.exe web/manage.py product_email_check
.\web\.venv\Scripts\python.exe web/scripts/test_product.py accounts portal.test_customer_verification_browser portal.test_auth_design portal.test_mfa_recovery_browser billing
```

No database migration or new environment variables. Existing Gmail App Password
instructions in `web/.env.example` remain applicable; broker examples unchanged.

## Payment + email

Resolved at 07:31:37 UTC on November 12 after the owner replaced the sender App Password in web/.env. SMTP authentication passed and Gmail accepted the pending customer verification email. The send timestamp is saved; inbox receipt and the customer completing verification remain unconfirmed. Reloaded only the Django website to load the new credentials; /login/ returned HTTP 200. No verification bypass or customer password reset. The earlier SMTP 535 rejection is retained as historical diagnostic evidence.

## Live server

Production email/domain delivery remains a deployment check. This repair does not
complete hosting or production acceptance. No new phase numbers.
