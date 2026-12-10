# Subscription testing and one-account access

Use two or three known customers with verified email addresses. Enrol them before they select a package. Keep one ordinary customer as a comparison and use a separate profile for the free-account test so that complimentary access cannot mask expiry.

If an email is on both lists in sandbox mode, its free fallback pauses while the tester membership is active. Removing the tester membership restores the regular complimentary rules.

| Phase | Deliverable | Acceptance |
| --- | --- | --- |
| 1 | Owner-managed Sandbox testers and One free account lists | Owner can add an email before signup and remove it. Customer requests cannot edit either list. Enrolment alone never settles a bill. |
| 2 | Sandbox invoice settlement for verified testers | Match the invoice owner, checkout environment, amount and payment evidence. A fully funded sandbox receipt settles the test invoice once. An owner can explicitly simulate full payment on a tester checkout when the provider returns zero. Keep test settlements identifiable and outside cash receipts and refunds. |
| 3 | Subscription lifecycle controls and acceptance | Exercise first purchase, renewal, upgrade, prepaid downgrade, expiry, interruption of account access and resubscription. Provide an owner control for ending a test period without touching a customer's real paid period. |
| 4 | Complimentary one-account entitlement | Active packages take precedence. With no active package allow one eligible account. Require account selection if several are saved, enforce the cap on the server, and retain debt, identity and broker restrictions. |
| 5 | External acceptance | Run with the owner's verified pilot customers through ngrok, test customer and owner screens, and record provider versus simulated evidence. The live two-account listener test remains separate until both broker accounts are eligible. |

## Run the pilot

For a registered customer, open the relevant list and search by first name, last name or email. Select the matching profile, check its email and choose **Add tester** or **Add customer**. Already enrolled profiles are omitted from that list's results. **Remove** ends that membership and makes the profile selectable again. For someone who has yet to register, expand **Add an email before signup**. This reserves access for the verified address and does not send an invitation email.

1. Sign in as the owner and open **Customer access** directly below **Customers** in the sidebar. On mobile, open **Menu → Customer access**. The page is also available under **Plans & payments** at `/billing/customer-access/`. Under **Sandbox subscription testers**, add the two or three emails before the customers select a plan. Use fresh test profiles. An invoice with an existing checkout keeps its original eligibility, and earlier real payments prevent test settlement on that subscription.
2. Have a tester register, verify their email, choose a package and click **Pay now**. Choose a package above the selected network's NOWPayments minimum. Use only the sandbox. A complete, fully funded provider receipt settles the tester's invoice automatically. A zero-value receipt remains in review.
3. To exercise the rest of the journey after a zero-value simulation, open **Customer access → Sandbox subscription controls**. Match the email, invoice and amount, then choose **Simulate full payment**. This uses normal subscription and account allocation rules. Eligible connected accounts can start automatically. For a billing-only pilot use profiles without a live trading account.
4. Check the customer checkout for **Test payment** and the package in **Subscription**. Test an early renewal or request a plan change. A prepaid downgrade takes effect at its original boundary. On an active monthly test period or trial, choose **End test period now** to exercise expired access immediately. This control advances the monthly period past grace and preserves issued receipts. A pending package change must finish before using it. Use the normal package or renewal flow to return.
5. Use a separate profile under **One free account** to test complimentary access. If several real accounts are saved, select one on **Subscription**. Disable its automation before switching an existing selection. Paying for a package replaces the free limit with the package limit. An overdue renewal, daily profit debt, billing hold or original-profile debt can still block trading.
6. End any active test monthly period before removing the tester if access should stop immediately. Removing an email prevents future test settlements. It does not void a previously applied invoice or undo a real payment.

## Verification record

November 30 completed the external signed-in return with a newly enrolled billing-only tester. The owner’s pre-existing enrolled customer had a paid term and a connected account. The provider returned the tester to the panel on the same HTTPS ngrok origin. A zero-funded receipt left the Solo invoice unpaid. An explicit sandbox settlement updated the open result, receipt and subscription to one paid month with zero outstanding. See the November 30 [handoff](current_project_handoff.md) for evidence. The existing customer's subscription and trading account were not used.

On November 26 the disposable pilot invoice ending in `d75e0434` reached NOWPayments through ngrok. The signed notification returned HTTP 200. The fetched USDTBSC receipt reported zero paid and no credit. The owner simulation then produced a test receipt with zero outstanding and paid access. The owner expiry action returned the same customer to expired access. No real payment, customer enrolment or broker order was used in this run.

The local panel has billing migration 0027. The pilot uses the existing NOWPayments environment settings. No additional secret or environment variable is needed. Acceptance with the owner's invited customers and the separate live two-account worker test remain open.

The billing, identity, trading registration and execution-access regression run passed 310 tests together. The final focused run passed all 13 pilot cases, including signup and email verification, direct checkout handoff, full and zero receipts, duplicate delivery, monthly renewal, prepaid downgrade, profit-sharing debt, expiry, re-enrolment protection and complimentary access. Chromium exercised both owner lists at desktop and mobile widths. Django reported no missing migrations. These runs use disposable customer records and do not establish native MT5 listener state.
