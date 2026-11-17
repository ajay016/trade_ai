# Closed-trade SL-to-entry reporting repair — November 18, 2026

Existing phases **8.6e–f / 8.8c**, local management integration and verification. No new phase, risk rule, environment variable or migration.

## Finding and correction to the earlier diagnosis

The November 17 instruction 21139, “TP 1 is hit / + 120 pips profit / Move sl to entry,” did not miss an open demo runner. The earlier handoff called its `UNRESOLVED_SOURCE_REFERENCE` outcome a linking failure before checking the closing deals. That conclusion was incomplete.

Actual Exness demo history and the management ledger establish this sequence (Dhaka, November 17):

| Time | Evidence |
|---|---|
| 21:49:42–43 | Message 21137 opened demo allocations 5438938205 and 5438938578. |
| 21:50:04.075 | First allocation closed at its TP, 3876.000. |
| 21:50:07.207 | Automatic runner protection confirmed the second allocation's SL changed from 3900 to its exact fill, 3877.808; TP remained 3850. MT5 returned 10009. |
| 21:50:13.815 | Runner closed at 3877.808, broker reason SL, profit 0 before any costs. |
| 21:52:09 | Channel published the later move-to-entry instruction. Both allocations were already closed. |

The real account had rejected entry 21137 under its existing combined funding check; it did not have this pair. That rejection must not be relabeled as a successful closed trade.

## Implementation

- `workflow_binding.capture` retains positive, verified closure evidence for complete two-allocation ideas separately from executable open allocations. A missing position alone, unknown history, canceled pending order, rejected entry or partial pair does not qualify.
- Latest-entry resolution recognizes that proven closed idea while retaining chronology, source revision, ownership and deletion barriers. It never substitutes an older surviving trade.
- Binding produces `ALREADY_CLOSED`, with no executable targets and no native action, for the proven closed pair.
- Management execution and restart reconciliation report the instruction processed with no update needed. Claims alone still do not count as successful execution.
- The close-before-entry dependency recognizes the new positive closure outcome, preserving the existing ability to process a subsequent fresh signal.
- The panel label says: “The intended trades were already closed; no update was needed.”

Persisted historical instruction 21139 was not replayed, rewritten or given renewed authority. Its original audit outcome remains recorded; this report supplies the verified explanation. Future accepted messages use the repaired result.

## Tests and limits

**205 distinct automated tests passed:** 199 native/controller management regressions plus 6 panel-copy tests. The broad native run initially had 198 passes and one failure: the dependency consumer did not yet accept `ALREADY_CLOSED`. After fixing that integration, all 17 dependency tests passed on a targeted rerun. This is not claimed as a single uninterrupted 205-test run.

New regression coverage:

- A late TP1 claim plus entry-stop instruction for a closed newest pair leaves an older open pair unchanged and makes no sends.
- That no-action success survives duplicate delivery and restart reconciliation.
- Identical Telegram edits preserve the details alias; a still-open runner is updated to its own actual fill.
- Missing closing history never becomes an “already closed” success.
- Existing tests cover BUY/SELL, actual per-allocation fills, explicit older-group replies, unresolved replies, rejected newest entries, deleted sources, crossed-entry recovery and broker rejection handling.

**Actual demo verification:** the read-only acceptance script fetched both positions' closing deals from the enrolled Exness demo terminal. Against isolated copies of the historical context, the production binding functions reproduced the old source reason and returned `ALREADY_CLOSED` with zero targets after repair. `order_send` and `order_check` are blocked by the read-only module. This is broker-history verification, not a newly placed demo entry or a fresh market SL amendment. The actual earlier SL amendment is independently confirmed by the management ledger and broker SL exit.

Private evidence: `data/product_platform/acceptance/sl_entry_link_20261118/` contains the verification script/result, policy baselines and before/after position evidence. It is ignored by Git; no credentials are printed or committed.

## Loaded runtime

At approximately 00:34 Dhaka on November 18, only Ajay Dmo 3's worker was restarted through the existing scoped runtime control. PID changed from 29228 to 21004; fresh status was Listening for signals, with no last error.

The unrelated open demo SELL 5439479862 was preserved exactly: volume 0.05, entry/SL 3867.009, TP 3840. Real worker PID 29100 remained running and listening. Both accounts' settings/manifest digests, approval state/expiry, lot overrides, lot revision and channel-size option matched the pre-reload values.

The real worker continues its already-loaded code until its next authorized reload; it has not loaded this reporting-only change yet. No real test trades, manual test amendments, missed-entry replay, risk changes or ML changes were performed.

## Commands and normal navigation

Normal use: **Accounts → Signal history** for the instruction outcome, and **Accounts → Reports** for actual closes. Old audit rows are retained rather than silently rewritten.

Run the regression tests from the repository directory:

```powershell
cd 'E:\Work and Projects\NSU\freelancing_projects\trading_app\trade_ai'
@'
import unittest
patterns = ['test_p2_workflow_binding.py', 'test_p2_workflow_execution.py',
 'test_p2_entry_linking.py', 'test_p2_explicit_entry_stop.py',
 'test_p2_entry_stop_recovery.py', 'test_p2_provisional.py',
 'test_p2_management_execution.py', 'test_p2_management_retry.py',
 'test_p2_entry_dependencies.py', 'test_p2_deleted*py']
suite = unittest.TestSuite(unittest.defaultTestLoader.discover('tests', pattern=p) for p in patterns)
result = unittest.TextTestRunner(verbosity=1).run(suite)
raise SystemExit(not result.wasSuccessful())
'@ | .\venv\Scripts\python.exe -
.\web\.venv\Scripts\python.exe web/manage.py test portal.test_activity_copy --noinput
```

The tests use simulated native execution, not operational account orders. Success is `OK`; the panel tests require no test database.

Owner-only equivalent of the scoped demo reload already performed:

```powershell
.\web\.venv\Scripts\python.exe web/manage.py product_account_runtime restart --owner platformowner --account c7d29e0f-8aa0-4dcd-8806-58bc3d1e916b --request-id f5699c13-28b5-4e02-88c5-213e71119e05 --reason "Load tested closed-trade SL instruction reporting fix; preserve positions and risk policy; no missed-entry replay"
```

The request ID makes an identical retry idempotent. This is an operational reload, not a unit test; no need to run it again. Restart preserves positions but briefly pauses channel-driven management for that account. A fresh Listening status, not merely a process PID, verifies recovery.

## Remaining scope

- **Local PC:** this reporting/binding repair is implemented, regression-tested and loaded on the demo worker. No new feature phase remains for this incident. Real worker loading is deliberately deferred to its next authorized reload; its trading process was preserved.
- **Live server:** this local check does not certify deployment or server capacity.
- **Payment + email:** unchanged and outside this repair.

Neither the original nine-day tests nor this repair proves every future broker condition. No missed signals or expired management instructions should be replayed to test this change.
