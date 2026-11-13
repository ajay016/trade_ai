# Verification feedback and activation controls — November 13, 2026

Existing local phases **8.2 / 8.4f**: presentation defects repaired; no new phase or trading-policy change.

## What changed

- A repeated verification after a recorded successful demo or real login now says **Already verified successfully**, displays the recorded time, and explains that no new verification ran. The existing five-minute interval remains unchanged. Failed verification/backoff still produces an error; an old successful timestamp cannot disguise a newer failure. The non-JavaScript response also uses readable feedback.
- Resume trading is hidden and disabled before activation. Scoped CSS prevents generic form layout from overriding the HTML hidden attribute. Activate/Disable responses update Resume immediately; heartbeat updates keep the same rules. Existing backend authorization still rejects recovery for disabled accounts.
- Versioned CSS/JavaScript URLs ensure a page refresh loads the repaired controls.

## Verification

**30 distinct tests passed:** 20 enrollment/browser tests plus 10 existing runtime-control/recovery tests. Browser coverage includes customer and owner views, demo and real fixtures, account cards/details/connection screens, and 1440/768/390 px layouts. Tested async feedback without navigation, immediate Activate/Disable visibility, active-account recovery, and genuine verification failures. Non-JavaScript requests and preserved verification timestamps/cooldowns were also checked.

All execution/activation in browser tests used disposable fixtures and mocked broker/process boundaries. The isolated PostgreSQL test cluster runs on **55438**. It was initially stopped and completed crash recovery after startup; the initial connection failure was infrastructure-related, not a product-test result. No tests ran against the operational database. Mobile screenshots were recaptured after waiting for the sidebar's resize transition to finish.

Read-only operational DB check confirmed the owner's real account remains `LIVE_LOGIN_VERIFIED`, with no running activation request. No real account was activated, no broker orders or verification probes were sent to an operational account, and no trading worker was restarted. Risk settings and ML were untouched. No environment variables or migrations are required.

## Use it

Refresh **Accounts → your account → Connect account**. A successful connection stays successful if Verify is clicked during its repeat-check interval. Before activation, the account shows **Activate trading**, without Resume. After activation, **Disable automation** is available, and Resume is available for recovery when needed; a healthy worker shows Listening for signals instead.

## Repeat the tests

From the repository folder in PowerShell:

```powershell
.\web\.venv\Scripts\python.exe web/scripts/test_product.py operations.test_enrollment.EnrollmentTests portal.test_browser.TemplateBrowserTests.test_verified_cooldown_feedback_demo_real_owner_customer portal.test_browser.TemplateBrowserTests.test_resume_visibility_tracks_activation_demo_real portal.test_browser.TemplateBrowserTests.test_secure_demo_enrollment_customer_and_owner_flow
.\web\.venv\Scripts\python.exe web/scripts/test_product.py operations.test_runtime_controls portal.test_browser.TemplateBrowserTests.test_customer_resumes_from_card_without_configuration_or_reload portal.test_browser.TemplateBrowserTests.test_real_account_activation_uses_same_customer_controls_without_orders
```

If the isolated cluster is stopped:

```powershell
.\web\.venv\Scripts\python.exe web/scripts/local_postgres.py start --bin "E:\Software\PostgreSQL18\bin"
```

Screenshots: ignored `data/product_platform/browser/verification-feedback/`. These contain synthetic test users/accounts only.

## Remaining scope

- **Local PC:** these two requested UI defects are fixed and tested. Previously documented trading acceptance limits are unchanged; UI tests do not prove broker execution.
- **Live server:** existing deployment acceptance remains separate.
- **Payment + email:** no change to the existing integration plan.
