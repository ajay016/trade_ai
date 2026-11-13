# Real-account activation recovery repair — November 13, 2026

Existing **Local PC phases 8.6c / 8.6e–f / 8.8c**. This repairs activation integration; it is not a new phase or a change to trading policy.

## Cause and changes

1. The real login was verified, but activation calls read-only reconciliation before starting a worker. That shared recovery function still required `demo=True`. It rejected a correctly bound real account with `P2_DEMO_ACCOUNT_OR_TERMINAL_INVALID`. Recovery now uses the same `account_mode_allowed` check as entry. Product account identity/environment checks remain mandatory; the legacy demo runner still rejects real accounts.
2. The actual read-only check then exposed `P2_DEMO_EXECUTION_STATE_MISSING`: the account had one existing manual position and no bot trading history. First product recovery can now initialize empty engine state only when the native ledger has no attempts and every existing position/pending order is positively classified as manual. Existing bot attempts with missing history, foreign EA exposure and uncertain results remain blocked. Manual positions are not adopted or modified; their existing risk/margin checks remain unchanged.
3. Activation failures use readable panel feedback rather than exposing the raw recovery code. Detailed internal codes remain available for diagnosis.

The earlier test gap was in the activation/reconciliation launcher: simulated real-mode entry and management tests existed, but the runtime recovery suite had only run in demo mode. The runtime tests now run in both modes.

## Evidence

Before the first fix, both real-mode launcher recovery tests failed with the exact reported error. After the mode fix, a new first-activation/manual-exposure test reproduced the second error before its fix.

**139 distinct tests passed:** 68 account-mode tests, 61 demo-runtime/legacy-recovery/manual-exposure tests, 8 panel-feedback tests and 2 Chromium browser tests. Browser tests covered card/detail failures in both modes without reload and the existing real-mode activation controls at desktop/tablet/mobile widths. Tests use isolated fake broker modules and disposable PostgreSQL fixtures; simulated real-mode tests do not send real-money orders.

The actual account's read-only recovery passed at **2026-11-13 05:54:46 UTC** with `ACCOUNT_RECONCILED_START_SEPARATELY`, **1 open position, 0 pending orders, 0 orders sent**. The approved risk-settings digest was unchanged and no account runtime-control row was created. Trading remains inactive. The check saved recovery evidence and initialized empty bot state without claiming ownership of the manual position. No trading worker or gateway was restarted; no ML changes.

## Use the panel

Refresh **Accounts → your real-account card**. When you intend to begin real trading, choose **Activate trading**. Activation reruns the current connection, funding and authorization checks before starting; a passed recovery check alone is not a running worker. Confirm the card reaches **Listening for signals**, or read the displayed failure. This repair did not click Activate or start trading for you.

No new environment variables, migrations or startup commands are required.

## Repeat isolated tests

From the `trade_ai` project folder in PowerShell:

```powershell
.\venv\Scripts\python.exe -m unittest discover -s tests -p test_p2_account_modes.py
.\venv\Scripts\python.exe -m unittest discover -s tests -p test_p2_account_runtime.py
.\venv\Scripts\python.exe -m unittest discover -s tests -p test_p2_open_recovery.py
.\venv\Scripts\python.exe -m unittest discover -s tests -p test_p2_manual_exposure.py
.\web\.venv\Scripts\python.exe web/scripts/test_product.py portal.test_recovery_feedback portal.test_browser.TemplateBrowserTests.test_activation_readiness_failure_demo_real portal.test_browser.TemplateBrowserTests.test_real_account_activation_uses_same_customer_controls_without_orders
```

The native tests verify mode matching, manual coexistence, missing/uncertain history, permission guards and no recovery sends. Product tests verify readable AJAX feedback without page reload, inactive Resume, retryable Activate, and demo/real screen behavior. The product runner uses isolated PostgreSQL on port 55438, never the operational database.

Optional owner diagnostic equivalent (substitute the account/configuration identifiers):

```powershell
.\web\.venv\Scripts\python.exe web/manage.py product_account_configuration list --owner platformowner --account ACCOUNT-UUID
.\web\.venv\Scripts\python.exe web/manage.py product_account_configuration reconcile --owner platformowner --account ACCOUNT-UUID --configuration CONFIGURATION-UUID
```

`reconcile` checks and records broker evidence without starting trading or sending orders; normal activation remains available through the account card.

## Remaining work by category

- **Local PC:** these reproduced activation defects are repaired. This check does not prove real-money execution, which was explicitly excluded. Existing conditional 2x/3x broker-fill acceptance and historical evidence limits remain as previously documented; no new phase added.
- **Live server:** existing deployment/capacity/operational acceptance remains separate.
- **Payment + email:** no changes in this repair.
