#Requires -RunAsAdministrator
[CmdletBinding()]
param()
$ErrorActionPreference = 'Stop'
$address = (Get-Content -LiteralPath "$PSScriptRoot\private\lan.env" -Raw).Trim().Split('=')[1]
$interface = Get-NetIPAddress -AddressFamily IPv4 -IPAddress $address
if (!$interface -or $interface.PrefixLength -ne 24) { throw 'Expected the prepared main PC on its original /24 LAN.' }
$subnet = $address.Substring(0,$address.LastIndexOf('.')) + '.0/24'
$name = 'TradeHum-Phase3-LAN-Worker'
if (Get-NetFirewallRule -Name $name -ErrorAction SilentlyContinue) {
    Set-NetFirewallRule -Name $name -Direction Inbound -Action Allow -Enabled True -Protocol TCP -LocalPort 18444 -LocalAddress $address -RemoteAddress $subnet -InterfaceAlias $interface.InterfaceAlias -Profile Any | Out-Null
    Write-Host "Updated the LAN worker rule for TCP 18444 on $address from $subnet."
    return
}
New-NetFirewallRule -Name $name -DisplayName 'TradeHum Phase 3 LAN worker HTTPS' -Direction Inbound -Action Allow -Protocol TCP -LocalPort 18444 -LocalAddress $address -RemoteAddress $subnet -InterfaceAlias $interface.InterfaceAlias -Profile Any | Out-Null
Write-Host "Allowed TCP 18444 on $address from $subnet on $($interface.InterfaceAlias)."
