# Upgrading a paired Windows worker to 1.5

Use this procedure for an enrolled Windows host. Keep the existing pairing, terminal folders and credentials. No changes to the trading strategy or payment keys are needed. This checklist describes work to verify on the servers.

## 1. Check the current deployment

Use the existing verified PuTTY connection to Linux and Remote Desktop to Windows. Use the hosting page to confirm the machine name and that its last heartbeat is current. Check open positions and pending orders, running account sessions, transfers, verification jobs and cleanup jobs. Schedule the update when those sessions and jobs are idle. If exposure or pending orders need management, keep their current workers running. Record the running revision, Windows release digest and scheduled task action for rollback. Check that the normal private database backup has completed.

In Linux, from the existing administrative prompt, run each command separately. Stop if a check fails or the Git worktree has local changes.

```sh
cd /opt/tradehum
git status --short
git rev-parse HEAD
cat /var/lib/tradehum/worker-releases/current.sha256
source .venv/bin/activate
cd web
python manage.py product_signal_collector --check
```

## 2. Update Linux before Windows

Check the approved Git revision before updating. From /opt/tradehum/web with the environment above active, run the following. Inspect the migration plan before migrating. For an upgrade from the previous deployment the only new operation should be operations.0046_accountlease_remote_status, a nullable field. It stores the latest remote runtime evidence on a lease. Old workers continue to poll without it.

```sh
git pull --ff-only
git rev-parse HEAD
python manage.py check
python manage.py migrate --plan
python manage.py migrate
python manage.py migrate --check
python manage.py product_readiness --trading --owner OWNER
```

Replace OWNER with the active owner username. Keep NOWPayments in sandbox. When using the offline Git bundle on an installation with no GitHub access, verify the bundle with `git bundle verify /root/tradehum-1.5.bundle`, then use `git fetch /root/tradehum-1.5.bundle refs/heads/main` followed by `git merge --ff-only FETCH_HEAD` in place of the pull. Check the resulting revision.

## 3. Publish the Windows release

On the build PC the private release is in `data/product_platform/windows-release-15` under the repository. Upload only the ZIP named by current.sha256 over the verified SSH connection to /root on Linux. The commands below pin the December 17 build. For a later rebuild, verify the new digest independently. Check the release directory and preserve the previous archive.

```sh
sha=62b6164537da119e32956611949a8f3c0ce3faf1207ddfa2abba0a88e9662b90
dest=/var/lib/tradehum/worker-releases
printf '%s  %s\n' "$sha" "/root/$sha.zip" | sha256sum -c -
install -o root -g tradehum -m 0640 "/root/$sha.zip" "$dest/$sha.zip"
printf '%s  %s\n' "$sha" "$dest/$sha.zip" | sudo -u tradehum sha256sum -c -
printf '%s\n' "$sha" > "$dest/current.sha256.next"
chown root:tradehum "$dest/current.sha256.next"
chmod 0640 "$dest/current.sha256.next"
mv -T "$dest/current.sha256.next" "$dest/current.sha256"
```

Restart the updated Django services during the idle maintenance period. The release does not change unit files. Verify the services by name and confirm the health endpoint succeeds. Leave any deliberately stopped services stopped.

```sh
systemctl restart tradehum_worker_gateway tradehum_web
systemctl restart tradehum_celery_finance tradehum_celery_reporting tradehum_celery_capacity tradehum_celery_communications tradehum_celery_beat
systemctl is-active tradehum_worker_gateway tradehum_web tradehum_celery_finance tradehum_celery_reporting tradehum_celery_capacity tradehum_celery_communications tradehum_celery_beat tradehum_signal_collector tradehum_signal_interpreter
curl --fail --silent --show-error https://tradehum.com/api/v1/health/
```

## 4. Update the enrolled Windows server

From /opt/tradehum/web on Linux, export a fresh host-specific update archive. Substitute the actual owner and worker names. The output file must be unused.

```sh
python manage.py product_host_setup update-kit --owner OWNER --name WORKER --output /root/TradeHum-Worker-1.5.zip
sha256sum /root/TradeHum-Worker-1.5.zip
```

Copy this smaller, host-specific ZIP to the Windows server's desktop over the trusted transfer channel. Its checksum differs from the full installer. Open **Windows PowerShell as administrator** on that server. Compare the hash with the last Linux command. Stop on a mismatch.

```powershell
Set-Location -LiteralPath ([Environment]::GetFolderPath('Desktop'))
Get-FileHash -LiteralPath .\TradeHum-Worker-1.5.zip -Algorithm SHA256
Get-ScheduledTask -TaskPath '\' -TaskName 'TradeHum Remote Worker' | Select-Object -ExpandProperty Actions
Expand-Archive -LiteralPath .\TradeHum-Worker-1.5.zip -DestinationPath .\TradeHum-Worker-1.5
Set-Location -LiteralPath .\TradeHum-Worker-1.5
powershell.exe -NoProfile -ExecutionPolicy RemoteSigned -File .\Update-Worker.ps1
```

