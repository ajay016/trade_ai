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
- Make small, reviewable changes.
- Add or update tests for any runtime code.
- Never commit secrets, broker credentials, API keys, account numbers, or tokens.
- Use environment variables or local ignored files for credentials.
- Keep generated datasets, logs, model artifacts, and MT5 terminal files out of Git.
- Commit changes with clear messages and summarize tests run.
