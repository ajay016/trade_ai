# TradeHum packages

The six fixed monthly tiers below are priced in USD. Each covers up to the stated number of trading accounts for one customer. For offers already published, the cards display the currency, price and allowance from the owner's catalogue.

| Monthly package | Price per month | Maximum accounts |
| --- | ---: | ---: |
| Solo | $110 | 1 |
| Duo | $150 | 2 |
| Desk | $200 | 4 |
| Studio | $250 | 6 |
| Portfolio | $300 | 8 |
| Fleet | $320 | 10 |

**TradeHum Align — profit sharing.** The customer pays $18 once to join. The platform then earns a share of daily net profit from fully closed system positions across the customer's accounts. With a $10 minimum, a day ending at exactly $10 incurs no fee. Above $10, the percentage applies to the entire day's net profit. The owner sets the minimum, the share percentage and the account limit, and can override the percentage for an individual customer.

**Enterprise — contact sales.** Customers who need a custom account allowance or price can request a quote.

**Free trial.** The trial costs $0. The owner sets the duration and account allowance in **Plans & payments → Free trial settings**. The default allowance is one account. The homepage and pricing buttons display the configured duration.

## Card copy to paste

[Open the package copy buttons](packages-copy.html) to copy a paragraph and its formatted list directly into Quill. In Markdown previews with a copy icon, the block under each heading also copies as plain text.

For Solo through Fleet, choose **Fixed account limit** under **Pricing model** in either **Create monthly plan** or **Edit package**. Use the monthly price and maximum account count in each heading. Paste the paragraph and bullets into **Card description**, then save. The editor recognizes the plain-text bullets in this file and the formatted lists from the copy buttons. Prices, limits, trial duration and profit-share percentages appear separately on the cards.

### Solo · $110 monthly · 1 account

```text
Follow one MT5 account from the first signal to the final fill.

- Choose lot sizes for each equity range.
- Check whether your account is listening for the next signal.
- Open a skipped signal to see what kept it from trading.
- Look up an entry by date and check the broker's recorded fill.
```

### Duo · $150 monthly · 2 accounts

```text
See how the same gold signal played out on two accounts with different lot rules.

- Set position sizes independently for each MT5 login.
- Pause new entries on one account while the other keeps listening.
- Filter by account to compare fill prices and trade sizes.
- Review first- and second-target outcomes for each account.
```

### Desk · $200 monthly · 4 accounts

```text
Start your session with a clear view of which accounts are ready to trade.

- See connection and listening status on each account card.
- Give each account a label you'll recognize in reports.
- Trace a signal to the accounts that filled it or skipped it.
- Export a date range of broker activity for your session review.
```

### Studio · $250 monthly · 6 accounts

```text
Run different sizing rules across your accounts and see what each setup actually traded.

- Set an equity-based lot schedule for each account.
- Pause individual accounts between sessions.
- Review target outcomes alongside the original signal.
- Filter the broker report by account and date before exporting it.
```

### Portfolio · $300 monthly · 8 accounts

```text
Bring your accounts into one trading history and drill down when a result needs a closer look.

- Size trades against each account's own equity.
- Separate trading activity from deposits and withdrawals.
- Look up a trade by symbol or broker reference.
- Export the filtered records for your own reconciliation.
```

### Fleet · $320 monthly · 10 accounts

```text
Keep a larger group of MT5 accounts organized from the first status check to the end-of-day review.

- Identify each login by its account label and broker server.
- Spot accounts waiting for a connection or a trading permission.
- Inspect an individual account's signal history when a fill is missing.
- Export broker activity across the accounts in your review.
```

### Account bundle · configurable monthly offer

```text
Add capacity in bundles as you bring more MT5 accounts into the same workspace.

- Set lot sizes for each account using its own equity.
- Pause one account while the others keep listening.
- Compare filled and skipped signals by account.
- Check the account allowance and its monthly cost on your invoice.
```

### TradeHum Align · profit sharing

```text
Follow each day's result from closed positions to the amount you owe.

- Review each UTC trading day across your linked accounts.
- Only fully closed system positions count toward the daily net result.
- Open the daily invoice to check the percentage and the amount due.
```

### Free trial

```text
Try the daily workflow on an eligible account before choosing a paid plan.

- Connect MT5 and check the verification result in the account panel.
- Set the lot sizes you'd use at different equity levels.
- Follow a signal through to its fill or the reason it was skipped.
- Revisit your account history when you move to a paid package.
```

### Enterprise · contact sales

```text
Plan around the accounts you run today and the ones you expect to add next.

- Tell us how many MT5 accounts need to listen at the same time.
- Include your expected account growth in the enquiry.
- Request a quote for that allowance and review the terms before choosing.
- Explain whether you'll bring your accounts online together or in stages.
```

For Align use **Profit sharing**, for trial copy use **Free trial settings**, and for Enterprise use **Edit Enterprise card**. For an existing paid plan, choose **Edit package**. Saving only the description keeps the same published package and subscription terms.

## Additional points for later

These points are saved for future edits. The copy buttons use the shorter lists above.

### Solo

- Pause new entries when you want to sit out a session.
- Export the week's trades to review them in your own spreadsheet.

### Duo

- Give each login a familiar label so you can tell the two histories apart.
- Check the volume each account actually traded against the size you chose.

### Desk

- Open the target report to see how the first and second exits played out.
- Adjust lot sizes for one account while keeping the other accounts on their own rules.

