# November 10 — loaded recovery fix, broker reports and retained-message audit

This continues existing phases 8.6e–f / 8.8c, 8.5e and 2.1–2.2. It does not introduce another phase or certify every local requirement as finished.

## Loaded fix and preserved positions

The three approved demo workers were restarted sequentially through the normal account runtime control service. Each returned to **Listening for signals** with a new process ID. The shared host/publisher stayed running. The previously tested pending-cancel lost-response repair is now loaded.

Immediately before/after the reload, all six positions matched exactly: ticket, identifier, volume, entry, SL and TP. Risk-policy hashes and per-account lot overrides/revisions matched before and after. No synthetic test orders, manual closures or real-money trades were sent in this turn. Existing automated channel trading continued.

At November 10, 02:19 Dhaka / November 9, 20:19 UTC, all three workers were still Listening for signals, with zero recovery attempts; host SERVING and publisher healthy. The six original positions were still present with the same volumes. Later channel instructions can legitimately update their protection; “preserved” does not mean freezing the controller's authorized signal management.

## Actual post-reload channel sequence

Read-only inspection of account-bound native evidence and product deliveries confirmed:

| Account | Actual result |
|---|---|
| Owner Exness | Both allocations of the 20:17 UTC entry filled at 0.02 lots each while an earlier pair remained open. TP1 closed at 20:18:05. The runner SL changed to its actual entry at 20:18:07, broker retcode10009, one amendment send. A subsequent repeated instruction returned ALREADY_PROTECTED with zero additional sends. |
| Owner IC Markets | The same new entry was rejected by the unchanged P2_GROUP_MARGIN_LIMIT check. The worker continued processing; subsequent management did not target the older pair. |
| Customer Exness | Same existing margin-limit rejection and wrong-target protection; the worker stayed running. |

This is genuine channel execution evidence, not a synthetic replay or a claim that all three accounts must take every signal. At the capture there were three owner Exness positions and two positions on each other account, with no pending orders. The isolated pending-order acceptance runner still requires its selected source identities to be flat.

## Reporting fixes implemented and applied

1. **Open native proof:** the shared native adapter's FILLED evidence does not carry the CLOSED history flag. Reporting now recognizes that exact open-proof contract, and still independently verifies identity, deal ownership, amounts, volume and the current position. CLOSED outcomes still need terminal history proof. Legacy attribution remains compatible.
2. **Broker clock:** reporting uses the source clock from the approved account manifest. IC Markets history queries and UTC filtering now agree with the execution adapter's approved clock. Raw capture timestamps remain unchanged. Existing immutable rows receive a separate verified clock correction; date filters, ordering, CSV, outcomes and accounting audit use corrected UTC. Ambiguous DST timestamps fail explicitly rather than being guessed.
3. **Broker correction records:** a zero-value MT5 correction record previously rejected an entire older capture. Corrections are retained as broker adjustments outside trading profit, including zero-value rows. Unsupported accounting types still reject rather than silently disappearing.
4. The offline audit no longer falsely says fixes are “not deployed”: a frozen report cannot determine a running worker's code version.

Applied reporting migrations0008 and0009. No new environment variables; IC Markets/Exness example configurations are unchanged. No trading policy, account settings, terminal permissions or ML edits.

## Broker report results

The IC clock repair recovered **38 omitted rows** and recorded **27 separate timestamp corrections** without rewriting their original evidence. Its six missing-history allocations were resolved. Open positions on all three accounts now report OPEN rather than missing history.

Matching the original owner ledger recovered **272 older Exness deal links**. A bounded September15–October10 capture added40 rows, including the broker correction, and linked28 more deals. All14 previously incomplete legacy allocations now have verified closed outcomes.

At the final report refresh (02:21 Dhaka), the saved allocation projections were:

| Account | Closed allocations | Open allocations | No-trade allocations | Incomplete allocations |
|---|---:|---:|---:|---:|
| Owner Exness, including legacy history | 161 | 3 | 3 | 0 |
| Owner IC Markets | 10 | 2 | 0 | 0 |
| Customer Exness | 22 | 2 | 0 | 0 |

These are historical broker allocations, **not test-case counts or complete signal counts**. Fifteen legacy Exness signal summaries remain incomplete because a target is absent/unresolved in retained execution evidence. Unknown-origin accounting rows remain77 Exness,42 IC Markets,0 customer. Unknown does not mean a missed trade; no manual/test/bot classification is guessed. Thirty-day accounting coverage/totals matched for all three accounts at the audited checkpoint.

