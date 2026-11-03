# Per-allocation submission recovery — Phase 8.6c.3b foundation

This is a persistent rehearsal contract for the future account broker adapter.
It does not send orders or change risk settings. Real execution is explicitly
rejected by this path. A simulated confirmation is not broker fill evidence.

## Implemented and tested locally

- A request belongs to one product account, interpreted source message and
  TP1/TP2 allocation. Close/modify/cancel requests require an explicit ticket.
- Duplicate request IDs cannot change the payload. A new UUID also cannot
  duplicate the same source/allocation/action/ticket effect. Concurrent workers
  produce one intent and one active submission attempt.
- Definitive **no-send** results can retry up to three attempts within the
  original deadline. An expired unsent update does not block the next request.
- **Unknown** results are never blindly resent. A lost worker leaves uncertainty
  recorded. Reconciliation needs matching account, request digest and attempt.
- An old worker/attempt cannot acknowledge its successor's request. An unresolved
  account does not halt a different account.
- State changes retain a transition history. The owner screen and CLI are
  read-only; there is no manual 'pretend confirmed' button.

All outcomes in these tests are injected fixtures. The actual MT5 adapter must
still perform fresh account/terminal checks, risk and subscription checks, match
fills/tickets and provide real broker evidence. This module alone neither proves
those checks nor makes multi-customer trading ready. Rehearsal records do not
feed customer profit/loss reports.

## Open and inspect

Start the Django website using the existing command. Sign in as owner, open
**Controllers → Message delivery rehearsal → account Submission recovery records**.

```powershell
.\web\.venv\Scripts\python.exe web/manage.py runserver 127.0.0.1:8000
.\web\.venv\Scripts\python.exe web/manage.py product_order_intents status --owner platformowner --account ACCOUNT_UUID
```

`orders_enabled: false` is expected. An empty list means no rehearsal records
exist for that account; it is not a statement about MT5 positions. The tests
create their records in disposable PostgreSQL, not the product database.
Ctrl+C stops only the web server; repeat runserver to start it again.

## Test

```powershell
.\web\.venv\Scripts\python.exe web/scripts/test_product.py operations.test_order_intents portal.test_browser.TemplateBrowserTests.test_submission_recovery_record_navigation
```

This verifies both allocations, consecutive signals, close/modify requests,
safe no-send retry, expired unsent updates, wrong account/request evidence,
unknown acknowledgement, worker crash, concurrent registration/dispatch,
new-UUID duplicate effects, bounded retries and owner browser navigation at
phone/tablet/desktop widths. There is no MT5/network broker call in this path.

The next implementation remains the real account-specific execution adapter
within **8.6c.3b**, including account-bound policy/approval and actual-send **8.4f**.
**8.6c.3c / 8.8c** real multi-account demo acceptance follows that adapter.
See the three-category remaining-work list in product_account_interpretation.md.

## Recorded result — November 3, 2026

390 full product tests passed in 276.101 seconds. After final duplicate-effect
and partial-pair hardening, 21 focused interpreter/intent/browser tests passed
in 12.848 seconds. Counts overlap; do not sum them as unique tests. The final
partial-pair case confirms TP1 stays confirmed while uncertain TP2 is retained
without resubmitting either allocation. A 59-table backup and disposable restore
passed before additive migration0009. No actual account rehearsal records were
seeded, and no orders, risk changes, controller restart or ML work occurred.
