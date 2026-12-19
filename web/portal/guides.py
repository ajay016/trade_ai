"""Public customer lessons. Stable slugs also identify optional videos and deep links."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Guide:
    slug: str
    category: str
    title: str
    summary: str
    steps: tuple[tuple[str, str], ...]
    question: str
    answer: str
    action: str
    path: str


GUIDES = (
    Guide('overview', 'Getting started', 'How TradeHum works',
          'Get to know your TradeHum workspace. Learn where to connect MT5, manage automation and check your account activity.', (
        ('Start with access', 'Register with an email you can check. Open Packages to request a trial or choose a subscription for the number of accounts you want to run.'),
        ('Connect an account', 'Open Accounts and choose Add account. Connect an eligible Exness MT5 account that you own. You can review the connection before enabling automation.'),
        ('Set your limits', 'Open Lot rules on the account card. Review how much volume each target can use and leave automation off until you understand the settings.'),
        ('Choose when to start', 'Activate trading applies to the selected account. Check the status on its card. An active account may have periods with no new trades.'),
        ('Check the outcome', 'Open Trades & reports to review your activity alongside your broker records. Trading can lose money, even when automation works as intended.'),
    ), 'Does signing up start trading?', 'No. Registration creates your profile. Connecting MT5 and enabling automation are separate actions.',
          'Compare packages', '/pricing/'),
    Guide('trial', 'Getting started', 'Request a free trial',
          'Find out when your trial starts, which emails to expect and what to do while your request is under review.', (
        ('Create your profile', 'Choose Create account and enter your details. Use an email address you control. You will need it for verification and trial updates.'),
        ('Verify your email', 'Open the message from TradeHum and choose Verify email. If it is missing, check spam and use Resend verification before trying to register again.'),
        ('Request the trial', 'Sign in and open Packages. Find the Free trial card. Check the duration and account allowance, then choose Request free trial.'),
        ('Wait for review', 'Check your inbox for the request receipt. Reviews usually take one to two days. A pending request reserves no space and uses none of your trial time.'),
        ('Read the approval', 'The approval email gives the start and end times in UTC. Your trial starts at approval. Follow the link to add your MT5 account.'),
    ), 'Why is the trial option missing?', 'Trial availability depends on the current offer and your previous access. Check Packages while signed in to the original profile.',
          'View trial options', '/pricing/'),
    Guide('connect', 'Accounts', 'Connect Exness MT5',
          'Match the server, login and trading password to one Exness account. Complete the connection before you enable automation.', (
        ('Check eligibility', 'Open Accounts and choose Add account. Select the correct account type if offered. Paid packages require an eligible real account. Check the Exness partner requirement first.'),
        ('Name the account', 'Enter a label that helps you identify the account. For example, use Practice for a demo account. The label is separate from your MT5 login.'),
        ('Copy the exact server', 'Find the server in the account details at Exness. Copy the full server name, including its final number, into the MT5 server field.'),
        ('Enter the MT5 login', 'Enter the numeric login and the trading password for that same account. Your website password and a read-only investor password serve different purposes.'),
        ('Check the result', 'Choose Connect account. Open View connection for the result. If setup is pending, keep your existing submission and wait for the email update.'),
    ), 'Why is trading unavailable after verification?', 'Login verification only confirms access. Check partner eligibility and trading permission separately. If MT5 disables trading for the login, ask your broker to review it.',
          'Read the Exness partner guide', '/exness-partner/'),
    Guide('activity', 'Automation', 'Check demo account activity',
          'Use a practice account to tell the difference between a verified login, active automation and a recorded trade. This example uses fictional data.', (
        ('Identify the demo account', 'Open Accounts and look for the Demo label. Here our example account is called Practice. Always check which account you are viewing.'),
        ('Check the connection', 'Find the verification badge on the card. A verified login means the connection check succeeded. Automation can still be off.'),
        ('Read the status', 'Listening for signals means automation is active. It does not mean a trade has opened or that a new trade is due.'),
        ('Find the report', 'Choose Reports on the same account. Check the selected account and the date range before you read the activity list.'),
        ('Compare your history', 'In our practice example, the report shows a broker record. Compare it with the history for that account in MT5. No live order was placed for this walkthrough.'),
    ), 'Why do my accounts show different activity?', 'Activity can vary between accounts. Check each account separately. If a record is missing, compare the same date range in MT5 before contacting support.',
          'Open Accounts', '/accounts/'),
    Guide('lots', 'Automation', 'Understand lot rules',
          'Read the equity table for a single account and see how the volume per target affects the total size of a trade.', (
        ('Choose one account', 'Find the correct account card. Disable automation before editing its settings, then open Lot rules. Check the account label at the top.'),
        ('Find the equity tier', 'Read Equity from in US dollars. Find the highest starting value that does not exceed the account equity. Read across to Lots per target.'),
        ('Count the targets', 'For example, two targets at 0.01 lots each would total 0.02 lots. This illustrates the calculation. It is not a recommended trade size.'),
        ('Review optional increases', 'The conditional increase option can raise volume for qualifying signals. Open How this works and review the conditions before deciding whether to enable it.'),
        ('Confirm the change', 'Review every edited row and the account name. Tick the confirmation and choose Save rules. Check the saved values before enabling automation again.'),
    ), 'Does a lot size set my maximum loss?', 'No. Volume is only one input. The price move, execution price and trading costs also matter. A stop order cannot guarantee an exact exit price.',
          'Review account settings', '/accounts/'),
    Guide('automation', 'Automation', 'Start or pause automation',
          'Check which account is listening, when to wait and how to stop new automated entries without assuming your positions have closed.', (
        ('Check the account', 'Open Accounts. Confirm the label, account type and server. Select View connection and resolve any login or permission warning first.'),
        ('Review lot rules', 'Return to the account card and open Lot rules. Verify the size for each target. Enabling a real account can result in real orders.'),
        ('Activate deliberately', 'When you intend to enable the selected account, choose Activate trading. Allow the checks to finish. An activation request by itself is not confirmation.'),
        ('Read the status', 'Listening for signals means the account can evaluate new signals. If you see Recovering, wait for an updated status and review the connection if the warning persists.'),
        ('Pause and check MT5', 'Choose Disable automation and confirm that automation is off. Check open positions and pending orders separately in MT5. Disabling automation does not close them.'),
    ), 'How do I restart it?', 'Review your account in MT5 first. Resolve any connection warning, then use Activate trading or Resume trading as shown on the card. Wait for Listening for signals.',
          'Open account controls', '/accounts/'),
    Guide('reports', 'Reports', 'Read your trade report',
          'Use one account and one time range to check a trade, separate cash movements and export a report.', (
        ('Choose the account', 'Open Trades & reports. Select the account you want to check. Use the same account label when comparing the report with Signal history.'),
        ('Set the time range', 'Choose the start and end dates in UTC. The end date is excluded. To include all of Monday, set the end date to Tuesday.'),
        ('Separate the records', 'Choose Trade deals under Record type to focus on trading. Use the deposit and withdrawal filter separately to understand cash movements. Apply the filters.'),
        ('Inspect individual rows', 'Compare the symbol, side, volume and net result. An entry and a partial exit can appear as separate records. Counting rows can overstate the number of trades.'),
        ('Export the result', 'Choose Export CSV for the filtered records. Check the collection period before comparing totals. Keep the file private because it contains account activity.'),
    ), 'What if a trade seems to be missing?', 'Check the account, UTC dates, origin and record type. Compare the broker history and collection coverage. A skipped signal will have no matching broker trade.',
          'Open Trades & reports', '/trades/'),
    Guide('packages', 'Billing', 'Choose a package',
          'Compare account allowances, recurring prices and the timing of a paid subscription before you confirm a purchase.', (
        ('Count your accounts', 'Decide how many eligible accounts you want to run. In Packages, open Filter by account count to narrow the choices.'),
        ('Compare pricing', 'Read the allowance and billing period on each card. Check whether the price covers a bundle or is charged per account. Look for a separate renewal price.'),
        ('Check the invoice', 'Select a package and review the invoice. Check the package name, discount, any credit and the amount due. The current invoice is the reference for this purchase.'),
        ('Confirm your access', 'After payment verification, open Subscription to check the active package and access dates. A pending payment still needs confirmation. Avoid starting a second checkout.'),
        ('Wait for reserved access', 'If space is unavailable, TradeHum emails you when your package is waiting and again when you can add accounts. Already submitted account details can remain in setup.'),
    ), 'Does registration reserve an account place?', 'No. A paid package can wait for enough capacity for its full allowance. A free trial needs approval. Check the package status and your email before submitting details again.',
          'Compare current packages', '/pricing/'),
    Guide('payments', 'Billing', 'Check payments and fees',
          'Review the invoice total and the payment status. Learn how a monthly charge differs from a profit-sharing fee.', (
        ('Read the breakdown', 'Check the invoice reference and the package name. Compare the listed price, any discount or unused credit, and the final amount due.'),
        ('Check the billing model', 'A monthly plan has a recurring price. For a profit-sharing plan, check the joining charge, the daily threshold and the percentage on the offer.'),
        ('Read the fee example', 'When the daily net profit exceeds the stated threshold, the share applies to the full qualifying amount. Open the fee example to review the calculation.'),
        ('Match the payment network', 'At checkout, confirm the currency and network shown by the provider. Check the amount and expiry before sending. Stop if your wallet shows a different network.'),
        ('Check payment status', 'Return to the invoice for the verified result. If the payment is pending, keep the reference and check its status. Do not pay a second time while it is being verified.'),
    ), 'What should I send support?', 'Include the invoice reference, the time and the status shown. Never share a wallet recovery phrase, authentication code or trading password.',
          'Check your subscription', '/subscription/'),
    Guide('safety', 'Accounts', 'Protect your account',
          'Know what to check before enabling a real account, how to pause and which details to keep private.', (
        ('Practise first', 'If a demo account is available, use it to learn the controls. A demo result cannot predict a real outcome. Leveraged trading can lose money.'),
        ('Check your settings', 'Review your equity tier, volume per target and any conditional increases. Larger volume increases the effect of a price move in either direction.'),
        ('Verify the destination', 'Check the account label and server before every activation. A verified login is different from permission to trade. Read any warning before proceeding.'),
        ('Keep control of orders', 'If you need to pause, disable automation on that account. Inspect open positions and pending orders directly in MT5 before deciding what to do next.'),
        ('Ask for help safely', 'Use the support details published on TradeHum. Include the account label, approximate time and a redacted screenshot. Keep passwords and verification codes private.'),
    ), 'Are profits guaranteed?', 'No. Signals may be skipped, prices may move and orders may fill at different prices. Review what happened in your broker account and reports.',
          'Read the terms', '/terms/'),
)
BY_SLUG = {guide.slug: guide for guide in GUIDES}