Wait for the staging confirmation. Staging selects the next version and preserves the active process. For an occupied host with all automation stopped and no positions, orders or outstanding jobs, restart the worker during the maintenance window. Skip these commands if the new version is already running.

```powershell
Stop-ScheduledTask -TaskPath '\' -TaskName 'TradeHum Remote Worker'
Get-ScheduledTask -TaskPath '\' -TaskName 'TradeHum Remote Worker' | Select-Object State
```

When the task state is **Ready**, start it again.

```powershell
Start-ScheduledTask -TaskPath '\' -TaskName 'TradeHum Remote Worker'
Get-ScheduledTask -TaskPath '\' -TaskName 'TradeHum Remote Worker' | Select-Object State
```

In the owner workspace open **Windows hosting → Servers & waiting customers**, select the server and request a fresh check. Expect **Agent 1.5**, matching release and template, recent terminal evidence and advancing report timestamps. A rollback or stale observation needs investigation before activation. The boot check can select the previous worker generation if the new check fails. Keep the old archive and deployment revision. If rollback is required, restore the previous release pointer and task action in the same idle window. The nullable field can remain during code rollback.

## 5. Check account and signal delivery

1. Verify the broker connection and fresh reporting for each demo separately. A previously verified, stopped, managed terminal can reauthenticate on its next login check. A credential rejection, account mismatch or missing permission still needs investigation.
2. Test the existing activation flow on one approved owner **demo** with an isolated signal route. Verify recovery finished with zero orders and the correct account, policy, positions and pending orders. Check the detailed recovery code if it fails. No account should acquire an order grant during recovery.
3. From the Linux web directory run `python manage.py product_signal_collector --check`. If it reports `waiting_for_routes`, verify the approved route first. If it reports `waiting_for_owner`, review that route and have the owner run `python manage.py product_publisher_setup --owner OWNER` once. This creates a publish-only credential for the reviewed streams. Check the collector again. A Telegram login requirement needs the owner’s interactive sign-in.
4. Run `python manage.py product_readiness --trading --owner OWNER`. Compare requested running and listening counts. Check that each expected account has the right stream, authenticated worker and broker reports. A prepared publisher still needs a fresh collecting heartbeat. Demo fallback scope does not cover real accounts.
5. Validate a fresh, isolated demo signal from receipt through interpretation, delivery, broker result, reconciliation and reporting. Verify duplicate prevention across a restart. Confirm that stopped, restricted, unpaid and unrelated accounts cannot execute the test signal. Keep real customer execution, real payments and notification delivery out of the test. Record the result separately from test-suite results.

## Local regression commands

In VS Code, open the repository root in PowerShell. Use the isolated test PostgreSQL cluster on port 55438. The web test runner creates unique disposable databases. The native suite uses simulated broker fixtures.

```powershell
.\web\.venv\Scripts\python.exe -B web/scripts/test_product.py accounts billing trading reporting operations portal worker_gateway tests --parallel 4
.\web\.venv\Scripts\python.exe -B -m unittest discover -v -s deploy/windows -p 'test_*.py'
$env:PYTHONPATH='src;tests'
.\venv\Scripts\python.exe -B -m unittest discover -q -s tests -p 'test_p2_*.py'
```

The Django suite covers account permissions, gateway, reporting, billing and UI. The Windows tests exercise packaging and staging with a simulated scheduler. The native suite covers signal handling, order logic and account isolation. These checks do not certify live server operation.

In VS Code use the web interpreter at `web\.venv\Scripts\python.exe` for Django and the repository `venv\Scripts\python.exe` for native tests. The temporary `PYTHONPATH` above tells Python where to find the application and test modules in this terminal. The local web app uses `docker compose up` from the repository root. A running installation needs migration 0046 before the updated services query leases. Use `docker compose exec -T web python web/manage.py migrate --check` to verify it.

The following narrower runs cover paired worker activation, the owner diagnostic and the three browser checks that failed during the full Windows run. Run each separately. A passing test run ends with `OK`. Skips need separate platform coverage.

```powershell
.\web\.venv\Scripts\python.exe -B web/scripts/test_product.py operations.test_account_configuration operations.test_remote_hosts operations.test_recovery_evidence portal.test_recovery_feedback operations.test_enrollment operations.test_terminal_activation operations.test_terminal_desktop operations.test_host_transfer operations.test_activity_clock operations.test_worker_release worker_gateway.test_runtime_lease operations.test_live_signals operations.test_native_authorization operations.test_account_access_status --parallel 2
.\web\.venv\Scripts\python.exe -B web/scripts/test_product.py operations.test_runtime_controls operations.test_backup operations.test_activity_clock operations.test_remote_hosts.RemoteClaimTests operations.test_terminal_activation --parallel 2
.\web\.venv\Scripts\python.exe -B web/scripts/test_product.py operations.test_activity_clock operations.test_backup operations.test_remote_hosts.RemoteClaimTests operations.test_account_access_status operations.test_runtime_controls operations.test_linux_collector operations.test_terminal_update_recovery --parallel 2
.\web\.venv\Scripts\python.exe -B web/scripts/test_product.py billing.test_background.BackgroundBrowserTests.test_owner_switches_and_returns_to_legacy_without_reloading billing.test_package_discounts.DiscountCardTests.test_undiscounted_and_expired_card_pixels_match_the_regular_styles portal.test_browser.TemplateBrowserTests.test_remote_lookup_failure_and_success_refresh_without_activation --parallel 1 -v 2
$env:PYTHONPATH='src;tests'; .\venv\Scripts\python.exe -B -m unittest -v test_p2_owner_console test_p2_paired_worker
$env:PYTHONPATH='src;tests'; .\venv\Scripts\python.exe -B -m unittest -v test_p2_owner_console.OwnerConsoleTests.test_complete_lifecycle_with_external_process test_p2_owner_console.OwnerConsoleTests.test_complete_lifecycle_with_external_process test_p2_owner_console.OwnerConsoleTests.test_complete_lifecycle_with_external_process
```

