# P3 · Exness Zero gold demo

## Local PC

Open [P3.cmd](../P3.cmd) in File Explorer. The window reads the private local
report every two seconds. A running recorder updates its heartbeat every ten
seconds, and the last preview has its own UTC timestamp.

1. The three fields in `.secrets/p3/.env` are the MT5 login number, exact Exness
   Trial or Demo server and trading password. The **Credentials** button opens
   this file in Notepad. Enter values after the first equals sign without quotes.
   Keep it private. The template is [credentials.example](../p3/credentials.example).
   The active machine already has the file. Do not change the P1 or web environment.
2. If the status is **RECORDING**, leave the recorder running. Otherwise use
   **Preview BUY + SELL** for a fresh account, price and margin check and then
   **Record quotes**. The expected check reads **DEMO VERIFIED** in the CLI.
   The desktop reports the preview and the two broker checks. A disabled Algo
   Trading message is expected during observation.
3. Leave Windows awake with internet access. The recorder runs separately from
   the window. It stops after 86,400 distinct UTC seconds containing fresh
   observations, or 48 hours elapsed. Closing the window leaves it running.
   **Stop recording** requests a clean stop. **Record quotes** resumes from saved
   seconds after a restart. There is no startup task or service.
4. **Report** displays the last pair or, before the first trade, the latest
   recorded preview. The preview
   uses actual quotes with hypothetical order prices. It submits no orders.
   The separate MT5 tick stream can include quotes between samples. A gap in the
   live recording earns no progress from archived ticks.
5. Entry requires one recorded preview. You can still preview prices and costs
   during a cooldown. The 24 hours measure quote coverage. **Show P3 MT5** locates the
   dedicated portable terminal. Verify the demo account and enable **Algo
   Trading** only there if you want to try a pair. P3 never changes the switch.
6. Pick **Lots per side**, then **Preview BUY + SELL**. Check the current
   margin and any blockers. A recorded preview may use an earlier leverage or
   a different size. P3 never reduces size or changes leverage on its own.
7. **Place demo pair…** refreshes the checks. Confirm only if the size
   and costs are as intended. Cancel sends nothing. Once submitted, **OPEN**
   means at least one position remains. While open, the desktop periodically
   checks unresolved fills using the running P3 terminal. **Check fills**
   requests an immediate update. **CLOSED** shows the actual net. Recording continues
   independently. There is no connection to P1, Telegram, the TradeHum
   gateway or customer workers.

## Execution boundary

Choose 0.05, 0.10 (default) or 0.20 lots per side on a dedicated USD hedging demo
account. The opening balance for the first pilot must be $100. The controller
checks identity and portable directories, quote freshness, symbol contract,
volume increment, freeze and stop distances, permissions, margin and existing
exposure. The margin estimate sums both standalone margins. The broker can
credit hedges differently. Requests use fill-or-kill and carry SL and TP at
entry. The initial deviation allowance is $0.02 per ounce and the combined
preflight risk cap is $23 for 0.05 and 0.10. For 0.20 only, it is $25.20,
including $20 in planned stops, $4.40 estimated fees and $0.80 in slippage
allowance. Actual fills and losses can differ. MT5 code 10019 means insufficient
funds. Even two individually acceptable orders must pass the combined check.

