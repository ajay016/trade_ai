# November 12 — fleet evidence and MT5 updater recovery

Existing scope: **8.6g** (capacity evidence), **8.6e–f** (recovery), **8.8c / 2.1–2.2** (normal-channel follow-through). No new phase series. Risk settings, lot rules and ML were not changed. No new environment variables or database migrations.

## Implemented

- The owner resource screen now discloses the latest-1,000-record dispatch sample limit, its coverage, unfinished records within that sample, and processed records without entry timestamps. A bounded extra row detects truncation without a full-table count. Missing entry timing is not counted as zero latency or proof of a missed trade. The same metadata is returned by the operator dispatch command.
- Added an isolated PostgreSQL sequence test with **150 customers / 300 accounts / six messages / 1,800 deliveries**. It covers ordered OPEN, EXTRA, later details, TP1/SL-to-entry, TP2 amendment and close delivery, duplicate ingestion/acknowledgements, an expired claim, obsolete-token rejection and cross-customer rejection. One stalled account does not block the other 299. This tests the queue, not 300 MT5 terminals or broker fills.
- Fixed recovery after a specific failed MT5 updater restart. The approved, managed terminal must have failed IPC attachment and a recent journal pair proving an updater handoff followed by a missing generated startup configuration. The missing file must be inside that exact installation and no later successful authorization may be recorded. Under the existing exclusive terminal lock, the recovery attempt is recorded once, only matching terminal processes are recycled, and the existing encrypted cold-start and identity/exposure reconciliation run again. Observer terminals, normal activation, identity mismatches, generic disconnects and changed/untrusted executables do not use this fallback. The helper cannot send orders or close broker positions. An uncertain recycle is not repeated automatically for the same event.

The vendor updater had replaced the processes around **01:41 Dhaka** and reused temporary login filenames already removed after their original secure startup. Actual MT5 inspection showed login prompts; an additional IC Markets process had started without portable mode. A dialog-only prototype was unsuccessful and was removed. The retained fix recovers the verified abandoned update launch instead of guessing at dialog controls. The current executable still matched the approved build; this does not approve an arbitrary future MT5 binary update.

During diagnosis, setup checks also produced blocked states. All three accounts were explicitly resumed through the existing panel service after their manifests validated. Consequently this incident proves successful terminal recovery and reconciliation, **not that the entire interruption recovered without operator intervention**. The timeout and portable-observer safeguards were then implemented, tested and loaded under the same 8.6e–f scope. A complete unattended vendor-update interruption still needs independent operational verification.

Additional safeguards implemented and loaded:

- Setup-check timeouts now enter a paced retry without consuming the crash retry budget; genuinely invalid configuration still blocks. The timeout retry also covers the final post-reconciliation check. Terminal probe timeouts are separately classified and retryable.
- Managed observers and report collectors explicitly attach in portable mode and verify the installation/data folder. The report command normalizes equivalent path spellings and rejects a different bound terminal before launching its capture process. Existing observer installations retain their original mode. This prevents a managed observer from silently using a competing default profile during an updater race; it does not eliminate every vendor-update race.
- New timeout and installation-mismatch states have readable panel explanations.

## Test results and actual account evidence

Final suites passed:

- **39 tests**: delivery queue, resource monitoring/observation and responsive browser navigation.
- **179 tests**: supervisor timeouts, account isolation, portable observers/report capture, failed-update recognition, one-attempt guard, rejected stale/foreign/already-authenticated cases, activation diagnostics and automatic recovery services.
- **15 native startup tests**: cold launch with existing exposure, mode/identity checks, updater fallback and rejection for observer/normal activation/wrong identity. Demo and real modes use mocked MT5; no real-money account was used.
- **5 tests**: readable account-health messages, including the new recovery states.
- The resource page was visually checked at **390, 768 and 1440 pixels**. Customer access returns 403. The browser test waits for the mobile sidebar transition before capturing screenshots; an earlier too-wide transition wait was corrected. Sandbox-denied localhost checks were rerun with the required local permissions.

**238 tests in these final suites passed.** Repeated development runs are not added to that count. The first recovery-suite run found a missing mock import in a new test; it was corrected and the full 179-test suite rerun successfully.

After the initial recovery at 02:08, a graceful host reload loaded the follow-up safeguards. At **02:25:47 Dhaka**, all three demo workers were **Listening for signals**, with the host serving and publisher alive. A separate broker read confirmed **two owner Exness positions, four owner IC Markets positions, zero customer positions, and zero pending orders on all three**. The exact position tickets, volumes, entries, SL/TP and pending counts matched the pre-interruption snapshot. Native entry-attempt keys remained unchanged (35 / 27 / 40 respectively), as did saved risk-policy hashes and per-account lot rules/revisions. The production report collector then successfully captured/imported each of the three accounts using its bound portable terminal. No direct test order was sent in this turn. The existing activated workers may continue processing new eligible channel messages.

Natural channel follow-through before the updater interruption:

| Event | Owner Exness | Owner IC Markets | Customer Exness |
|---|---|---|---|
| New OPEN MORE sell signal, 01:13 Dhaka | Both allocations filled, 0.03 each | Both filled, 0.02 each | Rejected by existing aggregate-margin check; no entry |
| Prior pair reaches TP1, about 01:19 | TP1 closed; automatic remaining SL-to-entry confirmed | Older pair still open | TP1 closed; automatic remaining SL-to-entry confirmed |
| Later channel SL-to-entry instruction, 01:31 | Prior pair already closed; newer pair not retargeted | Correct older pair targeted, both amendments rejected for broker stop distance; no controller halt | Prior pair already closed; no unrelated target selected |

