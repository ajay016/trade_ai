# November 10 — workers recovered and actual pending-order acceptance

## Outcome

At **15:08 Dhaka / 09:08 UTC**, the owner Exness, owner IC Markets and customer Exness workers all reported **Listening for signals**, with new processes loading the tested fixes. The shared host was SERVING and the Telegram publisher was alive without a reported issue. Broker reads confirmed all three accounts flat, with no pending orders. This is a timestamped observation, not a guarantee of future availability.

Both saved Exness halts were reconciled with broker evidence before starting. The owner accounts were then stopped for isolated two-broker acceptance and restored afterward. The customer worker continued ordinary processing during those tests and was subsequently reloaded. No manual position was closed. Policy hashes and every account's lot overrides/revisions match the pre-test snapshot. No ML or environment configuration changes.

## Implemented in existing phases

**8.6c.3c / 8.8c — messages and pending execution**

- Reviewed three-clause instructions now apply the stated side-specific SL and retain the conditional entry-band close. Closing requires both the stated price band and actual fill price or better on the same fresh executable quote, including the final recheck. Existing five-minute publication deadline and admission checks remain.
- The observed `Move SL to entey` typo is recognized in the TP1-close/break-even sequence. Wrong replies, negations and invalid ranges do not partially apply protection or retarget another group.
- Actual IC Markets testing exposed native pending-expiry clock conversion missing at the order API boundary. The existing approved `icmarkets-server` clock now applies consistently to the outgoing expiry and order evidence. UTC policy lifetime is unchanged; no new broker-specific risk settings were introduced.
- Persisted native return **10022**, with no order/deal tickets, is now a definitive invalid-expiration rejection rather than an uncertain fill. It does not resubmit or halt the controller. Timeouts, lost responses and contradictory returned tickets remain uncertain. [MetaQuotes return-code reference](https://www.mql5.com/en/docs/constants/errorswarnings/enum_trade_return_codes).
- If the second pending allocation is definitively rejected, an exact later cancellation can cancel the surviving unfilled allocation. Wrong references do nothing; filled or uncertain siblings cannot be treated as an entirely unfilled pair. Full receipt/controller/native-grant tests verify the next market pair still opens and closes.

**8.6e–f — recovery and acceptance support**

- Loaded the preceding transient-account-read recovery repair and this turn's fixes into all three workers.
- Demo test preflight samples time after broker reads and refreshes its quote after setup. Existing freshness limits are unchanged.
- Verified canceled/expired unfilled test orders no longer prevent importing the same test run's closed market-deal evidence. Unknown, filled, wrong-client or nonzero-cashflow cancellations still block that import. This allows original workers to reconcile test balance changes without erasing history or inventing manual adjustments.

## What each actual broker did

Fresh isolated terminal profiles used the two existing owner demo identities. The isolated product database exercised one owner and one customer fixture through the same account-worker path. No real-money accounts were used.

| Check | Exness | IC Markets |
|---|---|---|
| Current lot rule selected per allocation | 0.03 | 0.02 |
| Two SELL LIMIT allocations accepted | Confirmed | Confirmed |
| Wrong-reference CANCEL | Both original orders preserved | Both original orders preserved |
| Worker terminated while orders rested | Recovered, same two tickets, no duplicates | Recovered, same two tickets, no duplicates |
| Correct CANCEL | Both allocations canceled, verified history | Both allocations canceled, verified history |
| Following OPEN NEW GOLD BUYS | Both market allocations filled | Both market allocations filled |
| Close TP1 instruction | Confirmed | Confirmed |
| Move SL to entry | **Not demonstrated in this run** | **Not demonstrated in this run** |
| Close TP2 instruction | Confirmed | Confirmed |
| Final exposure | Zero positions, zero pending orders | Zero positions, zero pending orders |
| Market-test realized demo result | **-$64.54** | **-$50.04** |

The script waited at most 60 seconds for a favorable quote before the TP1/break-even step. It did not obtain one, so this run does not claim an actual broker break-even success. TP1/TP2 above name allocations closed by instruction; these were not profitable target hits. Total test loss was **$114.58 demo funds**. These were execution/recovery tests, not strategy-profitability evidence. No pending order naturally filled in this run, and no actual pending replacement was attempted.

An earlier attempt exposed IC Markets invalid expiration after Exness had accepted its pending pair. Cleanup verified those Exness orders canceled without fills. This failure was repaired before the successful run. Earlier setup attempts failed before orders due to the stopped isolated PostgreSQL cluster and stale preflight timing; those were also corrected.

## Tests and local evidence

- **302 final combined native/controller regression tests passed** (190.016 seconds), recorded in `data/product_platform/acceptance/continuation_final_regression_20261110.log`.
- **64 isolated PostgreSQL product tests passed**: authorization, live receipt transport, supervisor, managed-host recovery and pending acceptance predicates (11.290 seconds).
- Follow-up pending/replacement suites: **80 passed**, then **5 full account-message sequence tests passed** after adding the surviving-allocation cancellation sequence. These overlap the combined suite; do not add them as unique scenarios.
- Retained-message syntax check: **2,620 unique revisions**, **two additional message revisions recognized**. This is language coverage, not proof of historical execution.
- Actual broker run: `data/product_platform/acceptance/acceptance_demo_20261110_085524_34ed09`, with summary log `pending_clock_fixed_actual_20261110.log` in its parent folder. Private messages, tickets and identities remain local and uncommitted.
- Before/after status and risk comparisons: `data/product_platform/acceptance/recovery_20261108/continuation_before_20261110.json` and `continuation_final_20261110.json`. Final position evidence is `data/product_platform/acceptance/continuation_final_positions_20261110.json`.

No browser layout changed in this turn. Product database tests and actual native worker tests were used; no new browser-navigation acceptance is claimed.

## Panel and optional commands

Normal use: [sign in](http://127.0.0.1:8000/login/), open [Accounts](http://127.0.0.1:8000/accounts/), and check each account's activity and **Signal history**. Owner controls and recovery reasons are under [Operations / Controllers](http://127.0.0.1:8000/controllers/). The customer account is inspected from its explicit customer workspace. The workers are already running; no restart is needed to use these fixes.

Full web startup and button equivalents remain in [start commands](product_project_start_commands.md) and [operator reference](product_platform_commands.md). Optional read-only status and no-order tests:

```powershell
cd 'E:\Work and Projects\NSU\freelancing_projects\trading_app\trade_ai'
.\web\.venv\Scripts\python.exe web/manage.py product_account_runtime status --owner platformowner --account ACCOUNT_UUID
$env:PYTHONPATH='src;tests'
.\venv\Scripts\python.exe -m unittest test_p2_pending_native test_p2_product_pending_sequences test_p2_compound_exit_sequence test_p2_test_deal_proof
.\web\.venv\Scripts\python.exe web/scripts/test_product.py operations.test_native_authorization operations.test_live_signals operations.test_account_supervisor operations.test_managed_host_recovery operations.test_demo_pending_acceptance --keepdb
```

Replace `ACCOUNT_UUID` with the selected account shown by its operator reference. `PYTHONPATH` makes the repository source and test fixtures importable in that terminal. Passing tests end in `OK`; run product suites sequentially against the isolated PostgreSQL test database, never operational data.

The following is an **operator acceptance command that sends demo orders**, not a normal startup command. It requires flat matching owner accounts with their regular workers stopped, an available isolated PostgreSQL cluster, and sufficient capacity for isolated terminals. Do not run it beside those accounts' regular workers:

```powershell
.\web\.venv\Scripts\python.exe web/scripts/demo_pair_acceptance.py --run-demo --base-terminal 'E:\Software\MetaTrader5 Apps\MT5 Base\terminal64.exe' --pending-sequence
```

After a verified-flat completed run, `product_demo_test_evidence --owner platformowner --run RUN_FOLDER_NAME` registers only verified test-deal proof for the matching operational identities. Its printed ticket totals are cumulative, not the number of new trades in that run. Reconcile the stopped account's approved configuration, then start it separately. Never delete halt or ledger files. These restoration steps were completed for this turn.

## Exactly what remains

**Local PC**

- **8.6c.3c — implementation:** ordinal target wording such as “first gold buys” still needs a durable, unambiguous group reference and regression tests. Ambiguous fragments or conditional entries without a unique antecedent cannot be guessed. The combined side SL/entry-band gap is now implemented.
- **8.6e–f / 8.8c — actual acceptance:** natural pending fills, pending replacement on both brokers, favorable-price break-even in the current full sequence, and longer connection-loss/uncertain-result recovery. Pending placement, cancellation and independent worker-process recovery passed in this turn. No longer blocked by the old Exness halts or waiting for the market to open.
- **8.5e / 2.1–2.2 — evidence:** finish historical report/message and trading-day acceptance. The previously recorded 15 incomplete legacy pairs/unknown-origin rows need additional trustworthy evidence; current tests cannot retroactively prove their missing actions. Those historical counts were not refreshed in this turn.
- **8.6g — measurement:** sustained busy-market CPU/RAM and dispatch latency at representative terminal counts. Three accounts do not prove 100–300-account capacity.

**Live server — 8.7c–f / 8.8d–e:** selected Windows host/domain, service identity, TLS/private networking, backup/restore, alerts, logoff/reboot and deployed load/recovery acceptance.

**Payment + email — 8.4d/g / 8.3g:** Whop and crypto production integration/acceptance, billing scheduling and production email delivery after hosting/domain selection.

Next implementation is the remaining ordinal-target gap in **8.6c.3c**, with exact-reference and wrong-target tests. Next broker acceptance is pending replacement/natural fill and favorable-price break-even. These are existing phases, not new phases. No new `.env` variables or migrations; both IC Markets and Exness examples are preserved. ML remains in the other chat; MetaApi and native Android remain deferred.
