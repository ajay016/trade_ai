# TP1 closure race, standalone Now and recovery — November 18, 2026

Existing phases **8.6e–f / 8.8c**: management recovery and signal integration. This is a repair within those phases, not a new phase. Risk settings, lot preferences and ML are unchanged; no new environment variables or migrations.

## Incident

At 00:41:14 Dhaka, message 21148 correctly selected both allocations of real entry 21146. TP1 closed at the broker at 00:41:19.207 while the first allocation's move-to-entry action was between its durable intent and final position check. The code raised `P2_MANAGEMENT_POSITION_NOT_OPEN` before `order_send`, retained an ATTEMPTED action, and paused execution. The runner was never amended by this instruction. The owner subsequently set its SL manually to its actual fill, 3860.136.

At 00:45:26, message 21149 said “Open again gold sells / Triple lot / Now.” Real execution was already paused. Demo remained running, but the parser rejected the standalone Now line. The later complete-price message 21150 was independently rejected on demo because the worst entry distance 2.131 exceeded the existing 2.00 limit. This repair does not relax that limit or replay either entry.

## Repair

- Positive, exact allocation closing history now produces a typed known-unsent closure outcome. A disappearance without closing history remains unresolved.
- Closure during preflight returns `ALREADY_CLOSED`. Closure after durable intent but before send marks that action `SUPERSEDED_CLOSED`, reverses only the unsent attempt count, records no-send evidence and allows the other allocation to continue.
- A second evidence read handles closure between the first history read and the position read. Unknown results after a send retain conservative reconciliation.
- Standalone `Now` is accepted only alongside an already supported explicit short entry call. It cannot turn `Now` alone, a size instruction alone, a negated call or an unknown conditional clause into an entry. Lot sizing remains unchanged.
- Recovery additionally recognizes a manually tightened positive SL on a previously verified owned fill when TP, ownership and volume still match. It records the observation without amending the position or rewriting the original request. Missing/wider SL, changed TP combined with SL drift, unverified initial protection and ownership discrepancies still block recovery.

## Verification

The initial 205-test management/parser regression suite passed. Additional recovery tests cover BUY and SELL manual tightening, no amendments/duplicates, and rejection of wider, missing or unverified protection. **Final combined run: all 265 tests passed in 168.190 seconds.** The expanded stream tests initially stalled at Windows asyncio socketpair initialization under the sandbox; those test-only processes were stopped and the isolated fake-broker suite rerun with local permissions. One older edited-message fixture expected a surviving runner while its unchanged quote triggered the previously approved crossed-entry exit. The same failure reproduced against checked-in pre-repair protection code. Its quote now reflects the favorable-price routing scenario it intends to test; crossed-price exits remain covered independently.

Actual demo verification used the enrolled demo terminal's closing history for the TP1 allocation and its currently protected runner. The production final check recognized the verified closed TP1; the production parser recognized the saved standalone-Now message without dispatching it. `ReadOnlyModule` prohibited sends/checks. Race timing and the new-entry/details/duplicate sequence were exercised with deterministic native-broker test doubles, not by forcing a fresh broker TP during a live send. No historical entry was replayed and no real-money test order was placed.

Private local evidence is under `data/product_platform/acceptance/tp1_race_20261118/` (ignored by Git): policy/position baselines, actual demo readback and final recovery observations. Broker credentials are not included in this report.

## Normal controls and reproducible tests

In the panel, use **Accounts → account card → Resume trading** when recovery is needed. Wait for **Listening for signals**, then use **Signal history** to distinguish an executed entry from a rejection and its reason. Resume performs read-only reconciliation before restarting; it does not replay missed entries. No Windows restart is required.

From the repository folder, the focused tests are:

```powershell
.\venv\Scripts\python.exe -m unittest discover -s tests -p test_p2_entry_stop_recovery.py -q
.\venv\Scripts\python.exe -m unittest discover -s tests -p test_p2_entry_linking.py -q
.\venv\Scripts\python.exe -m unittest discover -s tests -p test_p2_open_recovery.py -q
```

They verify closure races and other entry-stop cases, short-call sequencing/parser exclusions, and recovery preserving existing exposure. Success is `OK`; a test failure must not be worked around by removing a halt or changing risk settings.

Optional owner CLI equivalents (normal operation is through the panel):

```powershell
.\web\.venv\Scripts\python.exe web/manage.py product_account_runtime status --owner platformowner --account <account-UUID>
.\web\.venv\Scripts\python.exe web/manage.py product_account_automation resume --user platformowner --account <account-UUID> --request-id <fresh-request-UUID>
```

Reuse the same request UUID only when retrying an uncertain response to that same request. A completed request acknowledgement is not proof that recovery passed; inspect status and a fresh heartbeat.

## Loaded runtime and preservation

At **01:19 Dhaka on November 18**, both accounts showed **Listening for signals**, fresh heartbeat, active lease, confirmed execution connection and no last error. Real PID changed from 29100 to 30260; demo final-build PID is 16104. The real read-only recovery passed at 01:18:17 with one open position, zero pending orders and **zero orders sent**. Its previous TP1 action was reconciled to `SUPERSEDED_CLOSED`, and the engine halt cleared through normal recovery. No stop/ledger file was manually deleted.

Real broker readback preserved the 0.02 SELL at entry **3860.136**, manual SL **3860.136**, TP **3830**. All four baseline demo positions likewise retained volume, entry, SL and TP. The settings and manifest digests, approval enabled/expiry, lot overrides/revision and conditional lot option exactly match the saved baseline for both accounts. Existing source cursors were retained; no missed entry was replayed.

## Scope remaining

- **Local PC:** this requested repair, regression testing and worker recovery are complete. A fresh naturally occurring TP1 race has not been forced on the broker: that timing was fault-injected in tests, with actual demo-history/readback verification separately passed. Future natural signals still pass all existing risk/freshness checks. The separately observed earlier demo detail-update rejection (runner retained provisional TP3849.7) remains an independent follow-up; this report does not claim that amendment was repaired. Historical evidence gaps and fleet capacity are unchanged.
- **Live server:** deployment/capacity acceptance unchanged.
- **Payment + email:** unchanged by this trading repair.
