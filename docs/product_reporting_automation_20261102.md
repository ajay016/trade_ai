# Product 8.5d–e: automatic reporting and verified attribution

## Implemented

8.5d adds a bounded reporting tick and Windows task separate from trading and ML.
It requires an already running configured MT5 executable and a previously bound
owner reporting account. It never logs into another account, sends orders or
invokes the trading controller. PostgreSQL session locks cover both the account
and terminal; concurrent ticks return COLLECTOR_BUSY. The initial page is seven
days, subsequent pages overlap one day, and long outages catch up seven days at
a time without silently jumping the cursor to today. The cursor advances only
after verified import. A crash after import can replay without duplicate deals.
Clock rollback cannot move coverage backward. Diagnostics import independently
when MT5 is absent; failures retain the last successful broker data.

Windows task `TradeAI-Product-Reporting` runs every minute and at sign-in under the
current signed-in user's limited token, with overlapping instances ignored. It
does not wake the PC, run while signed out or require Codex. An absent MT5 instance
is a waiting state, not permission to launch MT5. Failure details are deliberately
sanitized; the manual read-only collector remains the diagnostic command. Logs
rotate at1MiB and contain no broker credentials. Owner Controllers/Incidents show
attempt/success/coverage times, broker collection state and diagnostic state.
CAUGHT_UP describes the last collection, not continuous connection or order readiness.

8.5e adds separate provenance records so immutable imported deal data is not
rewritten. Legacy owner-demo attribution verifies capture/account fingerprint,
ledger account binding with the existing local identity key, history verification,
deal ticket, position identifier, instrument, side, volume and allocation. It
rejects duplicate ownership and conflicting prior attribution. It imports no
trading modules and writes no ledger/approval file. Unmatched deals remain unknown,
not guessed manual. Customer accounts and live accounts cannot use this legacy
owner-only attribution command. Worker-specific customer evidence remains pending.

Trade reports and CSV exports now show verified bot origin, signal key and TP1/TP2
allocation. Allocation identifies the intended target, not proof the target was
hit. CSV formula escaping applies to signal keys too. Tenant filtering applies to
both reports and exports. Automatic ticks retry provenance after successful
accounting; changing/unavailable ledgers cannot discard broker accounting.

The audit command finds capture-coverage gaps and compares PostgreSQL row counts,
net trading results and cashflow to complete stored capture windows. A covering
chain avoids adding overlapping totals together; the latest capture is checked
too. This is captured-broker agreement, not proof of complete Telegram instruction
coverage, account-opening history, trading-day acceptance or strategy profitability.

## Actual evidence

- Read-only demo restart reconciliation passed around02:41 Dhaka November2,2026;
  zero positions/pending orders and zero orders sent. Controller remained stopped.
- Scheduled reporting returned CAUGHT_UP, diagnostics IMPORTED and zero failures.
  Windows task LastTaskResult0; subsequent runs also returned attribution VERIFIED.
- Bounded31-day capture imported294 accounting rows,117 additional to the prior
  product history.282 trade rows matched bot execution evidence;12 remain unknown.
  These are individual entry/exit accounting rows, not294 separate signals.
- Requested captured interval October1 20:51:29UTC through November1 20:51:29UTC:
  no coverage gaps and covering-window/latest-window accounting totals matched.
- PostgreSQL migrations0005/0006 applied after a private backup. Post-change backup
  restored into a disposable database:40 tables/37 migrations matched; temporary
  database removed. Broker/source financial details and backups remain ignored.
- No risk setting, demo controller code, order, account switch or ML code changed.
  Recovery updated only the existing controller's recovery evidence/halt state.

## Validation

Targeted reporting/import/controller tests, concurrency and failure injection,
plus responsive owner browser navigation and customer report/CSV navigation were
run. Initial failures were test fixture timestamps, a wrong browser class label,
and a seeded-deal lookup that selected two rows; corrected and rerun. The first
database attempt found the isolated test cluster stopped; started that existing
cluster. The first controller test attempt was blocked by sandbox temporary-file
permissions; the same simulated tests passed outside that sandbox. No failed test
run is represented as passing. See the final progress/handoff for cumulative counts.

107 focused simulated controller tests passed in120.501 seconds before the broader
suite. They use fake broker boundaries and are not a new live-market acceptance.
Integrated browser attachment was unavailable in this session; actual browser
navigation was exercised with the project's Chromium/Playwright test suite against
the isolated Django/PostgreSQL test application. No production login bypass used.

## Run and inspect

See `product_platform_commands.md` for reporting commands and
`p2_project_start_commands.md` for the separate demo-controller instructions.
No .env changes are required. Existing ICMarkets/Exness presets remain intact.

Known limits: Windows must stay signed in/awake; the product database and MT5 must
be available. The task watches only the explicitly registered owner account and
does not switch accounts. Attribution cannot label the12 unmatched rows without
additional evidence. Reporting success never enables orders or clears a trading
halt. Multi-user broker execution, production alert delivery and deployment gates
remain separate unfinished phases.

Final cumulative evidence: **262 product tests passed in187.734s, including15 browser journeys**. Extended simulated controller suite: **275 tests passed in151.109s** in addition to the107 focused tests. Final controller status P2_DEMO_READY_TO_START/STOPPED, last_error=null. No demo orders or controller start.
