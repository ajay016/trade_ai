# Local P2 owner report page

Latest 18 September update: native demo adapter and persistent broker
reconciliation are implemented but disarmed; no submission CLI or actual sends.
Owner keeps $100 and two .01-lot trades. New read-only account inspection/report
fields, tests and remaining controller/approval work: [p2_native_demo.md](p2_native_demo.md).
Older slice descriptions below are retained as historical implementation evidence.

The owner asked to see reports on a page now and preserve room for later
multi-user execution/reporting. The current page is a private local HTML file:
`data/p2/reports/account/index.html`. Open it in a browser; no web server is needed.

It shows the latest saved shadow session, checks/counts/rejection reasons, the
unapproved demo settings and clearly labeled placeholders for actual profit,
commission, broker fees, swap, service charge and net results. Unknown charges
are not displayed as zero. It does not import arbitrary account history, show
historical simulated profit as account earnings, approve settings or place orders.

It is a snapshot. Rebuild it and reload the browser after a session; merely
refreshing the browser does not reread JSON. It makes no network requests and has
no external scripts, analytics, credentials, account login IDs or raw messages.
The saved shadow heartbeat is shown with its timestamp, not presented as proof
that a collector is currently alive. Never publish this local report as a customer
portal: future users require actual server-side account isolation/authentication.

From the repository folder in VS Code, use the existing venv interpreter:

```powershell
.\venv\Scripts\Activate.ps1
# ALREADY run. Repeat after a session to refresh the snapshot.
python -m trading_app.services.p2_account_report
# Open the generated page in your default browser.
Start-Process ".\data\p2\reports\account\index.html"
# ALREADY passed: four focused offline tests.
python -m unittest discover -s tests -p "test_p2_account_report.py" -q
```

Success: `P2_ACCOUNT_REPORT_READY` and the page path. Missing reports produce
"Not available" fields; malformed/oversized saved reports fail without exposing
their content. Regeneration is safe beside the collector because its JSON reports
are atomically replaced; the page is not a transactional account ledger and it
does not certify that proposal and status snapshots represent the same run.

Implementation: `services/p2_account_report.py` validates/bounds saved objects,
escapes display fields, excludes unneeded/private fields and atomically publishes
HTML with a writer lock. Tests cover missing results, malicious display strings,
private fields, repeat builds and invalid JSON shape. Four tests passed; actual
saved reports were used to build the page and its expected sections were inspected.
The app browser open request was queued; no claim is made of a screenshot review.
No full trading suite was rerun for this isolated presentation change.

No .env changes, connections, trades or fee collections occurred. The next trading
implementation remains native demo submission/reconciliation/loss accounting, with
fresh-signal rehearsal and exact-settings approval before activation. Future
multi-account and billing requirements are in deployment_and_multiuser_plan.md.