Each planned stop is $10. At the published [Exness Zero XAUUSD commission](https://get.exness.help/hc/en-us/articles/17854173039388-Commodities)
of $5.50 per lot per side, four sides at 0.10 lot cost $2.20. The planned
winning leg therefore needs $12.45 gross for $0.25 combined net after a $10
loss. At 0.05 lots the estimate is $1.10 in fees and $11.35 gross for the
winning leg. Halving size doubles the price move to the same $10 stop, so
compare sizes separately. At 0.20 lots with a 0.001 tick, the $14.65 gross
target rounds up to $14.66. Spread is embedded in the executable prices.
Recorded net uses broker deal profit, commission, fees and swaps.

**Place demo pair…** requires a separate confirmation and releases two
independently checked requests together. Fills can occur at different times.
There is no repeat loop. The minimum interval is 15 minutes, and a losing
pair blocks new entries for the remainder of its UTC day. **Pause entries**
blocks new entries. **Resume entries** removes the pause without opening a
position. Broker stops and targets remain in force.

**Check fills** reads broker evidence. A missing response or unfinished
intent blocks another pair. At initial submission an incomplete pair or missing
protection can trigger a single close attempt on each proven P3 position.
If **REVIEW** or **INTENT** persists, inspect the isolated demo terminal and
broker history immediately. A close attempt can fail. Never delete the ledger
to clear this state. MT5 [deal lookup](https://www.mql5.com/en/docs/python_metatrader5/mt5historydealsget_py)
documents the order ticket. This installation resolved the deal ticket instead.
P3 tries both, verifies both IDs and ownership, and reads the full position history.

## Local command reference

Open the trade_ai folder in VS Code. Select `venv\Scripts\python.exe` as the
interpreter. The local desktop and command line call the same controller.

| Desktop action | PowerShell in trade_ai |
| --- | --- |
| Credentials | `notepad.exe .secrets\p3\.env` |
| Provision or verify the signed executable | `.\venv\Scripts\python.exe -m p3 prepare` |
| Preview BUY + SELL | `.\venv\Scripts\python.exe -m p3 check` |
| Check the larger pair | `.\venv\Scripts\python.exe -m p3 check --lots 0.20` |
| Check the smaller pair | `.\venv\Scripts\python.exe -m p3 check --lots 0.05` |
| Show P3 MT5 | `.\venv\Scripts\python.exe -m p3 show` |
| Record quotes | `.\venv\Scripts\python.exe -m p3 record --seconds 172800` |
| Report | `.\venv\Scripts\python.exe -m p3 report` |
| Stop recording | `.\venv\Scripts\python.exe -m p3 stop` |
| Pause or resume entries | `.\venv\Scripts\python.exe -m p3 pause` or `.\venv\Scripts\python.exe -m p3 resume` |
| Check fills | `.\venv\Scripts\python.exe -m p3 reconcile` |
| Confirm one 0.10 lot demo pair | `.\venv\Scripts\python.exe -m p3 demo --lots 0.10 --confirm EXNESS-DEMO-ONE-PAIR` |
| Confirm one 0.05 lot demo pair | `.\venv\Scripts\python.exe -m p3 demo --lots 0.05 --confirm EXNESS-DEMO-ONE-PAIR-005` |
| Confirm one 0.20 lot demo pair | `.\venv\Scripts\python.exe -m p3 demo --lots 0.20 --confirm EXNESS-DEMO-ONE-PAIR-020` |

One foreground controller can attach to the running recorder's terminal.
It checks the terminal and account identity without submitting credentials
again. Concurrent controllers and duplicate recorders are blocked. A stale or
disconnected recorder blocks entry. Wait for fresh quotes before reviewing.
If the signed build changes, verify its publisher and hash before reprovisioning.
A different login, server, data directory or an unmarked installation is refused.
Private records, credential file, executable, terminal logs and data stay under
`.secrets/p3/`. Restrict this folder to the Windows owner and SYSTEM. On this
PC the initial signed executable was copied from the clean local template store.

Offline regression checks from the project root

```powershell
.\venv\Scripts\python.exe -m unittest discover -s tests -p test_p3.py
.\venv\Scripts\python.exe -c "import sys,unittest;sys.path.insert(0,'tests');suite=unittest.defaultTestLoader.loadTestsFromNames(['test_p2_native_broker','test_p2_account_adapter','test_p2_quote_refresh','test_p2_fill_confirmation']);r=unittest.TextTestRunner().run(suite);sys.exit(not r.wasSuccessful())"
```

The first command uses fake MT5 responses to test the pilot and failure paths.
The second checks the related P2 broker, adapter, quote refresh and fill logic.
An OK result is offline evidence only.

## Live server

No server installation or change. Additional brokers, larger sizes, automatic
repetition and live execution are outside this first local pilot.

## Payment + email

No billing, recipient or notification changes.
