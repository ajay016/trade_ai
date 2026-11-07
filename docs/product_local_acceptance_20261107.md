# Local acceptance — November 7, 2026

## Outcome

Fresh automated terminal setup and flat-account worker recovery passed on both
demo brokers. The order-enabled test was attempted, but both brokers returned
gold quotes about fourteen hours old. No order instruction was published and no
orders were sent. This is a market-data blocker, not a missing permission from
the owner. The original Telegram controller remained stopped.

The acceptance database was separate from the operational product. New owner
and customer identities used protected copies of the existing credentials; each
account received a new terminal from `E:\Software\MetaTrader5 Apps\MT5 Base`.
Before login, both executables matched the base hash and neither profile had an
inherited login database. The two test policies' complete `settings` objects
were compared with the originals and matched exactly. ML was not changed.

## Actual broker and worker evidence

| Check | Exness owner | IC Markets customer |
|---|---|---|
| Fresh terminal, real demo login | Passed | Passed |
| Permission setup and flat-account reconciliation | Passed | Passed |
| Account worker obtained its own active lease | Passed | Passed |
| Interrupt only this worker; recover without interrupting its peer | Passed; new lease epoch 2 | Passed; new lease epoch 2 |
| Customer Disable then Activate through the shared panel service | Peer stayed running | Passed |
| New-order preflight | STALE_QUOTE | STALE_QUOTE |
| Final positions / pending orders | 0 / 0 | 0 / 0 |
| Orders sent | 0 | 0 |

Private evidence: `data/product_platform/acceptance/acceptance_demo_20261107_120628_95064a/result.json`.
The test closes only its own fresh terminal after verifying flatness. Unknown or
remaining exposure leaves the terminal available and records a warning. It does
not delete the original accounts, clear their ledgers, restart the ordinary
controller, or modify their approvals/risk rules.

## Bug found by the expanded sequence test

Previously, an exception from MT5's management send could halt an account even
when the requested SL/TP change or close had already taken effect. The intent
was durable, but the exception path skipped the immediate broker-state check.

The send path now performs the same bounded, read-only confirmation after a lost
reply. It continues only if the exact position change or close history proves
completion. It records `response_missing` and does not resend. If broker evidence
cannot establish the result, `P2_MANAGEMENT_UNCONFIRMED` still blocks that account;
the change does not remove this distinction or change entry/risk policy.

The new matrix covers BUY and SELL, OPEN, EXTRA, restart and duplicate replay,
later details, rejected/lost/stale SL updates, correct versus wrong reply targets,
TP1/TP2 closes, parent preservation and another signal afterward. Eight sequence
variants pass. Separate regressions prove an unconfirmed send is never resent.

The owner dispatch timing page also now excludes malformed historical timestamps
instead of crashing or showing them as zero latency.

## Local PC

Final verification:

- 620 product tests passed (600.485 seconds), including Chromium admin/customer
  journeys and responsive desktop/tablet/mobile checks.
- 130 account-worker/native-adapter/controller tests passed (92.143 seconds).
  This includes the 16-test controller suite and its eight-case new matrix.
- 107 management tests passed (64.724 seconds), including confirmed lost replies,
  unconfirmed no-resend, precision, retries and stale/expired updates.
- Seven read-only preflight tests passed. Django checks passed and there are no
  missing migrations. The 27-test focused product run is included in the full suite.

Logs are private under `data/product_platform/acceptance/`: `local-full-20261107.log`,
`account-regression-20261107.log`, `management-regression-20261107.log` and
`fresh-base-lifecycle-20261107.log`. Final operational inspection found zero desired
running account controls and no MT5 terminal process. No migration or environment
change was needed; IC Markets and the commented Exness example are preserved.

| Phase | Completed in this continuation | Still required |
|---|---|---|
| 8.4f / 8.6c.3b | Fresh shared-base setup used for actual worker acceptance; owner exemption and customer entitlement retained | Additional broker/build compatibility remains conditional on verification |
| 8.6e–f | Both workers recovered after an actual process interruption while flat; customer Disable/Activate kept owner running; lost management reply fix and regressions | Recovery with positions open, real broker outages/uncertain results and Close all with exposure on the fresh installations |
| 8.6c.3c / 8.8c | Two real demo connections/workers; full controller sequence matrix with simulated broker effects | Fresh-installation fills and management acceptance during fresh executable quotes |
| 8.6g | Monitoring handles malformed historical timestamps; existing bounded resource and dispatch measurements retained | Sustained loaded-terminal benchmark and verified safe host capacity |
| 8.5e | Per-account decisions/reasons remain implemented | Historical unattributed deals need account-bound signal evidence; do not infer it |
| 2.1–2.2 | Existing nine dates remain recorded | Tenth trading date and unresolved-outcome review; no trading day was added by these tests |

Real login verification is implemented. Real-money execution is still gated and
must not be described as released by these demo or simulated results.

## Live server

8.6g / 8.7–8.8 still require a Windows host, service identity, reboot/logoff,
deployment TLS, monitoring, backups/recovery and measured capacity. Local results
do not complete server acceptance.

## Payment + email

8.1 / 8.3 / 8.4 production delivery, renewals, Whop and crypto settlement remain
dependent on domain/hosting/provider setup. No email or payment was sent here.

## Next step and commands

Next is the existing 8.6c.3c / 8.6e–f order-enabled demo acceptance window when
both brokers provide fresh gold quotes. It is already authorized as an isolated
test; restarting the regular Telegram controller is a separate operation.

Open the product and use account controls as described in
[start and operating guide](product_project_start_commands.md). The guide also
contains the exact isolated acceptance and regression commands. An exit code of
2 from the fresh-base order test means the order sequence was blocked; inspect
the saved per-broker preflight before treating it as a passed trading test.
