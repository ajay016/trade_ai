# Project Type, File Placement, and Git Setup

## What type of project is this?

This is first a Python ML/trading-engine project, not a Django project and not a public API project.

Initial project type:

```text
Python package + ML/data pipeline + MT5 integration + tests
```

FastAPI may be added later for internal APIs, dashboards, or multi-user services, but it is not the first framework. Django is not recommended for the first phase because the first phase is not a content/admin web application.

This does not mean the project ignores future APIs. The code should be API-ready from the beginning by keeping business logic separate from interfaces. The trading engine, broker scorecard, risk rules, schemas, and data services should live in plain Python modules under `src/trading_app/`. Later, FastAPI can import those modules and expose selected functions as HTTP endpoints without rewriting the engine.

## First-phase project shape

The initial implementation should look like this:

```text
trade_ai/
├── AGENTS.md
├── README.md
├── pyproject.toml
├── .gitignore
├── .env.example
├── docs/
│   ├── trading_system_blueprint.tex
│   ├── codex_setup.md
│   ├── deployment_and_multiuser_plan.md
│   └── project_layout_and_git.md
├── src/
│   └── trading_app/
│       ├── __init__.py
│       ├── config.py
│       ├── schemas.py
│       ├── mt5_gateway/
│       │   ├── __init__.py
│       │   ├── interface.py
│       │   └── fake.py
│       ├── broker_scorecard/
│       │   ├── __init__.py
│       │   ├── models.py
│       │   ├── collector.py
│       │   └── report.py
│       └── data_storage/
│           ├── __init__.py
│           └── paths.py
└── tests/
    ├── test_config.py
    ├── test_schemas.py
    └── test_broker_scorecard.py
```

## Bootstrap rule: what you do manually before Codex starts

You do not need to manually create the full `src/` and `tests/` project structure. Codex should create that during the first implementation task.

Your manual job is only to create the repository folder and place the guidance files in the correct locations so Codex can read them. Do not dump every file randomly into the root. Put root files in the root and documentation files under `docs/`.

Minimum manual folder before Codex starts:

```text
trade_ai/
├── AGENTS.md
├── README.md
└── docs/
    ├── trading_system_blueprint.tex
    ├── codex_setup.md
    ├── deployment_and_multiuser_plan.md
    └── project_layout_and_git.md
```

After that, open `trade_ai/` in Codex App and ask Codex to create the Python project skeleton. Codex should then add `pyproject.toml`, `.gitignore`, `.env.example`, `src/`, and `tests/`.

## Where to keep the 5 documentation/instruction files

Keep them in the root of the Git repository like this:

```text
trade_ai/
├── AGENTS.md
├── README.md
└── docs/
    ├── trading_system_blueprint.tex
    ├── codex_setup.md
    ├── deployment_and_multiuser_plan.md
    └── project_layout_and_git.md
```

The original 5 files are:

1. `AGENTS.md`
2. `README.md`
3. `docs/trading_system_blueprint.tex`
4. `docs/codex_setup.md`
5. `docs/deployment_and_multiuser_plan.md`

This file, `docs/project_layout_and_git.md`, is an additional setup guide.

## Git setup from an existing folder

If the project folder already exists on your computer:

```powershell
cd "E:\Work and Projects\NSU\freelancing_projects\trading_app\trade_ai"
git init
git add AGENTS.md README.md docs\
git commit -m "Add trading system blueprint and project guidance"
git branch -M main
git remote add origin https://github.com/ajay016/trade_ai.git
git push -u origin main
```

If the remote already has commits, use `git pull --rebase origin main` before pushing.

## Git setup by cloning first

Recommended because the GitHub repository `ajay016/trade_ai` already exists and already has `.gitignore` and `README.md` on `main`. Clone first, then copy the project guidance files into the cloned folder.


```powershell
cd "E:\Work and Projects\NSU\freelancing_projects\trading_app"
git clone https://github.com/ajay016/trade_ai.git
cd trade_ai
```

Then copy the files into the cloned folder and commit:

```powershell
git status
git add AGENTS.md README.md docs\
git commit -m "Add trading system blueprint and project guidance"
git push
```

## What not to commit

Do not commit:

- MT5 passwords;
- broker account numbers;
- API keys;
- `.env` with real values;
- raw tick datasets;
- logs;
- model artifacts;
- database files;
- MT5 terminal installation files.

Commit `.env.example`, not `.env`.

## First Codex implementation choice

Ask Codex to create a Python package project using `pyproject.toml`, `src/`, and `tests/`.

Do not ask for Django.
Do not ask for FastAPI yet.
Do not ask for live trading yet.

FastAPI can be added later after the single-user engine works and an internal API is actually needed.

## How to avoid a messy FastAPI migration later

The project should keep an API-ready architecture without starting as a web app. The rule is:

```text
Core trading logic must not depend on FastAPI, Django, Streamlit, or any web framework.
```

Use this separation:

```text
src/trading_app/
├── core/              # pure trading/domain logic
├── schemas.py         # shared typed data models
├── mt5_gateway/       # broker terminal adapter
├── broker_scorecard/  # broker measurement logic
├── data_storage/      # storage/repository code
├── services/          # use-case orchestration
└── api/               # empty/reserved now; FastAPI can be added later
```

When FastAPI is needed later, it should be a thin wrapper:

```text
HTTP request -> FastAPI route -> service function -> core engine -> response
```

Do not put trading decisions directly inside web routes. Do not make the ML model depend on FastAPI. Do not make MT5 execution depend on Django models. This keeps migration clean.

Recommended future API stages:

1. No API: local scripts and tests.
2. Internal FastAPI: read-only health, scorecard, and signal inspection endpoints.
3. Internal authenticated API: owner-only controls and dashboards.
4. Multi-user API: only after legal/compliance review, per-user risk engine, audit logs, and broker/account separation.

Django should only be reconsidered if the project later needs a large admin/business platform with user management, billing, content/admin screens, and database-backed workflows. Even then, Django should call the same core services instead of replacing the trading engine.
