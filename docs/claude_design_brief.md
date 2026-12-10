# SignalDesk design brief for Claude

Act as the lead product designer, UX writer and frontend engineer for SignalDesk. Design for the whole product so visitors, customers and operators recognise the same application. Start with the public homepage and packages page. Show me two genuinely different layout directions with representative desktop and mobile mockups, actual headline and body copy, and a populated package comparison. Explain the trade-off and recommend one. Let me choose before implementing either direction.

## Understand the product

SignalDesk connects a Telegram signal channel to individual Exness MetaTrader 5 accounts. Each eligible account listens through its own Windows terminal and worker. The same signal can produce a broker fill on one account and a skip or rejection on another. Each account has its own lot rules and readiness checks. Traders need to know whether an account is listening, what it did with a particular message and why. A verified login, an active subscription, a listening worker and a filled order are four different facts. Use precise language for each.

There are three experiences to design:

- **Public website.** A visitor should quickly understand the product, see a credible example, compare packages and create an account. Signed-in visitors should see their workspace and sign-out action. A guest selecting a package goes through authentication with the offer selection preserved.
- **Customer workspace.** Customers verify their email, enter their panel and select a trial or buy a package. Signup alone grants no trading access. Customers connect their own accounts using MT5 login, trading password and exact server. The product checks the account type and, where required, Exness partner affiliation. Customers manage account automation and lot rules, inspect signal decisions and trades, and review invoices and renewals. Expired access or unpaid dues must have a plain-language explanation and a visible way to resolve them. Customers must retain access to history and billing.
- **Owner workspace.** Owners manage their own accounts separately from customers’ accounts. They can open a particular customer’s accounts, subscription, payment records and trading history. They manage packages, trials, manual receipts, brokers, workers, terminal capacity and incidents. Make high-frequency actions easy to find. Keep technical commands and operator diagnostics within the appropriate owner screens.

## Design the buying decision

Read published offers and terms from the existing billing catalogue. The product supports an optional trial, monthly plans with configurable allowances, a profit-sharing package and a custom sales enquiry. A customer can go straight to a paid plan. Trial eligibility is enforced by the backend. The planned commercial lineup is documented in docs/packages.md; the running catalogue supplies the actual names, currencies, prices, limits and rates displayed to visitors.

A monthly card should make the price, billing interval and account allowance immediately comparable. Profit sharing has a one-time joining fee plus a platform percentage of qualifying daily net profit across the customer’s accounts. Fully closed qualifying positions count. The percentage applies to the full daily net only when it exceeds the configured minimum. Show the fee, percentage and threshold together. Use the individual customer’s applicable terms in private billing views. Keep invoices and payment actions easy to reach, including the paginated contributing trades for a daily invoice. Only present payment methods actually available.

When subscription access resumes, eligible accounts can start automatically. If the customer has more accounts than the new package permits, explain how many they can select. The local single-account payment-to-listening test passed. The operational two-account test is open pending a second partner-affiliated, broker-permitted account. Design around accurate states and avoid promises about fills, returns or universal activation.

## Design and delivery expectations

Write the copy. Explain what visitors can do, what stays under their control, how accounts behave differently and what they will pay. Use a clearly labelled illustrative signal journey with a fill and a skip reason. Make examples recognisably separate from real customer activity. Use the product’s actual capabilities and avoid invented performance figures or testimonials.

Give each page a layout suited to its job. Plan cards should work with one offer, several offers, long names and uneven descriptions. Keep the essentials visible on a phone. Make primary actions recognisable as buttons. Use accessible dialogs for small edits, field-level explanations for errors and immediate pending, success and failure feedback for longer actions. Motion should clarify navigation or state changes and respect reduced-motion preferences. Store imagery in the project’s static assets.

Work in the existing trade_ai Django application. Read AGENTS.md, docs/current_project_handoff.md and docs/packages.md, then inspect the current public templates, authentication handlers, catalogue, and both panel shells before proposing changes. Reuse existing URLs, role checks, forms, CSRF protections and backend validations. Keep this work within the design scope. Preserve trading, broker execution, risk, ML and payment processing. Use synthetic data and the isolated test database for design QA. Keep credentials and real customer information out of mockups.

For the approved implementation, render the actual pages on desktop, tablet and mobile. Test signed-in and signed-out navigation, offer selection through authentication, keyboard access, reduced motion, overflow, and empty and populated states. Deliver screenshots, the exact tests run and any unresolved limitations. Start with the public design review before moving into customer and owner screens.
