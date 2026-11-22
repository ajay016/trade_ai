# SignalDesk packages

Prices are in USD. Each monthly price covers up to the stated number of trading accounts for one customer.

| Monthly package | Price per month | Maximum accounts |
| --- | ---: | ---: |
| Solo | $110 | 1 |
| Duo | $150 | 2 |
| Desk | $200 | 4 |
| Studio | $250 | 6 |
| Portfolio | $300 | 8 |
| Fleet | $320 | 10 |

**SignalDesk Align — profit sharing.** The customer pays $18 once to join. The platform then earns a share of daily net profit from fully closed system positions across the customer's accounts. With a $10 minimum, a day ending at exactly $10 incurs no fee. Above $10, the percentage applies to the entire day's net profit. The owner sets the minimum, the share percentage and the account limit, and can override the percentage for an individual customer.

**Enterprise — contact sales.** Customers who need a custom account allowance or price can request a quote.

**Free trial.** The trial costs $0 and allows one active trading account. The owner sets the trial length. When it ends, the customer can choose a monthly package or SignalDesk Align to continue.

## Customer invoices and renewal

- **Pay now** in the customer panel header opens the earliest outstanding bill. The invoice shows the balance and payment options. The full history is under **Subscription → Your invoices** at `/billing/#invoices`.
- Each daily profit-sharing invoice includes the UTC trading day, daily net, platform percentage and the contributing closed positions across the customer's accounts. Select **View included trades** to jump to them. PostgreSQL returns ten positions per page. A correction links to the current accepted statement for its trading day.
- During the final 24 hours of a paid monthly period, **Renew package** opens the renewal bill if one still needs to be prepared. Once issued, **Pay now** opens the bill. **Choose another package** opens the available offers. Package changes follow the existing paid-period and balance rules.

## Choosing a package and restoring accounts

A visitor can compare published offers on the home page and at `/pricing/`. Choosing an offer brings a guest to sign-in or registration. In the same browser, the panel highlights the chosen offer. Registration and email verification create a login only. A customer without paid access, including a current trial customer, lands on **Packages**. An administrator can open **Plans & payments > Customer preview** to see the cards.

Customers may buy a paid package immediately or choose the free trial. The trial requires the owner to enable trials and publish at least one package. Preparing an unpaid first invoice leaves a first trial available. A used trial or previous payment prevents a second trial. A trial allows one account, including while a larger first invoice awaits payment.

On confirmed payment restoring access, the system compares the number of saved accounts with the purchased allowance. When all fit, it requests automatic starts for eligible real accounts on their assigned Windows hosts. Previously running demo workers retain the existing recovery rules. Newly starting a paid account requires a real account. The card reports a pending activation separately from a worker listening for signals. Accounts lacking credentials still require connection.

When four saved accounts belong to a two-account package, all four records and their history stay in place. The customer opens **Billing > Choose trading accounts** and activates up to two. Disabling one frees a slot. The limit applies to simultaneous requests on different accounts. Billing blocks new entries during expiry. Workers can continue protecting existing positions.

### Local verification on November 22

The combined billing, signup, account, authorization, recovery and browser suite passed 363 tests on disposable PostgreSQL. A subsequent focused run passed 50 tests, some repeated from the larger run. It covered the final package cards, customer navigation, the Windows watchdog command with a simulated activation service, concurrent requests for the last slot, release and replacement, duplicate receipts, and the four-to-two downgrade. Public cards were checked at 390, 768 and 1440 pixels. Browser and worker fixtures used synthetic accounts. Observing a payment cause a real host worker to begin listening remains an operational acceptance step. No new environment variables are needed.

### Paid account activation on Windows

After a confirmed payment, open **Accounts** and read the status on each selected account. **Automatic activation pending** means the host still needs to check the account. **Broker trading permission required** means MT5 last reported that the account could not trade automatically. **View connection** shows connection details. The slot stays reserved and the host retries. A verified MT5 login alone does not establish trading permission. **Listening for signals** requires fresh worker and channel evidence.

The installed Windows host task checks paid starts even when all workers are stopped. A running host checks new requests in the background so one account waiting on MT5 does not block supervision of other accounts. Existing running hosts load this change on their next service load.

Two isolated real-account checks on November 22 exercised customer registration, signed Exness identity, a manual test receipt and the scheduled Windows entry point. Both accounts reported broker trading permission disabled. Each card showed the restriction and retained a scheduled retry without an execution approval. A broker-permitted customer worker reaching Listening after settlement still requires operational verification.

The follow-up regression run passed 88 billing, browser, worker supervision and access-status tests. Browser coverage included the restriction and its connection link at 390, 768 and 1440 pixels. The scheduled-start and slow-broker tests used simulated activation with real database reservations.
