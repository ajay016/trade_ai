# Deployment Phase 3 — two Windows PCs on the same LAN

## Main customer project

PC2 enrollment was observed on December 9. The [fleet implementation plan](windows_fleet_fix_register.md#implementation-plan) defines open Phase 3A (immediate placement), 3B (submit once while full, automatic installation after capacity arrives) and 3C (recovery and controlled transfer). Today a rejected submission needs another form submission. That existing path is baseline evidence only.

Use the main owner's **Windows hosting → Servers & waiting customers** page at `/controllers/hosting/`. On this installation it uses `product_platform` and port 8000. **Connect a Windows server** opens the installer and pairing controls. **Manage server** opens the controls for a specific machine. Search the queue by customer email and select **Paid and waiting for slots** to check settlement and the remaining shortfall.

On the new Windows PC, run the main project's extracted **Start TradeHum.cmd** as administrator. Approve its displayed code on the main owner's **Remote Windows workers** page under that machine. When the first signed heartbeat arrives, refresh the main dashboard. A working server shows **Online**. Matching reviewed broker settings are inherited from the configured reference host. The allocator honors existing reservations and fills outstanding package allowances in subscription creation order. A paid customer who already requested an account receives a readiness email when a usable place is reserved and the billing mail job delivers it.

The PC2 migration release permits replacement of the specifically retired, empty lab worker. The installer checks its protected identity under Local Service and checks for local account files before archiving it. A different installation requires its own transfer review. Windows worker machines need the installer and machine-wide Python 3.13 x64. PostgreSQL stays on the central machine.

For a Windows PC which does not yet trust the private LAN CA, the owner can supply the main gateway's public-key pin through a trusted channel. In PowerShell, the following download validates that public key before writing the installer. Replace PIN with the base64 SHA-256 digest of the gateway leaf's DER SubjectPublicKeyInfo. A wrong key produces curl exit 90. For a publicly trusted VPS endpoint use its ordinary HTTPS installer link.

```powershell
$folder = Join-Path "$env:USERPROFILE\Downloads" ("TradeHum-Main-" + [guid]::NewGuid())
New-Item -ItemType Directory -Path $folder | Out-Null
$zip = Join-Path $folder 'TradeHum-Windows-Setup.zip'
curl.exe --noproxy '*' --fail --show-error --insecure --pinnedpubkey 'sha256//PIN' --output $zip 'https://192.168.1.102:18445/setup/windows/'
if ($LASTEXITCODE) { throw 'Gateway download failed.' }
Expand-Archive -LiteralPath $zip -DestinationPath $folder -ErrorAction Stop
& (Join-Path $folder 'Start TradeHum.cmd')
```

The private LAN gateway uses `main_worker_gateway` and TCP 18445. Its boot task is **TradeHum Main LAN Worker Gateway**. The public LAN trust certificate stays stable across automatic leaf renewals. For Linux deployment, use the same worker API behind the deployed HTTPS endpoint, set the remote origin, release directory and reference host in the central service environment, and publish the reviewed Windows release there. A real VPS enrollment and terminal login are separate acceptance checks.

## Isolated lab only

Open **Windows hosting → Servers & waiting customers** to check online workers and open hosting requests. **Refresh status** reads the latest heartbeat; an enabled local or enrolled remote worker counts as online for 90 seconds. **Manage server** opens that machine’s controls. The database name above the totals identifies the environment. Use port 8000 for the main customer records and port 18080 for the isolated lab. A reviewed broker preset configures a machine for multiple accounts. Paid package reservations are allocated by the central reconciler against its eligible customer booking pool.

Once the lab is configured, start it from either `trade_ai` or `trade_ai/web` in the VS Code terminal with `docker compose up -d`. Run `docker compose ps` in the same directory to see the panel and LAN gateway. The root `compose.yaml` selects the Phase 3 services and LAN environment.

The isolated Linux panel uses the main PC’s Windows PostgreSQL database `tradehum_phase1_local`. Since December 7, 2026 the router reserves **192.168.1.102** for the main PC. The worker gateway listens on **https://192.168.1.102:18444**. The owner panel is at **http://127.0.0.1:18080**. The Windows firewall rule allows TCP 18444 on Ethernet from 192.168.1.0/24. Keep the main PC awake and Docker running during acceptance.

The one-slot host **lan-main** is enrolled and has a reviewed ICMarketsSC-Demo preset scoped to the acceptance signal source. **lan-pc2** also has one slot. Both records use the isolated lab database. The second computer needs neither a database connection nor a repository checkout.

## Enroll a Windows machine (LAN or VPS)

Creating a superuser grants full administrator privileges in the selected TradeHum database. For this Compose project that database is `tradehum_phase1_local`. On first sign-in, scan the QR under **Scan with your app** and submit the first code. If setup is unavailable, check the lab's MFA encryption configuration on the main PC. The Phase 1 bootstrap generates its private Fernet key, preserves it on reruns and requires the original key if authenticator records exist.

The owner works on the central panel and the installer runs on the new machine. The same installer and approval protocol serve the LAN and VPS. Each deployment supplies its own HTTPS gateway address, certificate trust and approved worker release.

**First owner login on the lab.** The automated account `phase3-lab-owner` has no password. From a second VS Code terminal on the main PC in `trade_ai` or `trade_ai/web`, run `docker compose exec web python web/manage.py createsuperuser --username lab-admin` once if the lab has no interactive owner. Enter your own email and password privately, then sign in to the [local panel](http://127.0.0.1:18080/login/) and complete the authenticator setup. Use an existing interactive owner in production.

1. Register the Windows machine and set its slot limit on the central panel. The lab already has `lan-pc2`. On Windows install 64-bit Python 3.13 for all users. In administrator PowerShell the install command is `winget install --id Python.Python.3.13 --exact --scope machine --architecture x64`. Existing Python versions can coexist.
2. On PC2, open [Download Windows installer](https://192.168.1.102:18444/setup/windows/). On a VPS, use the address shown under **Windows hosting → Remote Windows workers**. Use a browser that trusts the deployment's gateway certificate. For a private CA, first provision its verified public root on the new machine through your trusted administrator channel. For the LAN lab the public certificate is `deploy/phase3/private/gateway-ca.pem`. Production can use a publicly trusted certificate. Extract the downloaded ZIP with **Extract All**. In the extracted folder right-click **Start TradeHum.cmd → Run as administrator**, and leave the window open. The window displays three groups of four characters.
   On the main PC open [Windows hosting → Worker pairing](http://127.0.0.1:18080/controllers/hosts/pairing/), enter the displayed code under **LAN second PC**, and click **Approve Windows worker**. Setup polls for approval for ten minutes, verifies the worker release and broker template, and installs the boot task. An expired setup requires a fresh code from a new installer run. A release change requires a fresh download. A code mismatch leaves the installer waiting.
3. Check **Windows hosting → Your machines** for a fresh heartbeat from that machine. On Windows run `Get-ScheduledTask -TaskName 'TradeHum Remote Worker'`. The task uses Local Service at boot.
4. Under the enrolled machine choose a reviewed broker/server preset from a source with the same terminal build and click **Apply broker preset**. For the current lab choose the IC Markets demo preset from **LAN main PC**. Confirm the actual host assignment before requesting a demo connection. A fresh heartbeat proves enrollment; a per-account terminal process on the destination and a successful broker login in the panel prove account execution of the connection check. Local Service may start the process in a non-interactive session. Observe the assigned machine's heartbeat and demo connection again after signing out and rebooting.
5. For native Linux staging, deploy the **already tested** digest-named ZIP and `current.sha256` together in the configured release directory. Give the panel and gateway read access. Set the gateway origin and its public CA on the central panel service. The gateway serves the installer on its existing private HTTPS listener. Each new machine gets its own invitation. The tested IC Markets demo template only covers that broker setup. Other broker builds require their own review and release test.

### Equivalent owner commands

For the normal installer, the equivalent owner CLI action is `docker compose exec web python web/manage.py product_host_setup approve-pairing --owner phase3-lab-owner --name lan-pc2 --code XXXX-XXXX-XXXX` on the main PC. Substitute the current code. In production use the authenticated deployment owner's username. The following commands support the older manual installer and host inventory.

~~~powershell
Set-Location 'E:\Work and Projects\NSU\freelancing_projects\trading_app\trade_ai'
docker compose -f deploy/compose.yaml exec -T web python web/manage.py product_host_setup install-command --owner phase3-lab-owner | Set-Clipboard
docker compose -f deploy/compose.yaml exec -T web python web/manage.py product_host_setup invite --name lan-pc2 --owner phase3-lab-owner
docker compose -f deploy/compose.yaml exec -T web python web/manage.py product_host_setup list --owner phase3-lab-owner
docker compose -f deploy/compose.yaml exec -T web python web/manage.py product_host_setup release-presets --owner phase3-lab-owner
~~~

Paste just the invitation value. After enrollment use `product_host_setup apply-preset --owner OWNER --name MACHINE --preset ID` with the ID from the source machine. Native Linux runs the same `python web/manage.py product_host_setup ...` commands from the central application directory with the panel service environment. The Docker prefix is for the local Linux lab.

Build a release on the Windows release machine with `python deploy/windows/publish.py --terminal PATH_TO_REVIEWED_TERMINAL64_EXE --wheels WINDOWS_WHEEL_DIRECTORY --output RELEASE_DIRECTORY`. The publisher verifies the broker's signature and includes its server directory. Promote the resulting bytes between environments. Point `WEB_WORKER_RELEASE_DIR` at that directory and optionally `WEB_WORKER_RELEASE_CA` at the public gateway CA certificate for private PKI. See `deploy/linux/central.env.example`.

## Restart and maintenance

Run the following from the trade_ai directory after a main-PC or stack shutdown. Use the same trusted template path supplied on first setup. The saved main host identity normally makes that argument unnecessary on later starts.

~~~powershell
docker compose --env-file deploy/phase3/private/lan.env -f deploy/compose.yaml -f deploy/compose.worker.yaml -f deploy/compose.lan.yaml up -d web gateway gateway-lan
.\venv\Scripts\python.exe deploy/phase3/lab.py start-main
.\venv\Scripts\python.exe deploy/phase3/lab.py status
~~~

The main worker uses the current Windows user's protected identity for this LAN test. PC2 uses its scheduled task at boot. If the main PC's LAN address changes, the certificate, Docker binding, firewall rule, trusted origin and client kit must be updated together. Reserve the current address in the router if necessary.
