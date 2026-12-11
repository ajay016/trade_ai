# Deployment, Hardware, VPS, and Multi-User Plan

## December 12 · Website first on native Linux

1. Point the public domain at the Linux host. Preserve the domain's mail routing and sender authentication records.
2. Clone the full project into `/opt/tradehum`, use `/opt/tradehum/.venv`, and configure PostgreSQL and the per-service environment files from [the Linux settings example](../deploy/linux/central.env.example). Serve the website over HTTPS and set its canonical public and identity URLs.
3. Configure the website and billing services with the domain mailbox. Check **Connections & delivery → Email connection check**, verify a real signup message and reply, and publish the public address under **Workspace settings → Website pages → Public contact details**.
4. Submit the public site for merchant review with live payments disabled. The physical Phase 3 worker checks, Windows VPS enrollment, broker acceptance, and production payment verification remain separate. DNS configuration, a website release and approval to take payments have independent completion evidence.

## December 3 working plan for the Linux main server and Windows workers

**Status.** [Phase 1](linux_central_phase1.md) runs locally with Linux services and external Windows PostgreSQL. [Phase 2](remote_windows_phase2.md) passed one-PC HTTPS enrollment, native two-leg demo execution, panel receipt verification and cold worker/terminal recovery. The Windows startup task still needs an elevated installation and a signed-out reboot on a host available for maintenance. Phase 3 is the physical LAN test, Phase 4 is native staging and Phase 5 is measured fleet capacity.

