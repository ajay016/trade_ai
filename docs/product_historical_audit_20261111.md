# Historical Telegram/trade audit and management repair — November 11, 2026

**The identified runtime/reporting repairs are implemented, tested and loaded. Historical nine-day acceptance is not a blanket pass.** Final checked state at 02:56:00 Dhaka: all three demo workers Listening for signals, publisher alive; owners flat; customer's two positions and exact protection preserved. Risk-policy hashes and account lot-rule values/revisions match the pre-test snapshot. ML was not touched.

## What changed and why

1. Entry-validation proof previously gated existing-position management. Missing proof could cause close/SL/TP messages to receive no final decision or be blocked before reaching management. Entry validation now applies to new entries; management/cancellation retain their own active-session, authorization, ownership, freshness, risk and broker checks. Automatic runner protection follows the same separation. Both the legacy controller and product account sessions use the repair. No risk threshold or deadline was widened.
2. Audit dates and ordering now use UTC instants, including offset timestamps. Wrapped entry rejections are counted as known blocked decisions. Product audits join publisher receipts, exact account/revision delivery acknowledgements and native evidence; another account's decision or a later edit cannot fill a missing result. Source deletion is explicitly annotated rather than described as an unexplained journal loss.
3. Signal reports distinguish a verified closed partial pair from an unproven missing second allocation. Only an account/epoch-bound engine record with explicit unsent allocations and exact matching native requests can produce `PARTIAL`. There is no invented TP2 fill or profit. Importing a product ledger no longer downgrades a verified legacy-ledger summary.
4. Verified, signed isolated-demo-test provenance is recorded separately from immutable broker deals and channel attribution. The Trades report now offers **Origin → Demo test**, including CSV and customer isolation. Conflicting, tampered, wrong-account or wrong-epoch evidence is rejected.

Migration `reporting.0010_demo_test_provenance` was applied locally. No new environment variables; IC Markets and Exness examples remain unchanged.

## Actual demo test, including independent broker-history verification

The two flat owner workers were stopped for a bounded isolated test. Customer positions remained open. The test entered a pair, withheld only the isolated workspace's entry proof, sent TP1-close/SL-to-entry, then TP2-close. It never removed operational proof or altered risk settings.

| Broker | Existing lot rule selected | Expected / actual entries | Duplicates | Broker deal rows | Realized test net |
|---|---:|---:|---:|---:|---:|
| Exness demo | 0.03 per target | 2 / 2 | 0 | 4 | USD +0.15 |
| IC Markets demo | 0.02 per target | 2 / 2 | 0 | 4 | USD -0.10 |

Both TP1 and TP2 closed and both accounts ended flat. SL-to-entry reached management but was correctly rejected as `P2_MANAGEMENT_STOP_DISTANCE` at the unfavorable market quote; the next close still succeeded. **This run does not claim a successful actual break-even amendment.** Earlier actual SL-to-entry acceptance remains documented in `product_broker_disconnect_entry_stop_20261110.md`; this turn's favorable-price simulated sequences verify it without entry proof. Test P/L is functional-test cost, not strategy performance.

Private run: `data/product_platform/acceptance/acceptance_demo_20261110_204505_66ff58`. Independent `history-audit.json` files verify exact orders/deals and no unrecorded extra entry. Verified test deals were registered before normal account reconciliation. Owner workers were restored, then the customer worker reloaded with existing positions preserved. All three loaded the new code.

## Test results

- **216** broader controller, product-session, workflow, pending, provisional-entry and unsent-management regression executions passed.
- **8** focused missing-entry-proof scenarios passed: OPEN → details → TP1 close/entry stop → TP2 close → next signal, first management with no position, authorization rejection, fresh full-entry validation, shared product paths with simulated demo/real identities, and exact pending cancellation followed by a fresh entry in both modes. No real-money orders were sent.
- **11** audit tests passed: exact account/revision isolation, publisher versus broker evidence, source deletion, UTC day/ordering, known skips and HTML escaping.
- **190** isolated PostgreSQL reporting/account-lifecycle/browser tests passed. Follow-up **32** reporting/provenance/browser tests passed after adding the new Demo test filter browser coverage. Browser navigation verified populated reports, filters, pagination, exports and 390/768/1440px layouts without page errors.