### Studio

- Compare the volume filled on accounts with different equity levels.
- Look up a broker reference when you need to reconcile a particular fill.

### Portfolio

- Compare first- and second-target outcomes across the accounts you select.
- Narrow a busy trading day to one account to investigate a missed entry.

### Fleet

- Pause new entries on a single login while the rest of the fleet keeps listening.
- Trace a reported trade back to its MT5 reference during reconciliation.

### Account bundle

- See the charge and unused credit before paying for a mid-cycle upgrade.
- Prepay the next month so it starts when your current period ends.

### TradeHum Align

- At or below the daily minimum, the platform share is zero.
- Inspect the individual positions behind the charge.
- See how realized profit and trading costs contribute to the daily total.
- Deposits, withdrawals and independent manual trades stay outside the share calculation.

### Free trial

- Check whether the account is listening before the next signal arrives.
- Try pausing and resuming new entries from the account card.

### Enterprise

- Flag any logins still awaiting an Exness partner link when you discuss onboarding.

## Customer invoices and renewal

- **Pay now** in the customer panel header opens the earliest outstanding bill. The invoice shows the balance and payment options. The full history is under **Subscription → Your invoices** at `/billing/#invoices`.
- Each daily profit-sharing invoice includes the UTC trading day, daily net, platform percentage and the contributing closed positions across the customer's accounts. Select **View included trades** to jump to them. PostgreSQL returns ten positions per page. A correction links to the current accepted statement for its trading day.
- To prepay another month, select **Packages → Renew current package**. A full payment extends the subscription from its existing paid-through timestamp. The billing job can still prepare the renewal automatically in the final 24 hours.
- To prepay a downgrade, choose the lower monthly package in **Packages**, then **Pay package change**. The invoice shows the new cycle. Full payment reserves that cycle. The current price and account allowance apply through the end of the period already purchased. The new allowance takes effect at that boundary even when the billing job runs later. If the customer finishes paying after expiry, the new month starts at the actual payment time.

## Choosing a package and restoring accounts

A visitor can compare published offers on the home page and at `/pricing/`. Choosing an offer brings a guest to sign-in or registration. In the same browser, the panel highlights the chosen offer. Registration and email verification create a login only. A customer without paid access, including a current trial customer, lands on **Packages**. An administrator can open **Plans & payments > Customer preview** to see the cards.

Customers may buy a paid package immediately or choose the free trial. The trial requires the owner to enable trials and publish at least one package. Preparing an unpaid first invoice leaves a first trial available. A used trial or previous payment prevents a second trial. The configured trial allowance also applies while a larger first invoice awaits payment.

On confirmed payment restoring access, the system compares the number of saved accounts with the purchased allowance. When all fit, it requests automatic starts for eligible real accounts on their assigned Windows hosts. Previously running demo workers retain the existing recovery rules. Newly starting a paid account requires a real account. The card reports a pending activation separately from a worker listening for signals. Accounts lacking credentials still require connection.

When four saved accounts belong to a two-account package, all four records and their history stay in place. The customer opens **Billing > Choose trading accounts** and activates up to two. Disabling one frees a slot. The limit applies to simultaneous requests on different accounts. Billing blocks new entries during expiry. Workers can continue protecting existing positions.

### Local verification on November 22

The combined billing, signup, account, authorization, recovery and browser suite passed 363 tests on disposable PostgreSQL. A subsequent focused run passed 50 tests, some repeated from the larger run. It covered the final package cards, customer navigation, the Windows watchdog command with a simulated activation service, concurrent requests for the last slot, release and replacement, duplicate receipts, and the four-to-two downgrade. Public cards were checked at 390, 768 and 1440 pixels. Browser and worker fixtures used synthetic accounts. Observing a payment cause a real host worker to begin listening remains an operational acceptance step. No new environment variables are needed.

### Paid account activation on Windows

After a confirmed payment, open **Accounts** and read the status on each selected account. **Automatic activation pending** means the host still needs to check the account. **Broker trading permission required** means MT5 last reported that the account could not trade automatically. **View connection** shows connection details. The slot stays reserved and the host retries. A verified MT5 login alone does not establish trading permission. **Listening for signals** requires fresh worker and channel evidence.

The installed Windows host task checks paid starts even when all workers are stopped. A running host checks new requests in the background so one account waiting on MT5 does not block supervision of other accounts. Existing running hosts load this change on their next service load.

Two isolated real-account checks on November 22 exercised customer registration, signed Exness identity, a manual test receipt and the scheduled Windows entry point. Both accounts reported broker trading permission disabled. Each card showed the restriction and retained a scheduled retry without an execution approval. A broker-permitted customer worker reaching Listening after settlement still requires operational verification.

The follow-up regression run passed 88 billing, browser, worker supervision and access-status tests. Browser coverage included the restriction and its connection link at 390, 768 and 1440 pixels. The scheduled-start and slow-broker tests used simulated activation with real database reservations.

November 23 update: the operational one-account manual payment test passed on the local Windows host. A single test receipt took a verified real customer account from off to Listening for signals without an activation click. No funds were transferred or trades placed. See the [remaining-work checklist](product_remaining_work.md#november-23-status-after-the-manual-payment-test) for the two-account case.

### Editing a package

Open **Plans & payments → Edit package** to update the current offer. The currency dropdown contains USD. Existing customers keep their agreed price and allowance. The same edit link opens the latest catalogue terms after another save.
