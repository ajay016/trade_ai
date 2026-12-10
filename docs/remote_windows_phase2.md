# Deployment Phase 2 — one remote Windows worker

The Linux web service and private gateway use the same central PostgreSQL database. The Windows worker needs a reviewed broker executable, its gateway origin and a machine invitation. Linux owns customer access, broker identity bindings, signal delivery, approval and execution leases. Windows owns MT5 processes, account workspaces and native broker checks.

## Configure the local acceptance environment

From the project root on Windows, run the following commands with the existing Phase 1 database available. The overlay publishes the gateway only on local port 18443. The web panel remains on local port 18080. The project uses the separate Phase 1 application database on the existing Windows PostgreSQL server.

~~~powershell
.\web\.venv\Scripts\python.exe deploy/phase2/bootstrap.py
docker compose -f deploy/compose.yaml -f deploy/compose.worker.yaml up -d --build web gateway
.\venv\Scripts\python.exe deploy/phase2/check_connection.py
.\web\.venv\Scripts\python.exe deploy/phase2/package_worker.py
~~~

The bootstrap retains the local worker encryption key, account fingerprint key and TLS files under the ignored deploy/phase2/private directory. Keep those keys stable across web and gateway updates. The optional --rotate-local-certificate flag replaces the local trust chain and leaves the application keys in place. Distribute the replacement public CA file and restart the isolated gateway afterward.

## Register and install

1. Under **Windows hosting → Register machine**, add the Windows machine name and capacity. Under **Remote Windows workers**, choose **Create enrollment invitation**. Use the invitation within ten minutes. The owner CLI equivalent is **product_host_setup invite --owner OWNER --name MACHINE**.
2. Extract **deploy/phase2/private/windows-worker.zip** to **C:\ProgramData\TradeHum\worker** on a trusted Windows installation. Use Python 3.13 x64 and a trusted broker terminal64.exe. Protect the extracted code and the broker template from other local users. The worker identity needs read access to the executable, the broker directory file and the public CA.
3. In an elevated PowerShell window run the installer below. Use the private DNS name of the gateway on separate machines. For the one-PC test use **https://localhost:18443** and **deploy/phase2/private/ca.pem**. The system certificate store is used when the CA parameter is omitted. The installer sets up the Python environment and creates the **TradeHum Remote Worker** boot task with limited privileges. Select a dedicated Windows identity that can start MT5 and use its own user profile. The optional **-UseLocalService** selects the built-in service identity. Validate broker startup in the chosen Windows session before assigning customers.

~~~powershell
.\install.ps1 -Origin https://workers.example.com -Terminal 'C:\Broker\terminal64.exe' -CaFile 'C:\Broker\gateway-ca.pem'
Get-ScheduledTaskInfo -TaskName 'TradeHum Remote Worker'
~~~

4. The installer passes the invitation to the task through its protected state directory. On first startup the task redeems it, stores the machine credential under current-user DPAPI and deletes the invitation file. Check **Latest heartbeat** under **Windows hosting → Your machines**. Use **Revoke worker access** to invalidate this machine and its derived account keys. To replace machine credentials, redeem a new owner invitation. Review account credentials and approvals under the replacement machine identity before resuming.
5. Review the SHA-256 and size of the broker executable with **Get-FileHash -Algorithm SHA256** and **Get-Item** on Windows. Pin them with **product_host_setup pin-template --owner OWNER --name MACHINE --broker Exness --sha256 DIGEST --size BYTES**. Install the existing reviewed broker automation preset for that template with the gateway origin for this installation. New account enrolment uses the ordinary account page. The agent checks the MetaQuotes publisher, executable hash, terminal directory, account identity and broker account mode. It receives credentials only for its assigned, enabled preparations. Replacing broker credentials invalidates the previous verification result.
6. For native Linux deployment set **WEB_REMOTE_WORKER_ORIGIN** to the private gateway HTTPS origin and include its hostname in **WEB_WORKER_ALLOWED_HOSTS**. Configure **WEB_WORKER_ENCRYPTION_KEY** and **WEB_ACCOUNT_FINGERPRINT_KEY** on both central services. Keep PostgreSQL private. A reverse proxy can terminate TLS on the gateway's trusted loopback interface, or provide **TRADEHUM_GATEWAY_CERT** and **TRADEHUM_GATEWAY_KEY** together to the gateway entry point. Use the normal execution, native grants and live signals switches only for the intended installation.

## Verification record

On December 5, 2026 (Dhaka), a Windows process connected to the Linux gateway over verified HTTPS. A new user-scoped process could read its DPAPI-protected state. Single-use invitation replay, old host credentials after rotation and the revoked replacement were rejected. The gateway stored the host heartbeat in the external PostgreSQL database.

The saved login for the stopped Exness demo was rejected by the broker as **Invalid account**. The isolated IC Markets demo then verified, activated normally and obtained an execution lease. Its dedicated stream received a fresh test instruction. The broker filled tickets **2148173958** and **2148173986**, both **0.01 lot**, at **3761.46** and **3761.47**. The central signal-history response displayed both ticket numbers. The close reply recorded two confirmations. An independent MT5 query found **zero open positions and zero pending orders**. The fixture was retired, its credentials revoked and its stored broker secret erased. The active Ajay Demo 3 account and real accounts were outside this run.

The acceptance harness under deploy/phase2 guards the isolated database name and stopped owner demo identity. **--exercise-orders** explicitly opts into two demo legs and their close. **--cold-restart** exercises process and terminal recovery while flat. These exercises use the actual gateway and broker. The rendered signal page is checked with a fixture session.

A second acceptance stopped the isolated demo agent, its native worker and its terminal while flat. The agent restarted from saved Windows state, authenticated the broker again and obtained a fresh central execution lease (epoch 4). Physical Windows reboot and signed-out Task Scheduler startup remain unverified. The active trading PC was not rebooted.

During normal service the host key rolls over in the final two weeks of its 90-day life. A lost rollover response can be recovered using the old key. The first signed request with the successor retires the predecessor without changing account worker identity. Re-enrolling a machine with a new invitation explicitly replaces its identity.

The extracted Windows package enrolled on first launch and restarted twice using its saved identity. Verification included 190 gateway and operations tests, 262 native worker tests and a 29-test run covering the owner panel, affiliation and maintenance. These runs overlap. The owner-panel run caught a form submission going to the wrong URL and passed after the fix. The rebuilt Linux web service also compiled the final hosting template.

## Change map

- **Gateway authorization** lives in web/worker_gateway/security.py and api.py. Host credentials can sync only their own host. Native grants, message claims and runtime leases continue to require account-scoped authentication.
- **Assignment and proof** live in web/operations/remote_hosts.py, enrollment.py, provisioning.py and remote_runtime.py. The central read-only job expires with the original prepare/reconcile check. Account approval, intended runtime state and current exposure are rechecked before native execution.
- **Windows behavior** lives in web/operations/remote_agent.py, the existing Windows enrollment and trading probes, and the existing account launcher. Rebuild the worker zip after changing any packaged module. A broker probe or transport failure is scoped to its account.
- **Owner actions** are available in Windows hosting and product_host_setup. Update both surfaces and the corresponding regression tests when changing invitations, executable pins or revocation.
- **Next deployment work** is the physical second Windows host and LAN acceptance (Phase 3), native staging (Phase 4) and measured fleet capacity (Phase 5).
