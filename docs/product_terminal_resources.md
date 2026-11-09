November 10 / existing Phase 8.6g: **Operations -> Local resource measurements -> Start observation** now records bounded CPU/RAM windows with progress, coverage, gaps and stop controls, without trading actions. [Panel steps, equivalent commands and test results](product_resource_observation_20261110.md). No new environment variables.

# Local terminal resources — Phase 8.6g measurement component

Implemented November4: owner-only resource screen and matching CLI, bounded
Windows OS probe, durable/idempotent samples and phone/tablet/desktop navigation.
No MT5 connection, login, order send, terminal start, restart or capacity change.

## Run

From the repository folder in VS Code PowerShell:

```powershell
Set-Location "E:\Work and Projects\NSU\freelancing_projects\trading_app\trade_ai"
.\web\.venv\Scripts\python.exe web/manage.py runserver 127.0.0.1:8000
```

Open http://localhost:8000/controllers/resources/ as the owner, or choose
**Controllers → Measure local MT5 resources → Measure local terminals**.
The sample is taken on the computer running Django, not on the browser's computer.

Equivalent commands (same owner authorization and durable result):

```powershell
$requestId = [guid]::NewGuid().ToString()
.\web\.venv\Scripts\python.exe web/manage.py product_terminal_resources sample --owner platformowner --request-id $requestId
.\web\.venv\Scripts\python.exe web/manage.py product_terminal_resources status --owner platformowner
```

The first command saves a short sample; the second shows the latest20. Reusing a
request UUID returns the same saved sample. Only one sample runs at a time for
this database. No scheduled task is installed. The PowerShell probe window is hidden.

## Meaning and limits

`RESOURCE_SAMPLE_RECORDED` means a resource observation was saved. The report
shows terminal count, logical processors, available/total RAM, working/private
memory, handles and each stable process's share of whole-machine CPU. Process
restart/PID reuse or a decreasing CPU counter yields **not measured**, never a
misleading zero. Registered terminal paths are matched privately; executable
paths and broker credentials are not saved in the report.

A registered path match does **not** verify the logged-in broker identity. A
short sample cannot establish account capacity, signal-to-order latency, margin
availability, Windows service behavior or overnight stability. No capacity or
risk setting is automatically changed. Real busy-market multi-account tests
are still required before choosing customer limits per node.

Actual local sample at17:09:50 UTC on November4: **0 MT5 terminal processes**,6
logical processors,34,272,694,272 bytes total physical memory and17,958,498,304
available. Sample interval2.503seconds; zero orders/no broker connection. The
database stores the exact recorded_at, including fractional seconds.
No terminal was opened to bypass this missing-runtime blocker.

## Tests and files

```powershell
.\web\.venv\Scripts\python.exe web/scripts/test_product.py operations.test_terminal_resources portal.test_browser.TemplateBrowserTests.test_resource_sample_owner_navigation_and_mobile_tablet_layout
```

Seven tests passed, including real Chromium at390/768/1440px, owner/customer
isolation, CPU calculation, PID reuse, malformed counters, idempotency, empty
terminal inventory and probe failure. These use disposable PostgreSQL and
injected OS snapshots; the actual local sample above was also executed.

- `web/operations/terminal_resources.py`: bounded OS probe, validation and history.
- `product_terminal_resources.py`: equivalent owner CLI.
- `TerminalResourceSample`, migration0020: private owner measurement history.
- `portal/terminal_resources.html` and view/route: responsive owner operations.

No environment variable or dependency was added. Exness and ICMarkets presets
remain unchanged. Current remaining categories: [product_remaining_work.md](product_remaining_work.md).
