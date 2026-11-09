# Phase 8.5e — execution outcome reports

## What changed

Trades & reports now has three views: **Broker accounting**, **TP1 / TP2 outcomes**, and **Signal outcomes**. Each keeps the current account/customer scope, server-side sorting, filters, numbered pagination (10 rows by default), and CSV export. Customers see only their own accounts; owners explicitly select personal, customer or fleet views.

The outcome builder runs after the existing account-bound ledger attribution step. It does not call MT5, authorize orders, restart processes, change risk settings or read ML artifacts. Demo and Real reporting use the same code. New reporting migration `0007_allocationoutcome_signaloutcome` creates two additive projection tables. The confirmed account-removal service also removes these projections.

## Evidence contract

- A closed allocation needs the verified account/ledger binding, matching signal/target/position/deal links, full opening and closing volume, chronological deals, matching signed profit/commission/swap/fees and no matching position in that capture.
- Entry costs are included even when the entry occurred outside the selected report window. Earlier collected history pages can supply those deals.
- TP1 closing while TP2 remains open gives an **Open** signal, without a final combined result. Missing target/history, partial volume, uncertain broker result or conflicting costs gives **Incomplete**.
- A broker-confirmed canceled/expired/rejected pending order can be **No trade**, only with verified no-fill evidence; a return code alone is insufficient.
- A completed signal requires both existing target allocations to be resolved. A closed target plus a confirmed unfilled target is shown with each target's actual state, not two claimed fills. Currencies stay separate.
- Repeated evidence does not duplicate outcomes. Older captures cannot overwrite newer projections. Original accounting rows remain immutable; projections can be revised when new evidence changes the interpretation.

These are **known execution-attempt outcomes**, not a complete audit of every Telegram message. Messages rejected before an attempt remain in the account's **Signal history**. Unknown-origin rows are not guessed into bot trades. Open status describes a saved capture, not current controller health. Broker close-cause classification and profitability forecasts are not added.

## Open it

1. Sign into `http://127.0.0.1:8000/login/` with email, password and MFA.
2. Open **Trades & reports → TP1 / TP2 outcomes** or **Signal outcomes**.
3. Filter account, state and UTC dates; expand **View evidence** for the explanation, volume and recorded costs.
4. Use **Signal history** beside an account to investigate rejected messages.
5. Owners can select **All-account outcomes**; customers cannot access that scope.

No command is needed to view/export reports. Existing scheduled successful collection/attribution populates the new projections. Existing broker rows alone do not populate a completed outcome; a matching ledger is required. No historical success is claimed merely because these screens exist.

## Operator commands

From the repository folder in VS Code, use `web/.venv/Scripts/python.exe` as the interpreter. If the web server is already running, do not launch a second copy.

```powershell
cd 'E:\Work and Projects\NSU\freelancing_projects\trading_app\trade_ai'
.\web\.venv\Scripts\python.exe web/manage.py migrate reporting
.\web\.venv\Scripts\python.exe web/manage.py runserver 127.0.0.1:8000
```

The first command applies reporting schema only; the second serves the website, not the trading controller.

Optional operator re-attribution of an already imported, stable private capture:

```powershell
.\web\.venv\Scripts\python.exe web/manage.py product_report_attribute --product-account --owner platformowner --account ACCOUNT_UUID --file "PRIVATE_BROKER_CAPTURE.json"
```

This reads the corresponding account workspace's bound ledger and writes reporting evidence/projections only. `ATTRIBUTION_VERIFIED` reports link counts and updated allocations. `ATTRIBUTION_NOT_APPLIED` means identity, stable evidence or ledger validation failed; it does not clear a halt or retry orders. Never substitute another account's ledger.

## Tests

Run sequentially, using the disposable PostgreSQL cluster on 55438. These tests disable execution and never use operational account credentials:

```powershell
.\web\.venv\Scripts\python.exe web/scripts/test_product.py reporting.test_outcomes portal.test_outcomes_browser
.\web\.venv\Scripts\python.exe web/scripts/test_product.py reporting portal trading
```

Checks cover complete pairs, TP1-before-TP2, split and partial exits, missing opening history, costs/uncertainty, older/duplicate evidence, cross-page history, Demo/Real parity, customer/account isolation, duplicate tickets, date boundaries, distinct currencies, deletion cleanup, CSV escaping, populated tables and filter/pagination navigation. Chromium captures customer/owner views at 390/768/1440 pixels. Screenshots and logs stay in ignored `data/product_platform/`.

Final result: **236/236 reporting, portal and trading-account tests passed in 480.781 seconds**, including 18 new outcome tests and the populated owner/customer browser flow. Final log: `data/product_platform/outcome_integrated_final.log`. Twelve responsive outcome screenshots were generated; representative desktop, tablet and phone captures were visually inspected. Schema drift check reported no changes; staged whitespace checks passed. An earlier integrated run had one browser assertion still expecting the raw evidence code after the readable explanation changed; the final complete rerun passed after updating that assertion. These are isolated software tests, not newly executed demo trades.

## Scope and next work

This finishes the planned **8.5e local outcome-report implementation**. Private historical reconciliation and operational acceptance remain separate. Next: use available broker/ledger evidence to reconcile history, then perform **8.6c.3c / 8.6e–f / 8.8c** controlled multi-account market/recovery acceptance when trading can be interrupted. **8.6g / 2.1–2.2** measured capacity and the retained Telegram trading-day audit remain. Live hosting and payment/email dependencies are listed in `product_remaining_work.md`.

No new environment variables. Existing IC Markets and Exness examples remain unchanged. Risk policies, trading processes and ML are unchanged.

## Saved-data verification — November 9–10

The additive migration was applied successfully to the local product database. The latest stored capture for each of three accounts was checked against its saved capture digest and its own bound ledger; all three attribution calls succeeded, with zero orders and no controller changes. This used saved files only, without opening or connecting to MT5.

At the reporting check, 16 allocations had verified complete entry/exit/cost evidence and seven signal groups were completed. Eight allocations across five signal groups remained incomplete: six lacked verified broker-history confirmation; two referenced four deal tickets absent from the stored deal rows. The current product database contained 77 accounting rows, including 32 bot-linked trade rows and 43 unknown-origin trade rows. These are point-in-time reporting counts, not fresh trades or a claim that every Telegram message was handled.

A bounded read-only scan examined 2,648 saved broker-capture files for those four missing tickets, restricted to matching account identity and mode. None were found. One file was unreadable or changing and was left untouched, so the scan does not claim every retained file was readable. Fresh matching broker history is needed to resolve the missing-deal cases. Unknown attribution was not guessed or relabeled.

Private aggregate audit artifacts: `data/product_platform/outcome_saved_evidence_audit.json` and `outcome_missing_evidence_audit.json`. Raw messages, credentials and account identifiers were not published. Collector status at the read was two `WAITING_FOR_MT5` and one `CAUGHT_UP`; these are saved collector statuses, not proof of current terminal/controller health.