The Exness remaining allocations subsequently closed: the owner fill was worse than entry and the customer fill matched entry. Moving a stop to entry does not guarantee a zero-loss fill. IC Markets still retained provisional levels from the earlier missed details; expired instructions were not replayed or represented as applied.

At 01:42 Dhaka the live dispatch report contained 1,000 scanned records, 414 within 24 hours, 14 timed entry attempts, median 4,163.8 ms and p95 5,940.9 ms. It was capped and had 394 processed rows without entry timing. These are sampled receipt-to-attempt observations, **not full-day totals, broker fill latency or accepted fleet capacity**.

## Panel navigation and optional operator commands

Normal operation needs no command: **Accounts → account card → current status / Signal history**. For an activated account that needs recovery, use **Resume trading** on its card or trading controls; wait for the current state to become **Listening for signals**. **Operations → Local resource measurements** displays dispatch coverage and resource observations. These measurement controls do not start/stop trading. Equivalent server commands remain owner-only.

From the project folder, optional read-only dispatch check:

```powershell
.\web\.venv\Scripts\python.exe web/manage.py product_terminal_resources dispatch --owner platformowner
```

Reproduce the isolated tests:

```powershell
.\web\.venv\Scripts\python.exe web/scripts/test_product.py operations.test_live_signals operations.test_terminal_resources operations.test_resource_observation portal.test_browser.TemplateBrowserTests.test_resource_sample_owner_navigation_and_mobile_tablet_layout
.\web\.venv\Scripts\python.exe web/scripts/test_product.py operations.test_account_supervisor operations.test_fleet reporting.test_broker_import reporting.test_history_clock operations.test_terminal_update_recovery operations.test_terminal_activation operations.test_account_auto_recovery
.\web\.venv\Scripts\python.exe web/scripts/test_product.py operations.test_account_messages
.\venv\Scripts\python.exe -m unittest discover -s tests -p 'test_p2_account_terminal*.py'
```

`OK` is the expected test result. Product tests use the isolated PostgreSQL database; they do not dispatch to operational broker accounts. A capped dispatch result requires more evidence, not raising risk/account limits. Do not delete update-recovery markers, native ledgers or halts to force readiness. Existing project start commands remain in `product_platform_commands.md` and `p2_project_start_commands.md`.

## Remaining — original phases

| Category | Phase | Still left |
|---|---|---|
| Local PC | 8.6e–f | Updater recovery, retryable setup timeouts and managed portable attachment are implemented/tested/loaded. Complete unattended vendor-update interruption still needs operational verification; this incident required an explicit Resume during diagnosis. |
| Local PC | 8.8c / 2.1–2.2 | Continued natural-channel acceptance, including fresh later details following the previously loaded stale-preview fix. Historical missing evidence cannot be recreated by tests. |
| Local PC | 8.5e | Evidence for 21 older Exness unknown-origin rows and four older incomplete signal pairs remains unavailable. No invented attribution. |
| Local PC | 8.6g | Sustained representative broker/terminal load measurement. Three terminals and a 300-account queue test do not prove 100–300-terminal server capacity. |
| Live server | 8.7c–f / 8.8d–e | Hosting deployment, production security/alerts/recovery and end-to-end load acceptance. |
| Payment + email | 8.4d/g / 8.3g | Whop/crypto production integration and production email/payment acceptance after domain/hosting selection. |

**Next local step: 8.6e–f / 8.8c operational verification of unattended update recovery and fresh channel sequences.** No additional specific reproduced code defect remains from this turn. Apply a further repair only if that verification exposes one. 8.6g larger-fleet acceptance requires representative terminal capacity; the synthetic queue result cannot replace it. No risk policy or ML work is included.

## Evidence and file purpose

Private channel/broker material stays under ignored `data/product_platform/acceptance/`: `followthrough_20261112/` (frozen hashes and per-account audits), `fleet_coverage_tests_20261112.log`, `updater_safeguards_tests_20261112.log`, `updater_messages_tests_20261112.log`, `update_recovery_native_tests_20261112.log`, `updater_loaded_proof_20261112.json`, `updater_host_reload_20261112.json`, `updater_collect_verify_20261112.json` and `recovery_20261108/updater_loaded_final.json`. Do not publish these raw records.

- `web/operations/terminal_resources.py`: bounded dispatch statistics and explicit coverage.
- `web/portal/templates/portal/terminal_resources.html`: readable owner coverage explanation.
- `web/operations/terminal_update_recovery.py`: exact failed-updater recognition and one-time managed-terminal recycle.
- `web/operations/trading_terminal_probe.py`: integrates that fallback before existing encrypted cold recovery.
- `web/operations/test_live_signals.py`, `test_terminal_update_recovery.py`, `web/portal/test_browser.py`, `tests/test_p2_account_terminal_startup.py`: queue, recovery and responsive regressions.

- `web/operations/account_supervisor.py`: paced setup-timeout recovery without misclassifying invalid configuration.
- `web/operations/fleet.py` and `fleet_probe.py`: bind managed observer attachment to portable installations and validate the data folder.
- `web/reporting/mt5_source.py` and `management/commands/product_report_collect.py`: preserve that same portable binding in read-only report capture.
- `web/operations/account_messages.py`: readable recovery explanations.
- Associated supervisor/fleet/reporting/message tests: isolated regression coverage; no real-money orders.
