# Conditional sizing check — November 12, 2026

Existing phases: **8.4f / 8.6c / 8.8c**. This is verification and deployment of the requested account option, not another phase.

## Observed account and deployment result

The newly activated customer Exness demo account has the conditional double/triple option enabled, no custom lot overrides, and broker-confirmed balance/equity of **USD 2,220**. Read-only broker observation found no open positions and no fully closed positions, hence no qualifying loss. Its current sizing preview is **0.08 lot per allocation** even for a double/triple instruction.

Found a deployment gap: the shared gateway had started before this feature was implemented. An authenticated renewal of the existing account lease returned no `channel_lot_increases` field; the new worker correctly defaulted the missing field to off. Merely saving the checkbox did not load the gateway code.

Verified all four demo accounts were flat, then reloaded the gateway through the managed host's existing recovery. This briefly interrupted signal handling and recovered all four already-activated workers. A second authenticated lease returned `channel_lot_increases: true` for the new account. At **13:38:21 UTC / 19:38:21 Dhaka**, all four had live leases, fresh RUNNING heartbeats, no runtime errors, zero positions/pending orders, unchanged activation intentions, unchanged risk-policy hashes and unchanged lot settings. The Telegram publisher was alive. The new account has not received its first eligible signal; its controller remains in the existing first-signal inline-validation state, not a recorded execution failure.

## Tests and limits

- 19 channel-sizing regression tests passed: OPEN/EXTRA, later details, targeted closes, pending fills, lost replies and duplicate suppression, account isolation, explicit/negated instructions, fresh evidence, broker volume/margin limits and frozen pair sizing.
- 19 account-runtime tests passed, including lease propagation/default-off, recovery, lost acknowledgements, scope/epoch validation and preserved open allocations.
- 15 isolated PostgreSQL product tests passed for account lot settings and credential/lease integration. These ran on port 55438, not the operational database.
- 12 additional calculation assertions at exactly USD 2,220 passed. Simulated evidence covered no loss, 4.999-unit adverse movement, 5-unit adverse movement, and an SL loss among the last three closed positions, each with normal/double/triple requests.

| At USD 2,220 | Each allocation | Two allocations total |
|---|---:|---:|
| Normal instruction, or no qualifying loss | 0.08 | 0.16 |
| Explicit DOUBLE with qualifying loss | 0.16 | 0.32 |
| Explicit TRIPLE with qualifying loss | 0.24 | 0.48 |

All existing admission checks still apply. Equity must be strictly greater than USD 2,200 for a qualifying TRIPLE to use 3x; at USD 2,200 it uses 2x. The account checkbox alone does not authorize increased lots.

**No synthetic Telegram instruction or test order was sent to a broker in this run.** Simulated fills and the calculation matrix are not actual multiplied-order broker acceptance. A real 2x/3x fill, its broker execution price, and its subsequent lifecycle remain unverified for this new account. No losses were manufactured to create qualifying evidence.

The initial sandbox run of sizing tests failed on temporary-directory permissions; the same suite passed with appropriate local execution permissions. No sizing defect was reproduced. One post-reload diagnostic initially used the workspace root rather than the account subfolder; that diagnostic was corrected and rerun. Neither diagnostic failure sent an order.

## Repeat checks

From the project directory in PowerShell:

```powershell
.\venv\Scripts\python.exe -m unittest discover -s tests -p test_p2_channel_sizing.py -v
.\venv\Scripts\python.exe -m unittest discover -s tests -p test_p2_account_runtime.py -v
.\web\.venv\Scripts\python.exe web/scripts/test_product.py operations.test_credential_rollover trading.test_account_lifecycle
.\web\.venv\Scripts\python.exe web/scripts/check_channel_sizing_evidence.py --account ACCOUNT_UUID
```

The final command reads the demo account and previews sizing; it cannot send orders. It now reports actual balance/equity and uses that account's custom lot overrides. Normal navigation: **Accounts → account → Lot rules** for the checkbox; **Signal history** for actual entry decisions and volumes. No new environment variables, migration or risk changes were required.

## Remaining work by category

- **Local PC — 8.8c:** actual multiplied-order acceptance on the new demo account remains. **8.4f / 8.6c:** setting and runtime implementation are built and now loaded; no new feature implementation was identified by these tests. Earlier historical-proof and representative-fleet verification limits remain as documented in the main plan.
- **Live server:** existing 8.7c–f / 8.8d–e deployment acceptance remains separate.
- **Payment + email:** existing Whop/crypto production integration remains dependent on hosting/domain; this test made no payment/email changes.

ML was untouched. Private pre/post broker and policy comparisons remain in ignored `data/product_platform/channel_sizing_before_20261112.json` and `channel_sizing_after_20261112.json`; credentials are not in this report.