## Nine-day retained audit

Rebuilt October20–23 and26–30 from frozen sources using current interpretation: **1,610 messages / 2,264 revisions**,569 actionable-or-review messages,298 with retained live receipts and271 without retained live receipts. The latter includes history retrieval and is not proof of271 missed orders. There are130 filled allocations in those saved execution snapshots; this does not prove full daily acceptance.

Evidence categories:65 native-entry messages,60 management-evidence messages requiring target-result review,37 details-link messages,49 recorded blocks,44 historical unrecognized messages,19 messages received while the session declined orders,24 without confirmed action evidence,271 without retained live receipt. Seventy-five reviewed wordings are newly recognized against the original review; this does not recover past trades.

Fourteen reviewed messages still have no executable current intent. They include invalid BUY-stop geometry and ambiguous direction/antecedent statements, plus genuine remaining functionality such as guarded pending-contract replacement (“Change sell limit to this…”), ordinal/multiple-price targeting and compound/priced instructions. **Those gaps are not merely market-open tests.** Do not claim the nine-day fixes cover every retained wording or that the entire local implementation is finished.

Private artifacts remain under `data/product_platform/acceptance/`: `completion_*20261110*`, `completion_positions_*`, `recovery_20261108/completion_*`, and `nine_day_audit_20261110/`. The frozen-source audit includes hashes and per-message evidence. No private message texts or identifiers are committed here.

## Tests and normal use

**175 reporting/browser tests passed** in41.012s against isolated PostgreSQL; includes owner/customer isolation, native open/closed evidence, UTC date boundaries, legacy corrections, rollback, filters, pagination, CSV and desktop/tablet/mobile browser navigation. **94 native/product pending/adapter/audit tests passed** in30.285s with injected broker effects. Earlier173-reporting-only run passed; these totals overlap and must not be added as distinct tests. Migration drift and whitespace checks passed.

Normal use: sign in at `/login/`, inspect **Accounts → Signal history / Reports**, and **Operations** for worker state. **Trades & reports → TP1 / TP2 outcomes / Signal outcomes** shows the corrected projections. No start/restart command is needed to inspect reports. The trading workers are already running.

Operator/test reference (from the repository in VS Code; select the matching venv):

```powershell
cd 'E:\Work and Projects\NSU\freelancing_projects\trading_app\trade_ai'
.\web\.venv\Scripts\python.exe web/manage.py migrate reporting --noinput
.\web\.venv\Scripts\python.exe web/scripts/test_product.py reporting portal.test_outcomes_browser --keepdb
$env:PYTHONPATH='src;tests'
.\venv\Scripts\python.exe -m unittest test_p2_product_pending_sequences test_p2_pending_native test_p2_pending_sequences test_p2_account_adapter test_demo_pending_acceptance test_demo_acceptance_probe test_p2_message_evidence_audit
```

PYTHONPATH exposes project source/test fixtures in that terminal. Tests use isolated DB/injected broker effects and should end in OK. Run product suites sequentially. Migrations above are already applied locally. Optional reporting-only operator collection uses the existing `product_report_collect --account ACCOUNT_UUID --terminal-path "EXACT_TERMINAL_PATH" --days 31` command; it inherits the approved clock automatically. No new clock setting should be invented in .env.

## Left, using the original categories

**Local PC:** 8.6c.3c / 8.6e–f / 8.8c pending placement/cancel/fill/restart and longer fault acceptance remain; occupied identities prevent the isolated order runner while preserving those positions. Actual Exness post-TP1 break-even success is now evidenced. 2.1–2.2 retains the historical gaps and remaining language/targeting implementation above; missing past receipt evidence cannot be recreated. 8.5e still has unknown-origin rows and15 incomplete legacy signal pairs; all known allocation histories now resolve. 8.6g sustained busy-market resource/latency capacity measurement remains; three accounts do not establish100–300-account capacity.

**Live server:** 8.7c–f / 8.8d–e selected Windows host/domain, deployment, reboot/logoff, recovery, security, backups, alerts and measured capacity.

**Payment + email:** 8.4d/g / 8.3g production Whop/crypto and billing/delivery acceptance after hosting/domain. Local SMTP configuration does not establish production delivery.

Next implementation within the existing Telegram scope is guarded pending-contract replacement and explicit target/compound-message handling, followed by end-to-end account-worker tests. No changes to risk rules are implied. ML stays separate; MetaApi and native Android remain deferred.
