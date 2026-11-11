# Readable activity and terminal-lock recovery — November 12, 2026

Existing phases **8.2 / 8.6e–f / 8.8c**. No new phases, environment variables, migrations, risk-policy changes or ML work.

## Completed implementation

- Signal history translates delivery, decision, rejection, allocation and management outcomes into plain language. All 36 distinct codes in the inspected operational decision records are covered. Unknown future codes show a neutral review message, never an invented success or raw exception.
- Processing and fill evidence remain separate. A completed delivery is labelled **Processing recorded**, not “trade placed.” Historical decisions do not claim current position state.
- Customer Activity explains incidents and links directly to the affected account. It tells the user when Resume trading is appropriate. Raw incident codes, broker return codes and diagnostic references are excluded from customer page HTML. Owners can expand Technical details. Existing authenticated internal report APIs retain their structured records and tenant scope; this is a presentation change, not removal of diagnostic data.
- Owner saved controller evidence has readable summaries with diagnostic details behind expandable sections. Colours, pagination defaults and account permissions are unchanged.
- A held terminal OS lock now returns `ACCOUNT_TERMINAL_SESSION_BUSY`. The supervisor waits 60 seconds before another read-only recovery attempt. It never deletes/bypasses the lock or sends an order to test readiness. Reconciliation must pass before one replacement worker launches; stop intent and identity/uncertain-effect blockers remain enforced.
- Terminal preparation retains bounded exception type and source filename/line in the private managed-host log. Exception messages, subprocess stderr, credentials and local variables are not logged. Malformed probe output and missing/non-integer no-order evidence are rejected.

## Tests

Final combined product suite: **96 passed**. Native terminal suite: **13 passed**. Earlier 37- and 63-test intermediate runs overlap and are not added to those totals.

Browser navigation exercised customer signal history, populated ten-row pages, message filtering, cross-account denial, customer activity and owner diagnostics at **1440, 768 and 390 px**. Screenshots were reviewed; the initial resize-animation capture was corrected to capture settled layouts. Tests preserve the current colours and use isolated PostgreSQL fixtures.

Recovery tests held a real temporary OS file lock before the terminal probe: zero native calls, no terminal launch. After release, the lock was available. Supervisor tests prove paced retries, no second launch while blocked, and one launch after successful reconciliation. Unknown errors remain blocked. Diagnostic tests reject unsafe text and invalid success output. An initial test-clock assertion was corrected to account for the existing 60-second delay; production timing was not shortened.

From the repository folder:

```powershell
.\web\.venv\Scripts\python.exe web/scripts/test_product.py operations.test_account_supervisor operations.test_account_auto_recovery operations.test_terminal_activation operations.test_live_signals reporting.tests portal.test_activity_copy portal.test_browser.TemplateBrowserTests.test_readable_activity_and_signal_history_for_customer_and_owner
.\venv\Scripts\python.exe -m unittest tests.test_p2_account_terminal_startup tests.test_p2_account_terminal_mode -v
```

The first command tests reporting, isolation, browser flow and supervisor recovery in the isolated database. The second uses temporary terminal fixtures; it does not send demo or real orders. The environment has no pytest installation; unittest is the project's available runner. The sandboxed temporary-folder run stalled and was stopped; the permitted run passed in under a second.

## Operational verification

Used the owner's existing service-reload approval. At **00:46:37 Dhaka**, the replacement host and publisher were serving and **all three demo workers automatically returned to Listening for signals**, without individual Resume requests. Risk-policy hashes and per-account lot rules/revisions matched the pre-reload snapshot.

Two owner positions existed immediately before reload. Both subsequently closed by **broker-reported take profit**, verified by exact position identifiers and original full volumes; no test entries, manual closes or SL/TP amendments were requested. Exness filled at 3990.0 and IC Markets at 3990.3; both pre-reload targets were 3990.0. The IC fill is not presented as an exact-target execution. The customer was already flat before this reload. Follow-up reads found all accounts flat and zero pending orders.

The earlier generic startup failure is not retroactively diagnosed: its original type/location was not retained. Lock contention is now a reproduced and repaired failure path; the successful reload did not reproduce the earlier generic failure. Do not claim it proves that lock contention caused the previous incident.

Read-only signal evidence since 00:24 Dhaka showed **87 account deliveries, all processing recorded**. Outcomes included later-details updates, management processing, ignored edits/non-entry text and one aggregate-margin rejection. This is message-processing evidence, not a claim that 87 trades were placed or that every downstream action succeeded.

Private evidence remains local under `data/product_platform/acceptance/`: `activity_copy_final_tests.log`, `activity_copy_coverage.json`, `activity_copy_before.json`, `activity_copy_after.json`, `activity_copy_deals.json`, `activity_copy_closure_proof.json`, and `recovery_20261108/activity_copy_*.json`. Screenshots: `data/product_platform/browser/activity-copy/`.

## Normal use and next work

- **Accounts → Signal history**: inspect the processing decision and broker evidence for that account.
- **Activity** (customer) or **Activity & incidents** (owner): expand an event, read the explanation, then **Open account** for current status. An old incident is not proof that the current worker is stopped.
- **Accounts → Resume trading** remains the normal recovery action for an activated account needing attention. Disabled accounts use Activate trading. No new operator command was introduced; existing equivalents remain in `product_account_resume_20261112.md`.

**Local PC:** this 8.2 wording task is complete; the reproduced 8.6e–f lock defect is repaired and loaded. Continue 8.8c / 2.1–2.2 normal-channel acceptance with broker evidence, 8.5e historical attribution only where evidence exists (21 older rows/four pairs remain evidence-limited), and 8.6g representative busy-market capacity measurement. Exact root cause of the earlier generic failure remains unproven; future failures now retain more diagnostic evidence. No additional specific reproduced implementation bug is left from this change.

**Live server:** 8.7c–f / 8.8d–e deployment, security, recovery and capacity acceptance remain deferred to the selected host/domain.

**Payment + email:** 8.4d/g / 8.3g production Whop, crypto, billing and email acceptance remain deferred. ML stays with the other chat.