Use the following in the local Linux Docker setup. Each run names a new disposable database, disables payment, email, fallback and gateway access inside the test process and leaves the running services alone.

```powershell
$testDb = 'WEB_TEST_DB_NAME=test_tradehum_paired_' + [guid]::NewGuid().ToString('N')
docker compose exec -T -e $testDb -e DJANGO_SETTINGS_MODULE=config.test_settings -e WEB_IDENTITY_EMAIL_ENABLED=0 -e WEB_BILLING_EMAIL_ENABLED=0 -e WEB_NOWPAYMENTS_ENABLED=0 -e WEB_SIGNAL_FALLBACK_MODE=off -e WEB_NATIVE_GRANTS_ENABLED=0 -e WEB_LIVE_SIGNALS_ENABLED=0 -e WEB_WORKER_GATEWAY_ENABLED=0 -e OPENAI_API_KEY= -e EXN_API_KEY= -e EXN_PRIVATE_KEY= web python -B web/manage.py test operations.test_trading_transfer operations.test_linux_collector operations.test_account_configuration operations.test_remote_hosts operations.test_recovery_evidence portal.test_recovery_feedback operations.test_enrollment operations.test_terminal_activation operations.test_host_transfer operations.test_activity_clock operations.test_worker_release worker_gateway.test_runtime_lease operations.test_live_signals operations.test_native_authorization operations.test_account_access_status operations.test_runtime_controls operations.test_backup operations.test_fallback_service operations.test_fallback_api --noinput -v 1
$testDb = 'WEB_TEST_DB_NAME=test_tradehum_paired_' + [guid]::NewGuid().ToString('N')
docker compose exec -T -e $testDb -e DJANGO_SETTINGS_MODULE=config.test_settings -e WEB_IDENTITY_EMAIL_ENABLED=0 -e WEB_BILLING_EMAIL_ENABLED=0 -e WEB_NOWPAYMENTS_ENABLED=0 -e WEB_SIGNAL_FALLBACK_MODE=off -e WEB_NATIVE_GRANTS_ENABLED=0 -e WEB_LIVE_SIGNALS_ENABLED=0 -e WEB_WORKER_GATEWAY_ENABLED=0 -e OPENAI_API_KEY= -e EXN_API_KEY= -e EXN_PRIVATE_KEY= web python -B web/manage.py test operations.test_activity_clock operations.test_backup operations.test_remote_hosts.RemoteClaimTests operations.test_account_access_status operations.test_runtime_controls operations.test_linux_collector operations.test_terminal_update_recovery --noinput -v 2
```

## Verification record · 17 December

- The Windows Django run had 1,597 passes, three browser failures and 15 skips. The background processing and pricing checks passed when run separately. The activation test assumed a verified login bypassed disabled services and missing policy approval. The revised test covers both blocks and verifies that restoring prerequisites only offers activation. All three browser tests passed together after this correction. The full Django run started before the last changes and has not been repeated on the final revision.
- Focused Windows runs passed 213 and 45 tests. The Windows deployment tests passed 19. Linux Docker passed 273 of 276 checks with three skips. After the diagnostic changes the same selection of 69 tests passed on Linux, with 64 passes and five Linux-only skips on Windows. These selections overlap.
- Migration 0046 was applied to the local development database. The local Docker report reads the Windows publisher heartbeat from the shared status file. A fresh heartbeat with one collecting stream was observed. One local owner demo was listening. A separate local real terminal had a matching vendor certificate but a newer build than its pinned template. Leave it blocked until its update is reviewed. The report shows only allowlisted worker errors. The Linux VPS uses its own collector settings and still needs a separate check.
- In the report, verify `publisher_heartbeat_fresh` is true, `collecting_streams` covers the expected streams and `listening` matches the intended running accounts. Check the account list for any remaining issues. A signed-in collector with no routes or a running terminal with no publisher cannot confirm delivery.
- The first native run had one restart failure in 2,666 tests. The focused rerun passed eight tests and the affected case passed three additional consecutive runs.
- The final native run passed all 2,669 tests, including the three new paired-worker checks. The worker ZIP passed integrity checks on all 610 nested entries. No connected broker order or production payment was used as a test.
