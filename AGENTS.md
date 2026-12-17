# Trading App - Codex Instructions

## Project objective
Build a risk-controlled, news-aware MT5 trading system, starting with XAUUSD, then BTCUSD, then ETHUSD. US oil is deferred until the first three instruments pass collection, shadow, and demo gates.

## Controlling document
Use `docs/trading_system_blueprint.tex` as the authoritative product and engineering specification. If implementation choices conflict with the blueprint, stop and ask for confirmation before changing the design.

## Development mode
- Start with zero-paid-data mode unless explicitly told otherwise.
- Do not require paid APIs such as Alpha Vantage premium, NewsAPI Business, Benzinga, Bloomberg, Reuters/LSEG, Dow Jones, Kaiko, Coin Metrics, or Amberdata during the first phases.
- Use MT5 broker data as the execution source of truth.
- Use official/free sources first: FRED/ALFRED, official agency releases, GDELT, public crypto exchange APIs where terms allow, and broker/manual economic calendars.

## Safety rules
- Do not implement live trading before recorder, simulator, shadow mode, and MT5 demo gates pass.
- Do not let an LLM directly send orders.
- Deterministic risk controls must be outside the model and able to reject trades.
- All market/news/macro data must be stored point-in-time with arrival timestamps.
- Backtests must include bid/ask, spread, slippage assumptions, commissions, order rejects, latency, broker stop/freeze rules, and no future leakage.
- Prefer simple baselines before deep learning or reinforcement learning.

## Initial implementation order
1. Repository skeleton, configuration, schemas, logging, and tests.
2. MT5 broker recorder for XAUUSD demo data.
3. Broker measurement/scorecard script for IC/IC Markets demo and Exness demo comparison.
4. Point-in-time storage and data quality reports.
5. Event-driven simulator and baseline models.
6. Shadow mode.
7. MT5 demo execution only after approval.
8. Add BTCUSD, then ETHUSD, one at a time.

## Coding expectations
- For owner and customer directories, queues and histories that can grow, apply permissions and filters before server-side pagination. Use stable ordering and continuous row numbers. Give each independent list on a page its own pagination parameters. Keep older records reachable and use paged search for large selectors. Check a later page with more records than fit on the first page.
- Make small, reviewable changes.
- Add or update tests for any runtime code.
- Never commit secrets, broker credentials, API keys, account numbers, or tokens.
- Use environment variables or local ignored files for credentials.
- Keep generated datasets, logs, model artifacts, and MT5 terminal files out of Git.
- Commit changes with clear messages and summarize tests run.

## Teaching and handoff requirement
For every implementation task, Codex must explain the work as if teaching the project owner:
- what was built;
- why it was built;
- which files changed;
- how the owner can run it locally;
- how the owner can test it locally;
- what output indicates success;
- what common failures mean;
- what the next safe step is.

Do not only say that tests passed. Include the exact commands and a short explanation of what each command verifies.

When giving run/test instructions to the owner, prefer VS Code-friendly steps:
- mention opening the repository folder in VS Code;
- mention selecting the Python interpreter;
- mention creating/editing `.env` directly when configuration values are needed;
- explain any temporary PowerShell variables such as `PYTHONPATH` instead of assuming the owner understands them;
- provide both VS Code UI steps and terminal commands when possible.

Do not call the read-only MT5 recorder or broker scorecard phase "demo trading". Demo trading means order execution on a demo account and comes later. The next phase after the skeleton is read-only MT5 demo data collection/recording for XAUUSD.

## Ongoing documentation and code-comment requirements
- After every meaningful implementation or inspected real artifact, update
  `docs/current_project_handoff.md` so another chat can continue without relying
  on conversation history.
- Update `docs/project_commands.md`, `docs/project_file_map.md`, and
  `docs/xauusd_research_plan.md` whenever commands, files/functions, current
  status, results, or the next plan change.
- For a new or changed feature, maintain its change-impact entry in the file map:
  identify the rule owner, callers, customer and owner screens, background jobs,
  existing-data effects and regression tests that apply. Link detailed maps
  such as `docs/billing_change_impact.md` and record what was verified in the handoff.
  For trading or billing rule changes, update the affected row in
  `docs/trading_billing_audit_20261126.md`. Count the distinct call sites
  and screens checked when the change adds or removes a consumer. Record which
  paths need edits, which were tested, and any live acceptance still outstanding.
- Clearly distinguish code implemented, automated tests passed, operator command
  run, artifact inspected, and research conclusion reached.
- Add concise comments around non-obvious safety, chronology, leakage,
  mathematical, filtering, selection, and persistence logic. Do not comment
  obvious syntax line by line; comments must explain why a block exists and what
  invariant it protects.

## Owner's preferred plan format (November 3, 2026)
- Present plans and remaining-work updates in these three clearly separated
  categories: **Local PC**, **Live server**, and **Payment + email**.
- Within each category, retain the established phase/subphase numbers, explain
  the work in plain language, and clearly separate completed work from work left.
- Distinguish local implementation/simulated tests from real broker or deployed
  acceptance. If a subphase spans categories, label its local and deployment
  portions explicitly rather than implying completion of both.
- Identify the immediate next implementation and any external dependency.
  List deferred/separate work briefly afterward (MetaApi, native Android, ML).
- Current owner direction: prioritize local development. Keep Whop and crypto
  payments; defer payment integration/real-payment testing until the owner
  finalizes the domain and hosting. Use the owner's secondary personal email
  for email testing; sender/SMTP setup still needs secure configuration.
- Every owner operational button must have a documented equivalent server CLI
  command using the same authorization, validation and audit service. Show exact
  account scope, progress/result and limitations. Separate stopping a worker
  from closing positions; do not label read-only checks as trading controls.

## Open PostgreSQL connection incident

- Keep the 17 December 2026 gateway connection incident open until the owner asks to close it. When asked about the database leak, the 97 occupied connections or the website outage, read `docs/postgresql_gateway_incident.md` and give the full explanation in the reply. Cover the cause, evidence, emergency recovery, deployed fix, limits, verification and outstanding work. Distinguish the incident measurements from current server status.

## Continuing authorized product implementation
- Give the owner clickable dashboard paths for normal setup and operations, including authentication. Server commands belong in the operator reference as optional equivalents. If a routine step only exists in a terminal, implement its owner screen before handing it off.
- When the owner asks to continue through local phases, proceed to the next independent subphase after tests and documentation. Do not stop merely to ask for another implementation command. Respect external dependencies and existing no-trading/risk/ML boundaries.

## Implementation and Verification Rules

- Never claim a task is complete unless its implementation has been verified.
- Never claim tests have passed unless they were actually executed successfully.
- Do not conceal failed tests, missing dependencies, inaccessible files, incomplete implementations, or environmental limitations.
- Do not silently reduce the requested scope or substitute mock implementations for working functionality.
- Preserve existing functionality and user modifications.
- Do not make destructive changes, deploy to production, modify production databases, or change security configurations without explicit authorization.
- Distinguish verified facts from assumptions.
- Continue resolving ordinary technical obstacles independently when it is safe and authorized.

At the end of every implementation task, report:

1. Completed functionality.
2. Modified files.
3. Tests actually executed and their results.
4. Unverified functionality.
5. Remaining issues and blockers.
6. Decisions made without explicit user guidance.

A partially completed task reported accurately is preferable to an incomplete task reported as successful.
