# November 12 — recovery edge cases and natural signal verification

This is work **within existing phases 8.6e–f, 8.8c and 8.5e / 2.1–2.2**, not completion of every item in those phases and not a new phase. Risk settings, per-account lot rules and ML were unchanged. No controller or MT5 process was stopped/restarted during this turn, and no synthetic order was sent. Existing workers continued processing the real channel.

## Implementation and regression results

The MT5 updater-recovery reader previously read only the newest journal. New failing tests reproduced these defects:

- An update starting before midnight and failing after midnight was not recognized because its evidence was split between two files.
- An invalid journal timestamp raised an exception instead of returning insufficient evidence.
- An old update line could be matched to a fresh missing-configuration error without checking their time separation.

The reader now examines bounded 64 KiB tails from today's and yesterday's local-date journals, in order. It rejects malformed timestamps, requires recent chronological update evidence, and still refuses to recycle after a later successful login. Truncated leading rows are discarded. The persistent one-attempt marker remains unchanged, including when termination is uncertain. No retry budget, trading policy, permissions or account identity rules were changed.

**71 product recovery tests passed**, including the new journal cases. **16 native startup tests passed**, including an integrated cross-midnight recovery through the real journal reader and preparation flow, with mocked broker/process actions for both demo and live account modes. That integration test checks one cold start, no repeated recycle, an empty chart profile and zero order sends. Live-mode testing used synthetic objects only.

The initial sandbox test attempt could not write temporary fixtures; the authorized isolated run reproduced the actual failures before repair. One attempted pytest command was unavailable in the native environment; the project's unittest runner then passed. Neither tooling issue is counted as a passing test.

The updated helper is imported by a fresh `operations.trading_terminal_probe` subprocess during terminal preparation. Existing account workers do not need restarting to use it on their next preparation check. This is code/test verification, **not an actual new vendor binary-update test**. No operational journal was edited or fabricated.

## Fresh natural-channel evidence

The private snapshot ended at **09:31:26 Dhaka**. The new comparison window began at the prior **08:17:56** recovery checkpoint. It includes fresh OPEN, EXTRA, later details, edited messages and SL-to-entry instructions. Independent read-only broker captures were imported into the matching accounts' reports. Broker entry position IDs and total entry volumes were compared with the saved native ledger.

| Account | Expected / actual entries | Confirmed later-detail allocation amendments | Confirmed channel SL-to-entry amendments | Margin-rejected entry messages |
|---|---:|---:|---:|---:|
| Owner Exness demo | 8 / 8 | 4 | 4 | 0 |
| Owner IC Markets demo | 8 / 8 | 4 | 4 | 0 |
| Customer Exness demo | 6 / 6 | 4 | 0 | 2 |

There were **22 expected and 22 actual entries**, with exact position/volume matches and no extra broker entry in the frozen interval. The amendment counts are broker-confirmed native action records; broker deal history itself does not provide a historical log of every SL/TP edit.

The reviewed non-success outcomes have distinct explanations:

- Two customer EXTRA entries failed the existing margin check. Their subsequent management instructions did not target unrelated customer positions. The customer could later execute a full priced entry when its checks passed; its results need not equal the owner's results.
- One later-details message reached both owner accounts after both target allocations had closed. Independent broker close times and volumes confirm closure before publication. No amendment or duplicate entry was required. The generic audit label `DETAIL_LINKED_UPDATES_UNCONFIRMED` is not, by itself, evidence of a missed amendment.
- The earlier SL-to-entry message with an unavailable explicit source remains unresolved source evidence; it is not counted as an applied instruction.
- An earlier management instruction found the remaining allocation already protected. That does not count as a new amendment send.

At **09:34:21 Dhaka**, all three accounts were **Listening for signals**, recovery attempts were zero, the publisher was alive and host/worker process IDs were unchanged from the start of this turn. Each account had one open position at its broker-report capture. No test action closed or modified those positions. Policy hashes and lot-rule revisions/values matched the starting snapshot.

The previously pending **fresh OPEN/EXTRA → later-details → management follow-through case is now verified for this observed window**. It should not remain listed as an unperformed test. This does not repair missing older evidence or establish large-fleet/server readiness.

## Owner UI and optional test commands

Normal operation: sign in, open **Accounts**, check each card's **Listening for signals** status, then open **Signal history** for per-message decisions and **Reports** for broker transactions. The customer margin rejection is an account-specific decision, not a stopped controller. No new setup or restart is needed for this change.

From the `trade_ai` repository directory:

```powershell
.\web\.venv\Scripts\python.exe web/scripts/test_product.py operations.test_account_auto_recovery operations.test_account_supervisor operations.test_terminal_activation operations.test_terminal_update_recovery
.\venv\Scripts\python.exe -m unittest tests.test_p2_account_terminal_startup tests.test_p2_account_terminal_mode
```

Expected: **71 tests / OK**, then **16 tests / OK**. Product tests use the disposable PostgreSQL database on port 55438, with grants disabled, separate from operational PostgreSQL on 5432. The existing isolated-cluster startup command remains in the command reference. No new `.env` variables or migrations are required; existing Exness and IC Markets example settings remain unchanged.

## Remaining scope using the original plan

| Category | Existing phase | Completed scope / remaining scope |
|---|---|---|
| Local PC | 8.6e–f | Terminal-loss tests and updater-reader fixes done; an actual future vendor-update interruption remains unverified. Synthetic log tests cannot replace this external event. |
| Local PC | 8.8c | Fresh natural OPEN/EXTRA/details/management sequence checked on all three accounts. The observed cases passed subject to the recorded account-specific rejections; updater and capacity evidence below still limit overall local acceptance. |
| Local PC | 8.5e / 2.1–2.2 | Current-window audit completed. Older 21 unknown-origin rows/four incomplete pairs and unavailable source references remain evidence-limited. No invented attribution or complete historical pass. |
| Local PC | 8.6g | Representative sustained larger-terminal-fleet testing remains; a 300-account queue test is not a 300-terminal benchmark. |
| Live server | 8.7c–f / 8.8d–e | Hosting, production security, alerts, recovery and deployment/load acceptance. |
| Payment + email | 8.4d/g / 8.3g | Production Whop/crypto and email acceptance after domain/hosting selection. |

**Next:** verify the existing updater/capacity acceptance items when representative evidence is available. No additional specific reproduced code defect is left from this turn. Remaining external verification is not a newly invented implementation subphase.

## Files and local-only evidence

- `web/operations/terminal_update_recovery.py`: bounded two-day journal parsing and timestamp validation.
- `web/operations/test_terminal_update_recovery.py`: midnight, invalid-time, stale-update and later-authorization cases.
- `tests/test_p2_account_terminal_startup.py`: real parser-to-preparation integration with mocked demo/live broker effects.
- Private `data/product_platform/acceptance/midnight_followthrough_20261112/`: frozen receipts/ledgers and rebuilt three-account audits.
- Private `midnight_followthrough_proof_20261112.json`: independent entry/closure checks, exact matches and unchanged policy proof.
- Private `recovery_20261108/midnight_followthrough_final_20261112.json`: final observed status. Raw channel/account evidence remains local and ignored by Git.
