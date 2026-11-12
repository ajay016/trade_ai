# November 12 — unattended terminal recovery verification

This continues the existing **8.6e–f / 8.8c** recovery and operational-acceptance work. It is not a new phase. The original planned work is automatic account recovery; the newly found bug was one outer probe-timeout handler. Risk policies, account lot rules and ML remain unchanged.

## Repair implemented

The host launches a bounded read-only terminal preparation process. If that process exceeded its 95-second deadline, its parent converted `TimeoutExpired` into a generic, blocking preparation error, even though inner connection timeouts were already retryable. The parent now returns the existing `ACCOUNT_TERMINAL_PROBE_TIMEOUT` code. The existing supervisor waits and reconciles again before launching a replacement worker. Other launch failures remain unconfirmed; neither a timeout nor an uncertain result approves an order.

Regression coverage exercises the approved-account wrapper with a timeout containing private diagnostic text, verifies the safe retryable code, and checks that an unrelated OS failure remains unconfirmed. Existing supervisor tests cover paced retries, peer isolation, stop intent, changed identity and unresolved broker effects.

**67 automated tests passed** on the isolated PostgreSQL cluster. That cluster needed startup/crash recovery after the PC shutdown; tests were rerun only once it was ready. The operational database was not used for tests.

## Actual demo verification

At the initial check, owner Exness was waiting for recovery while the other two accounts were listening. It recovered without intervention by 08:03:52 Dhaka. This is an observed recovery, not a diagnosis of the original transient error.

After a separate authorized graceful host reload loaded the tested wrapper fix, each exact demo MT5 application was closed in turn. No Start, Stop, Restart or Resume controller command was issued during each measured recovery interval. Broker accounts were flat before testing; no test order was placed. Unaffected peer worker IDs were checked throughout the result comparison.

| Account | Automatic recovery time | Controller commands during recovery | New broker entries/deals | Peer worker IDs |
|---|---|---|---|---|
| Owner Exness demo | 111.15 seconds | 0 | 0 / 0 | Unchanged |
| Owner IC Markets demo | 131.87 seconds | 0 | 0 / 0 | Unchanged |
| Customer Exness demo | 134.79 seconds | 0 | 0 / 0 | Unchanged |

Independent broker-history captures and unchanged native entry-attempt keys confirm no duplicate entries. All three accounts remained flat. Policy hashes and lot-rule overrides/revisions match the initial snapshot. **At 08:17:56 Dhaka, all three accounts were Listening for signals, with the host serving and publisher alive.** The initial code-loading reload is separate from these measured intervals; the tests themselves issued no controller commands.

The frozen normal-channel audit was rebuilt for November 11–12 UTC. A new SL-to-entry instruction was received and recognized by all three workers, but its explicit source reference was absent from saved execution evidence. No account had an owned open position to amend; no wrong-target action was taken. This is not proof that the instruction was applied, nor proof of when the absent source message was published. No fresh OPEN → later-details sequence arrived in the new audit segment to verify that separate acceptance item.

This test exercises real terminal loss and credential-bound cold recovery. It **does not simulate a new vendor binary update**, rewrite MT5 journals, or prove that every future updater version can recover unattended. Earlier open-position preservation and network-disconnect results remain separate evidence.

## Owner operation and reproducible checks

For normal operation, open **Accounts → account card → status / Signal history**. A connection interruption should pass through a recovery state and return to **Listening for signals**. The account's **Resume trading** button remains available if an unresolved condition needs an operator check; the tests above did not press it.

Optional operator test commands, from the repository root:

```powershell
.\web\.venv\Scripts\python.exe web/scripts/local_postgres.py status --bin "E:\Software\PostgreSQL18\bin"
# Only if the separate test cluster is stopped:
.\web\.venv\Scripts\python.exe web/scripts/local_postgres.py start --bin "E:\Software\PostgreSQL18\bin"
.\web\.venv\Scripts\python.exe web/scripts/test_product.py operations.test_account_auto_recovery operations.test_account_supervisor operations.test_terminal_activation operations.test_terminal_update_recovery
```

Expected result: **67 tests / OK**. The test helper uses port 55438 and a disposable database, separate from the product on 5432. Routine account operations do not require these commands. No new environment variable or migration is required; existing IC Markets and Exness examples are unchanged.

## Remaining work — original phase numbers

| Category | Phase | Status and remaining work |
|---|---|---|
| Local PC | 8.6e–f | Outer-timeout repair implemented/tested/loaded. Actual terminal loss recovered automatically on all three accounts. A new vendor-update interruption remains unverified. |
| Local PC | 8.8c / 2.1–2.2 | Continued natural-channel acceptance, particularly fresh later-detail sequences. Synthetic or interruption tests do not replace missing channel evidence. |
| Local PC | 8.5e | Historical proof for 21 older unknown-origin rows/four incomplete pairs remains missing. Do not invent attribution. |
| Local PC | 8.6g | Larger-fleet sustained terminal capacity requires representative accounts/Windows hardware; the existing 300-account queue test is not a 300-terminal benchmark. |
| Live server | 8.7c–f / 8.8d–e | Deployment, production security, alerts, recovery and operational/load acceptance. |
| Payment + email | 8.4d/g / 8.3g | Production Whop/crypto and email acceptance after domain/hosting selection. |

The next local work is **verification under 8.6e–f / 8.8c**, not an additional planned feature or newly numbered subphase. Any new failing case must be recorded as a newly discovered bug, with its fix and evidence separated from the original plan.

## Files and private evidence

- `web/operations/terminal_activation.py`: preserves the retryable timeout classification in the parent process.
- `web/operations/test_account_auto_recovery.py`: approved-wrapper timeout/privacy and unrelated-failure regression.
- Private test scripts, state transitions, broker captures and results stay in ignored `data/product_platform/acceptance/`; do not publish raw account/channel evidence.
- The final handoff and existing plan/command/file-map documents are updated with the verified result.

Private evidence: `recovery_outer_timeout_tests_20261112.log`, `outer_timeout_reload_20261112.json`, the three `automatic_terminal_recovery_<account>_20261112.json` records, `automatic_terminal_recovery_proof_20261112.json`, `recovery_20261108/automatic_terminal_final_20261112.json`, and frozen `morning_followthrough_20261112/` audits. The private interruption helper is an acceptance tool, not a normal customer operation; normal recovery runs in the existing host and can be checked from the panel.