[Phase 3 LAN setup and PC2 enrollment](lan_worker_phase3.md). The main host and restricted LAN gateway are running. PC2 is enrolled in the main project. Physical customer placement, automatic installation after waiting, reboot recovery and controlled transfer remain open. The [fleet implementation plan](windows_fleet_fix_register.md#implementation-plan) defines the three Phase 3 acceptance runs and carries the Linux/VPS and measured-load gates forward.

The shared owner installation command downloads the reviewed release through the worker gateway. Promote the tested digest-named ZIP and manifest to native staging and supply that environment's gateway origin and trust configuration. Physical PC2 and VPS acceptance remain separate evidence gates.

### Local PC

1. **Define native Linux services and mirror them in local Docker Compose.** Inventory Windows dependencies in the central services. Specify Linux release, Python and PostgreSQL versions, startup commands, HTTPS, persistent storage and service users. On the development PC use an isolated test database and matching central services in Linux containers. Keep MT5 and its worker native on Windows. Verify central startup, migrations, persistence after restart and the payment and signal-processing regressions.
2. **Connect a remote Windows worker.** Implement a reachable authenticated TLS gateway, one-time host enrollment, host-specific credentials and an installer that starts the worker after boot. Deliver each account’s MT5 credentials only to its assigned worker, with rotation and revocation. First exercise the full path on one physical PC. Verify a demo instruction, both trade legs and broker evidence in the panel.
3. **Prove assignment, recovery and migration on the LAN.** Add the second Windows PC behind the same public IP. Verify host-specific reservations, demo account isolation and recovery after disconnect and reboot. Move one demo account with an open position and a pending order. Fence the old worker, transfer its execution journal and reconcile broker state before the replacement accepts signals. Check for missed protection, duplicate orders or two active workers for the same account.

### Live server

**LAN-to-VPS acceptance criterion for steps 2–4.** Record the Linux application release and Windows installer version tested on the LAN. Deploy that same application release natively on staging Linux and use the identical Windows installer on a fresh VPS. Each worker initiates an authenticated HTTPS connection to the configured gateway and enrolls with its own identity. Supply addresses, certificate trust, enrollment credentials and slot limits through deployment configuration. The LAN test must exercise the same enrollment, certificate validation, account assignment and execution paths used on the VPS. Verify a demo signal, broker acknowledgement, disconnect and reboot recovery on staging without editing source code. If a code fix is required, retest the corrected release in both environments.

4. **Stage the native Linux main server and a Windows VPS** under platform 8.7c–f. Keep one website and database. Deploy native Linux services and verify boot, HTTPS, private worker connectivity, monitoring, backup and restore. Exercise repeatable Windows installation, update and rollback. A healthy demo round trip and reboot recovery qualify a new machine for capacity testing.
5. **Measure capacity and expand the fleet** under platform 8.6g and 8.8d–e. Test simultaneous signals at the intended number of active accounts, measuring the slowest account and both order legs against the entry deadline. Set each host’s slot limit from the results. Verify low-capacity alerts, paid shortfalls and automatic reservation allocation after expansion. Forecast demand from paid account allowances plus owner accounts, including the 50-customer case. Evaluate queue changes only if timing evidence identifies a bottleneck.

### Payment + email

Keep checkout available for every package size when hosting fills. Exercise production-configured receipt verification, hosting notices and delivery to owner email, extra recipients and Telegram as separate acceptance checks. Current billing terms start on the applicable settlement or renewal schedule. Any credit or extension for waiting time remains a business decision. Provider purchase automation and a new queue technology remain optional.

See the [fleet discussion record](product_secure_enrollment.md#december-3-discussion-points-for-the-later-deployment-plan) for the tested boundaries and open decisions.

### Earlier rollout items carried forward

| Platform phase | Open acceptance work |
|---|---|
| 8.3 / 8.6 / 8.8c | From two stopped, partner-affiliated customer MT5 accounts with broker automation permission, verify that one confirmed manual payment starts exactly one listener per account. Confirm both heartbeats and panel states. |
| 8.7c–f / 8.8d–e | Deploy the domain, HTTPS, restricted service identities and always-on services including the billing scheduler. Verify operation after logout, restart and downtime, security, monitoring and alerts, actual backup restoration, and representative pilot load. Fleet steps 4–5 include this work. |
| 8.4b–d/g / 8.8b | Verify the live merchant configuration and permitted USDT networks, signed callback and independent positive receipt against its invoice, customer and owner results, the authorized payment/refund acceptance, and delivery of verification and billing email from the production domain. Whop/cards remain deferred. |

The [November 30 signed-in sandbox walkthrough](current_project_handoff.md#signed-in-customer-checkout-through-https-ngrok--november-30) verified the customer return through ngrok, a zero-funded provider result and a separate authorized simulated settlement. See the [original rollout checklist](product_nowpayments_billing_20261114.md) for the remaining funded and two-account checks.

## Bounded P2 delivery sequence — 21 September 2026

See [p2_delivery_roadmap.md](p2_delivery_roadmap.md), Phases7–9. Single-account
hosted demo may proceed after operational acceptance without waiting for ML.
Validate Linux application/MT5 worker feasibility, then a two-demo-account isolated
pilot with private accounting, then an explicit real-money release decision.
No infrastructure purchase, credential transfer or deployment occurred in this
planning update. Existing account consent, pricing and isolation requirements remain.

## Linux hosting preference — 18 September 2026

Owner intends Linux server hosting for eventual live deployment. Keep collection,
parsing/storage/reporting separated from the MT5 execution worker. Official
MetaTrader5 Python wheels currently target Windows; MetaQuotes documents MT5 on
Linux through Wine. Initial recommendation: Linux application with an isolated
Windows MT5 worker. All-Linux Wine remains an alternative requiring actual Python
bridge, reconnect, restart and demo-order validation; current code is not claimed
Linux-verified. No purchase/deployment or additional gate for local demo now.
Sources: https://pypi.org/project/MetaTrader5/ and
https://www.metatrader5.com/en/terminal/help/start_advanced/install_linux .
Owner approved current single-account demo settings; this does not approve
multi-account access, live money or billing. See p2_demo_controller.md.

## P2 owner reporting and future multi-account requirement - 18 September 2026

Owner clarification: the immediate execution milestone remains ONE Exness demo
account on the owner's PC. The intended later product distributes a shared P2
signal to multiple opted-in users' MT5 accounts automatically and gives each user
a private view of their own profit/loss, broker charges and the owner's service
charge. This is a future product requirement, not approval to trade real money
or access any additional account now. No extra implementation gate is added to
finishing the owner's single-account demo.

Preserve these boundaries when adding native execution:
- Separate provider signal identity from per-account execution identity. Each
  decision/intent/fill/reconciliation/charge record must belong to an internal user
  and account ID; never use public MT5 login numbers as application IDs.
- Share signal collection/parsing, then validate fresh quotes, size, margin, risk,
  exposure, symbol mapping and consent independently for every account. Some
  accounts may reject a signal that others accept; fills and returns may differ.
- Isolate each terminal/account worker, secrets, persistent state, lock, loss budget,
  approval and emergency stop. Do not switch a single running terminal between
  client logins. Failure or restart of one account must not resend others' trades.
- Account access control must protect reports, exports and server queries. A UI
  account selector alone is not isolation. Local owner HTML is not a multi-user
  portal. Hosted authentication, infrastructure and multiple-demo-account tests
  come before controlled multi-account real execution under separate approval.
- Keep the broker ledger separate from service billing. Show realized gross P&L,
  floating P&L separately, commission, broker fees, swap/financing, service charge
  and net result after costs. Preserve source signs and explain cost conventions;
  deposits/withdrawals are not trading profit. Charges need immutable source IDs
  and idempotent reconciliation to avoid double counting.
- Service pricing is NOT chosen: flat subscription versus performance fee, fee
  basis, billing period, loss carry-forward/high-water mark if relevant, refund
  rules and payment mechanism are later decisions. Do not charge, deduct funds or
  calculate an invented owner fee now. Broker charges and owner charges remain
  separate, and each user's accepted pricing version must be recorded.

Immediate report page implemented: local saved HTML for one owner account, no
server/login/billing and no trading controls. Actual profit/commission is shown as
unavailable rather than invented zeros. See [p2_account_report.md](p2_account_report.md).
This notice refines the older progression below: multi-account operation is an
explicit later objective, with isolated execution/reporting designed into the
single-account adapter; it is not automatically enabled by completing demo.

## P2 collection hosting clarification (6 September 2026)

The P2 Telegram subsystem starts in this same local Windows repository.
Update 7 September: the local recorder is implemented and offline-tested;
owner authentication and real-channel smoke remain pending. See `p2_plan.md`,
`p2_handoff.md` and `p2_recorder.md`. It runs only while its foreground Python
command is active; no service, scheduler, VPS or remote monitoring was started.
The owner agreed that future read-only collection/shadow hosting may be considered
once the local workflow and recovery work, before demo execution. The older VPS
criteria below describe the broader trading deployment, not a requirement that a
Telegram recorder earn money before it can run continuously. No server purchase,
deployment, demo orders, remote credentials or monitoring automation is authorized
by this scaffold. Later report export/synchronization will support local review;
the deployed program, not an inactive chat, performs continuous processing.

## Current local hardware

Current machine:

- CPU: Intel Core i5-9600K
- RAM: 16 GB
- GPU: NVIDIA RTX 2060

This is enough for the initial project phases:

- Python development;
- MT5 demo terminal;
- broker scorecard collection;
- XAUUSD tick/spread recorder;
- BTCUSD/ETHUSD recorder later;
- baseline tabular models;
- small neural-network experiments;
- local backtesting on moderate datasets.

The RTX 2060 is not required for the first phases. The project will still train models, but the first models are CPU-friendly machine-learning baselines such as logistic regression, tree/boosted-tree models, cost models, and survival/time-to-exit models. Deep learning means GPU-heavier models such as LSTM/Transformer/RL experiments. Those are added only after the simpler trained models prove that the data contains a real edge.

## Recommended local upgrade priority

No immediate hardware upgrade is required. If money is spent later, prioritize:

1. RAM upgrade to 32 GB.
2. NVMe SSD space for data/logs.
3. Reliable internet and UPS/power stability.
4. GPU upgrade only if later LSTM/Transformer/RL experiments outperform the simpler CPU-trained models after costs.

## Model training does not require deep learning first

The project absolutely includes model training. The point is that "training a model" and "deep learning" are not the same thing.

Version one should train simpler models first because they are faster, easier to debug, and harder to fool with overfitting:

- regularized logistic regression for direction/no-trade baselines;
- random forest or gradient-boosted trees for structured features;
- quantile/regression models for expected move and adverse excursion;
- survival/time-to-event models for estimated holding time;
- spread/slippage/cost models for execution filtering.

These models train mostly on CPU and can run on the current machine. Deep learning models such as LSTM, Transformer, and reinforcement learning are later candidates, not the starting requirement. They should be promoted only if they beat the simpler trained models in walk-forward tests after spread, slippage, commissions, and broker constraints.

In practical terms, "outperform after costs" means the deep-learning model must make better simulated trading decisions after subtracting realistic trading costs. A model is not better just because it predicts direction slightly more often. It must improve net profit, drawdown, calibration, risk-adjusted return, and trade quality after the simulator includes bid/ask spread, commission, slippage, rejected orders, stop/freeze rules, and latency. If a Transformer looks accurate on candle closes but loses money after spread and slippage, it does not justify a GPU upgrade.

The GPU upgrade decision should therefore be evidence-based:

1. Train CPU baselines.
2. Train LSTM/Transformer/RL experiments only after enough clean data exists.
3. Compare both in the same walk-forward simulator.
4. Include all broker costs and execution limits.
5. Upgrade GPU only if the deep-learning approach wins by a meaningful margin and the improvement is stable out of sample.

## Initial runtime architecture

For the first phases, run everything locally:

```text
Windows PC
  ├── MT5 terminal on demo account
  ├── Python broker recorder
  ├── PostgreSQL or local Parquet/DuckDB storage
  ├── broker scorecard scripts
  ├── simulator and baseline models
  └── tests
```

Do not move to a VPS until the recorder, scorecard, simulator, shadow mode, and MT5 demo gates are working locally.

## VPS migration trigger

Move to a VPS only after there is evidence that the system is worth running continuously:

- recorder is stable locally;
- broker scorecard identifies the selected broker/account type;
- shadow mode produces stable decision logs;
- MT5 demo execution works without duplicate/unprotected positions;
- the system has positive demo/shadow evidence after costs;
- operational alerts and restart recovery exist.

## VPS type

Use a Windows VPS, not a Linux VPS, for the MT5 execution node.

Recommended starting VPS for one MT5 terminal and one Python service:

- Windows Server 2022 or 2025;
- 2 to 4 vCPU;
- 4 to 8 GB RAM;
- 60 to 100 GB SSD/NVMe;
- stable network and low latency to broker server;
- ability to run MT5 terminal continuously;
- remote desktop access;
- automated restart after reboot.

If running multiple MT5 terminals or multiple users later, scale to:

- 4 to 8 vCPU;
- 16 GB RAM or more;
- larger SSD/NVMe;
- separate database/server components;
- stronger monitoring and backups.

## Server architecture for later

Do not start with a public API marketplace. Start with a single-user local system first.

Later architecture:

```text
Signal engine
  ├── produces approved trade signals
  ├── stores decision records
  └── never exposes raw model internals directly

Risk engine per account
  ├── checks account balance/equity/free margin
  ├── computes lot size per user
  ├── blocks trades that exceed each user's risk settings
  └── logs every approval/rejection

Execution adapter per account/broker
  ├── submits orders to that user's broker account
  ├── verifies fills/stops
  └── reconciles positions

API layer later
  ├── exposes read-only signals first
  ├── then optional copy-trading integration
  └── requires legal/compliance review before monetization
```

## Should everything be API-based?

Not at first.

Version one should be internal modules, not a public API business. Build clean internal interfaces so an API can be added later.

Recommended progression:

1. Local single-user recorder and simulator.
2. Single-user shadow mode.
3. Single-user MT5 demo execution.
4. Optional small live pilot for owner only.
5. Internal signal API for the owner's tools only.
6. Read-only signal dashboard/API for trusted testers.
7. Multi-account copy trading only after legal/compliance review.

## Multi-user and copy-trading warning

Placing the same trade for other people, taking a share of profits, selling signals, or controlling client accounts can trigger legal, broker, and regulatory obligations. This must not be implemented casually.

Before offering this to others:

- consult a qualified lawyer in the target jurisdictions;
- check whether investment adviser, commodity trading advisor, introducing broker, copy-trading, money-manager, or signal-provider rules apply;
- check broker terms for copy trading, MAM/PAMM, APIs, account management, and profit sharing;
- create user agreements and risk disclosures;
- implement per-user risk limits, consent, audit logs, and emergency stop controls;
- never pool client funds without proper legal structure and registration.

## Multi-user technical rule

If multi-user trading is added later, never blindly copy the owner's lot size to all users.

Each user must have independent risk sizing based on:

- account balance;
- equity;
- free margin;
- broker symbol contract specs;
- risk percentage;
- maximum daily loss;
- current exposure;
- broker stop/freeze levels;
- user-specific opt-in settings.

The signal can be shared. The lot size and final approval must be per-user.

## Recommended decision

For now:

```text
Run locally on the current PC.
Do not buy a VPS yet.
Do not build a public API yet.
Do not implement multi-user copy trading yet.
Build the single-user data recorder, broker scorecard, simulator, and demo pipeline first.
```
