# Codex Setup and Handoff Guide

This guide explains how to continue the Trading App project in Codex without losing the project decisions from the planning chat.

## Recommended Codex setup

Use **Codex App/local on Windows as the single primary environment** for this project.

This project depends on MetaTrader 5, broker demo terminals, local credentials, and Windows-specific execution checks. Moving work back and forth between cloud and local environments will create confusion. Therefore, the default project workflow is:

```text
Codex App on Windows -> local repo changes -> git commit/push -> server pulls later
```

Codex Cloud is optional and should only be used later for code review or documentation tasks that do not touch MT5. Do not split active implementation between Codex Cloud and local Windows unless the owner explicitly decides to do so.

### Use Codex App on Windows for the whole initial project

Use the Codex App on the Windows machine that has MetaTrader 5 installed. This is the correct place for:

- MT5 Python integration;
- broker demo login;
- symbol discovery;
- broker scorecard scripts;
- tick/spread recording;
- demo order checks;
- demo-only execution tests.

Reason: MT5 is a desktop terminal workflow. A generic cloud container usually will not have your broker's MT5 terminal, login session, or Windows-specific setup.

### Codex Cloud policy

Do not use Codex Cloud for the initial implementation unless local Codex App becomes impossible. Codex Cloud can be useful later for repo-only review, but it is not the selected primary environment because it cannot naturally operate the owner's local MT5 terminal.

## Codex App/local settings

On Windows:

1. Install the Codex App and sign in.
2. Open the local repository folder.
3. Use Local mode for all initial project tasks.
4. Confirm Git works locally:

```powershell
git status
git pull
git push
```

5. Keep broker credentials in environment variables or an ignored local file, never in Git.

## Project instruction files

Keep these files in the repository:

- `AGENTS.md` for durable Codex instructions.
- `docs/trading_system_blueprint.tex` as the controlling architecture/specification.
- `docs/codex_setup.md` as the setup/handoff guide.
- `docs/deployment_and_multiuser_plan.md` as the hardware/VPS/API/multi-user plan.
- `docs/project_layout_and_git.md` as the project type, layout, and Git setup guide.

## New chat start checklist

When starting a new Codex chat, do not rely on memory from the old conversation. Do this:

1. Open the local repository in Codex App on Windows.
2. Tell Codex to read `AGENTS.md` first.
3. Tell Codex to read `docs/trading_system_blueprint.tex` second.
4. Tell Codex to read `docs/codex_setup.md` third.
5. Tell Codex to read `docs/deployment_and_multiuser_plan.md` fourth.
6. Tell Codex to read `docs/project_layout_and_git.md` fifth.
7. Paste the first prompt from the next section.
8. Ask Codex to summarize the project back to you before writing code.
9. If the summary is wrong, correct it before implementation starts.
10. Start with the first implementation task only: project skeleton, config, schemas, tests, and broker scorecard module design.

Uploading only `docs/trading_system_blueprint.tex` is usually enough for the architecture, but it is better to include all current guidance files:

- `AGENTS.md` tells Codex how to behave in the repository.
- `docs/trading_system_blueprint.tex` tells Codex what to build.
- `docs/codex_setup.md` tells Codex how you want to run the project.
- `docs/deployment_and_multiuser_plan.md` tells Codex the hardware/VPS/API/multi-user constraints.
- `docs/project_layout_and_git.md` tells Codex the project type, API-ready layout, and Git setup.

The new chat will not remember the full old conversation automatically. The documents are the memory. If a future chat conflicts with the documents, follow the documents or ask for confirmation before changing the plan.

## Suggested first Codex prompt in the new environment

Paste this into the new Codex chat:

```text
Read these files first, in this order:
1. AGENTS.md
2. docs/trading_system_blueprint.tex
3. docs/codex_setup.md
4. docs/deployment_and_multiuser_plan.md
5. docs/project_layout_and_git.md

After reading them, summarize the project back to me before editing files. Treat this as a continuation of the previous planning conversation; the documents are the memory of that conversation.

We are building a zero-paid-data, risk-controlled MT5 trading system.
Current scope: XAUUSD first, then BTCUSD, then ETHUSD. US oil is deferred.
Use Codex App/local Windows as the primary environment.
Create a Python ML/trading-engine project, not Django and not FastAPI first.
Keep the architecture API-ready by separating core logic, services, MT5 gateway, data storage, and a reserved future api layer.
Do not implement live trading yet.
Do not connect to real broker credentials yet.
Do not add paid APIs.
Do not train deep learning or reinforcement learning yet.

First implementation task:
create the initial Python package skeleton with pyproject.toml, src/, tests/, config loading, typed schemas, fake MT5 gateway, broker scorecard module/interface, .env.example, and tests using fake MT5 responses.

Make small commits. Do not require GitHub CLI (`gh`) or `winget`. If GitHub CLI is unavailable, do not block implementation and do not install extra tools automatically; create a local git commit and tell me the commit hash. I will push or create the PR separately if needed.

After implementing, teach me what you did. Include: files changed, why each part exists, exact commands to run, exact commands to test, what successful output looks like, and what I should do next. Do not only say tests passed. Give instructions in a way I can run from VS Code on Windows. If you mention `PYTHONPATH`, explain why it is needed and also show the `.env` lines I should edit directly. Do not call read-only MT5 data collection "demo trading"; demo trading means demo order execution and comes later.
```

## Recommended first implementation tasks

1. Create Python package skeleton and dependency files.
2. Add configuration loading with no secrets committed.
3. Add typed schemas for broker symbol specs, ticks, spreads, broker scorecard rows, and decision logs.
4. Add a broker scorecard collector interface.
5. Add unit tests using fake MT5 responses.
6. Add a local-only example `.env.example` with placeholder variable names.
7. Add documentation for running the scorecard script on a demo account.

## Do not start with

- live trading;
- reinforcement learning;
- paid news APIs;
- high-frequency headline trading;
- multiple instruments trading at once;
- automatic self-retraining while live;
- real account credentials.