Suites overlap; do not sum them into a unique-test count. Initial fixture imports/test-runner setup errors were corrected and rerun. The final reporting run recreated its existing disposable test database; the operational database was not used for test fixtures.

## Historical evidence reviewed

Private frozen reports: `data/product_platform/acceptance/historical_audit_20261111/`. Account-specific reports and the legacy report include individual texts/revisions, decisions, entry evidence, later-detail links and per-target management results. They must remain local.

**Legacy nine UTC trading dates:** October 20, 21, 22, 23, 26, 27, 28, 29 and 30. **1,643 messages, 2,322 revisions, 576 actionable/review messages.** The last category includes HOLD and review notes; it is not an order count.

| Historical evidence classification | Messages |
|---|---:|
| Native entry evidence | 67 |
| Later-detail link evidence | 38 |
| Management evidence requiring target-result interpretation | 63 |
| Known blocked/rejected decisions | 57 |
| Session explicitly not accepting orders | 19 |
| Historical initial-parser rejection | 44 |
| Live receipt but no confirmed action evidence | 17 |
| No live receipt in retained journal | 271 |

Of the 44 historical parser-rejection messages, **41 now produce supported actions** under the current parser. This confirms recognition, not retroactive execution. Earlier unsupported-wording review contained 15 examples: eight now recognized, seven still ambiguous, invalid or non-executable. Examples still not guessed include a directionless “JUST OPEN,” an unspecified extra-position call, a BUY with its stop above entry, an unclear “Enter somewhere between…,” and retrospective/conditional statements without a definite new order. Size commentary does not override account rules.

**Current product snapshot:** 361 publisher receipts, 962 account delivery records; 162 unique messages including 73 actionable/review messages per account on November 8–10.

| Classification | Owner Exness | Owner IC Markets | Customer Exness |
|---|---:|---:|---:|
| Entry evidence | 14 | 10 | 18 |
| Detail link | 9 | 6 | 13 |
| Management evidence | 11 | 12 | 22 |
| Known blocked decision | 23 | 28 | 17 |
| No confirmed action | 1 | 1 | 1 |
| Delivery but journal redacted/missing | 1 | 1 | 1 |
| No retained account delivery | 14 | 15 | 1 |

The one no-decision message was a TP1/SL-to-entry instruction received **before the earliest recorded product trade**; it is not evidence an existing product position was left unprotected. It nevertheless exposed the reproducible proof-gate defect fixed here. The one delivered/redacted message has a retained source-deletion event. Some owner delivery gaps coincide with authorized acceptance/reload windows; absent historical eligibility evidence does not establish a missed eligible trade. Stale/backlogged management instructions remain rejected under unchanged policy.

The legacy results preserve failures that occurred under old code and old approved policies. They do not reintroduce superseded risk settings. Missing live receipts cannot be reconstructed as successful handling from historical backfill or provider profit claims.

## Broker-report reconciliation

- **183** signed test deal rows identified: 96 Exness, 87 IC Markets. These include eight deal rows from this turn's actual test.
- **13** verified partial signals correctly classified: 12 Exness, one IC Markets. Only closed actual allocations contribute net; unsent targets are explicit.
- **4** older Exness signal pairs remain incomplete: the older engine records lack explicit proof for the missing target. Their actual known closed allocation is reported; no open position is inferred from this reporting limitation.
- **21** Exness deal rows remain unknown origin: 12 during October 20/23 and nine predating the nine-day window. Exact-ticket searches of retained acceptance ledgers found no additional proof. IC Markets and customer unresolved-origin counts are zero. Do not label unknown rows manual/channel/test from timing alone.

## Resource observation

