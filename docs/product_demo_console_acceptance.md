# Owner demo controls and account acceptance — November 6

## Local PC

| Phase | Result | Limit of the evidence |
|---|---|---|
| 8.4f | Active root-owned MT5 accounts pass the billing check automatically at registration and before dispatch. A customer still needs their own entitlement when an admin manages their account. | Disabling the owner or removing the root role takes effect on the next check. Broker, account and risk checks still apply. |
| 8.6c.3b | Exness and IC Markets both returned DEMO_LOGIN_VERIFIED and ACCOUNT_PREPARED_NO_ORDERS. Each has a reviewed channel route and matching approved policy. Telegram sign-in was verified. | Setup alone cannot dispatch an order. |
| 8.6e–f | The owner console runs the original Exness CLI. It shows heartbeat, halt, recovery, private messages, and retained incident evidence. Start, Stop and Restart were exercised with an isolated process. Read-only recovery against Exness returned P2_DEMO_RESTART_CHECK_PASSED with zero open positions, pending orders or orders sent. | Actual broker recovery was checked while flat. A full order-enabled two-account lifecycle and uncertain-send recovery are still open. |
| 8.5e | A 31-day broker capture returned 294 Exness deal rows and one IC Markets row. Twelve Exness trade rows lack evidence tying them to the bot. | A broker deal row may represent cashflow or one part of a trade. It cannot by itself establish a complete bot trade. |
| 8.6g | Resource readings cover two idle terminals on this PC. The latest measured pair used about 325 MiB combined. | Loaded execution delays, available terminal capacity and sustained multi-account traffic still need measurement. |
| 2.1–2.2 / 8.8c | The archive plus the October 30 journal cover nine distinct activity dates. | October 29 has partial coverage. The ten-day operational audit and broker-side two-account acceptance remain open. |

Real product flags at the check blocked new entries and kept native execution and live dispatch disabled. The original Exness controller was stopped. The two installed demo terminal applications were opened for broker checks. Risk settings and the ML project were outside this work.

The product also ran read-only account-worker recovery separately on each installed terminal. Exness passed; IC Markets returned P2_DEMO_TERMINAL_ALGO_TRADING_OFF. A direct read confirmed IC Markets was connected, in demo hedging mode, with account and expert permissions enabled, while the terminal Algo Trading switch was off. The configuration screen now shows the reason and how to retry. No switch was changed. Both attempts sent zero orders.

Publisher setup passed twice for one reviewed Telegram stream feeding both account routes. The second run reused its encrypted publish-only credential. Local gateway TLS configuration was verified. Neither result establishes that a gateway process is accepting messages.

The full Django suite passed 590 tests. After the publisher UI was added, a browser test exposed a button named action shadowing its form URL. The fix passed all 19 focused configuration and browser tests, including clicking the button without a page reload. Eleven open-position recovery tests and 22 native broker tests passed after the terminal diagnostic changed.

## Open and test locally

Open **Operations → Exness Telegram demo controller** to see the original controller's status, messages, incident log and day coverage. Stop ends signal processing and leaves existing broker positions and orders in place. Recovery reconciles broker state and leaves a separate Start action. The product's **Close all** is a separate owner control.

Open **Operations → Telegram connection → Prepare publisher transport** to check the channel mapping and create or reuse a publish-only credential. Use the account setup centre to inspect each account's checks and routes. In the project folder, the website and disposable test commands are:

```powershell
.\web\.venv\Scripts\python.exe web/manage.py runserver 127.0.0.1:8000
.\web\.venv\Scripts\python.exe web/scripts/test_product.py
.\venv\Scripts\python.exe -m unittest discover -s tests -p test_p2_owner_console.py
```

For all equivalent operator commands see [website and product](product_project_start_commands.md) and [original controller](p2_project_start_commands.md). The web server command only starts the site.

## Live server

Windows hosting, TLS/service supervision, sustained capacity, monitoring and recovery still need testing in the deployment environment.

## Payment + email

Whop and crypto production acceptance await the domain and hosting. The local SMTP connection check failed before sending an email. Delivery remains unverified.