Completed a 15-minute, three-terminal observation: **60/60 samples**, zero failed/missing/empty samples, no process-set changes. Peak combined terminal RSS **301 MiB**; machine CPU sampled peak **8.009%**, p95 **7.609%**. This measures terminals and sampled host CPU, not total product memory or continuous CPU coverage. Dispatch history yielded **29** usable first-attempt samples: median **2.69 seconds**, p95 **6.49 seconds**, 399 deliveries and zero unfinished at capture. This is publisher-receipt-to-first-attempt evidence, not confirmed fill latency or an SLA. Tests, off periods and the small sample constrain interpretation. **100–300-account capacity is not certified.**

## Current plan — same phases, no new numbering

### Local PC

**Completed this turn:** 8.6c.3c / 8.6e–f / 8.8c management repair, actual two-broker acceptance and worker reload; 8.5e report fixes and provenance; 2.1–2.2 retained per-message audit; 8.6g 15-minute observation and dispatch analysis.

**Left:** historical acceptance cannot be declared clean while the above missing evidence/ambiguous instructions remain. No additional specific runtime implementation bug is presently reproduced in the tested scope. Future qualifying channel activity must verify the loaded fixes; it cannot repair old missing evidence. Larger representative busy-market load measurements remain before declaring host capacity. These are evidence/acceptance limits, not newly invented implementation phases. If new evidence reproduces a bug, fix it under these same phases.

### Live server

**8.7c–f / 8.8d–e:** selected Windows host/domain, service identity, TLS/private networking, backups/restore, alerts, reboot/logoff and deployed load/recovery acceptance. Cannot finish host-specific acceptance without the chosen host.

### Payment + email

**8.4d/g / 8.3g:** Whop + crypto production integration/acceptance and scheduling after domain/hosting selection; production sender/delivery acceptance. Local email setup is separate. ML remains with the other chat; MetaApi/native Android deferred.

## Use the panel

Normal operation needs no new command. Sign in at `http://127.0.0.1:8000/login/` → Accounts → account card → Signal history/status. Owner Operations exposes the message inbox and worker recovery. Trades & reports → **Origin: Demo test** separates testing; **Signal outcomes → Partial** shows one-target signals with verified unsent counterparts. Existing workers already run; do not start duplicate controllers.

## Operator/test commands

Run from the `trade_ai` project folder. Audit commands read only frozen local files; they do not send orders.

```powershell
.\venv\Scripts\python.exe -m unittest discover -s tests -p test_p2_management_without_entry_proof.py -q
.\venv\Scripts\python.exe -m unittest discover -s tests -p test_p2_message_evidence_audit.py -q
.\web\.venv\Scripts\python.exe web/scripts/test_product.py reporting.test_outcomes reporting.test_test_provenance portal.test_outcomes_browser
.\venv\Scripts\python.exe -m trading_app.services.p2_message_evidence_audit --snapshot-dir data/product_platform/acceptance/historical_audit_20261111/legacy --dates 2026-10-20 2026-10-21 2026-10-22 2026-10-23 2026-10-26 2026-10-27 2026-10-28 2026-10-29 2026-10-30
.\venv\Scripts\python.exe -m trading_app.services.p2_message_evidence_audit --snapshot-dir data/product_platform/acceptance/historical_audit_20261111 --account-id <account-UUID> --dates 2026-11-08 2026-11-09 2026-11-10
.\web\.venv\Scripts\python.exe web/manage.py product_terminal_resources dispatch --owner platformowner
```

Test success is `OK`; generated audit HTML is a classified evidence report, not a pass/fail certificate. Current operational report reconstruction uses the existing `product_report_collect` / `product_report_attribute` owner commands; exact account-bound evidence is required. Default `demo_pair_acceptance.py --run-demo --existing-terminals` now also withholds isolated entry proof before management; it **sends demo orders** and requires both source owners stopped/flat. It is not a routine start command. See the existing operator runbook for account start/stop/reconcile equivalents.
