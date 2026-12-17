# One stopped, managed installation. Run after reviewing its MT5 update journal.
param(
    [Parameter(Mandatory)][ValidatePattern('^[a-f0-9]{32}$')][string]$TargetId,
    [Parameter(Mandatory)][ValidatePattern('^[a-f0-9]{32}$')][string]$SourceId,
    [Parameter(Mandatory)][ValidateRange(1,65535)][int]$RequiredBuild,
    [switch]$Apply
)
$ErrorActionPreference = 'Stop'
if ($TargetId -eq $SourceId) { throw 'Choose two different installations.' }
$root = 'C:\ProgramData\TradeHum\terminals'
$roaming = 'C:\Windows\ServiceProfiles\LocalService\AppData\Roaming\MetaQuotes\Terminal'
$target = Join-Path $root $TargetId
$source = Join-Path $root $SourceId
$main = Join-Path $target 'terminal64.exe'

function Assert-TradeHumEntry([string]$Path, [bool]$Directory) {
    $item = Get-Item -Force -LiteralPath $Path
    if ($item.PSIsContainer -ne $Directory -or $item.FullName -ne $Path) { throw "Invalid entry $Path" }
    while ($null -ne $item) {
        if ($item.Attributes -band [IO.FileAttributes]::ReparsePoint) { throw "Redirected path $Path" }
        if ($item.PSIsContainer) { $item = $item.Parent } else { $item = $item.Directory }
    }
}

function Assert-TradeHumStopped {
    foreach ($process in [Diagnostics.Process]::GetProcessesByName('terminal64')) {
        if ($process.HasExited) { continue }
        if (!$process.Path -or $process.Path -eq $main) { throw 'Cannot prove the target terminal is stopped.' }
    }
}

function Get-TradeHumComponent([string]$Path, [string]$Name) {
    Assert-TradeHumEntry $Path $false
    $signature = Get-AuthenticodeSignature -LiteralPath $Path
    $info = [Diagnostics.FileVersionInfo]::GetVersionInfo($Path)
    if ($signature.Status -ne 'Valid' -or
        $signature.SignerCertificate.GetNameInfo('SimpleName',$false) -ne 'MetaQuotes Ltd.' -or
        $info.OriginalFilename -ne $Name -or $info.FileMajorPart -ne 5) {
        throw "Unverified MetaQuotes file $Name"
    }
    return [pscustomobject]@{ Build = $info.FilePrivatePart; Hash = (Get-FileHash -LiteralPath $Path).Hash }
}

Assert-TradeHumStopped
$md5 = [Security.Cryptography.MD5]::Create()
try {
    $bytes = [Text.Encoding]::Unicode.GetBytes($target.ToUpperInvariant())
    $key = [BitConverter]::ToString($md5.ComputeHash($bytes)).Replace('-','')
} finally { $md5.Dispose() }
$folder = Join-Path $roaming $key
$origin = Join-Path $folder 'origin.txt'
Assert-TradeHumEntry $origin $false
if ((Get-Item -LiteralPath $origin).Length -gt 4096 -or
    [IO.File]::ReadAllText($origin,[Text.Encoding]::Unicode).TrimEnd([char]0) -ne $target) {
    throw 'MT5 profile belongs to another installation.'
}
$previous = Join-Path $folder 'liveupdate.interrupted'
$archive = Join-Path $folder 'liveupdate.reviewed'
Assert-TradeHumEntry $previous $true
Assert-TradeHumEntry (Join-Path $folder 'liveupdate\terminal64.exe') $false
if (Test-Path -LiteralPath $archive) { throw 'Previous manual repair found. Review the MT5 journal.' }
$current = Get-TradeHumComponent $main 'terminal64.exe'
$reference = Get-TradeHumComponent (Join-Path $source 'terminal64.exe') 'terminal64.exe'
if ($current.Hash -ne $reference.Hash) { throw 'The two MT5 terminal builds differ.' }

# Hold both sources read-only from signature verification through copying.
$streams = @{}
$components = @{}
try {
    $names = @('MetaEditor64.exe','metatester64.exe')
    foreach ($name in $names) {
        $path = Join-Path $source $name
        Assert-TradeHumEntry $path $false
        $streams[$name] = [IO.File]::Open($path,'Open','Read','Read')
        $component = Get-TradeHumComponent $path $name
        if ($component.Build -lt $RequiredBuild) { throw "Insufficient build for $name" }
        $components[$name] = $component
        $dest = Join-Path $target $name
        if (Test-Path -LiteralPath $dest) {
            Assert-TradeHumEntry $dest $false
            if ((Get-FileHash -LiteralPath $dest).Hash -ne $component.Hash) { throw "Existing $name differs." }
        }
    }
    if ($components[$names[0]].Build -ne $components[$names[1]].Build) { throw 'Component builds differ.' }
    Write-Host "Verified MT5 build $($current.Build) and support build $($components[$names[0]].Build)."
    if (!$Apply) { Write-Host 'Inspection only. No changes made.'; return }
    foreach ($name in $names) {
        Assert-TradeHumStopped
        Assert-TradeHumEntry $target $true
        $dest = Join-Path $target $name
        if (!(Test-Path -LiteralPath $dest)) {
            $out = [IO.File]::Open($dest,'CreateNew','Write','None')
            try { $streams[$name].CopyTo($out) } finally { $out.Dispose() }
        }
        Assert-TradeHumEntry $dest $false
        if ((Get-FileHash -LiteralPath $dest).Hash -ne $components[$name].Hash) { throw "Copy failed for $name" }
    }
    # Leave the current updater and its evidence to the normal signed worker.
    # Retain exactly one reviewed backup. A second manual repair must stop.
    Assert-TradeHumStopped
    Assert-TradeHumEntry $previous $true
    Rename-Item -LiteralPath $previous -NewName 'liveupdate.reviewed' -ErrorAction Stop
    Write-Host 'Components verified and installed. Waiting for the automatic MT5 login check.' -ForegroundColor Green
} finally {
    foreach ($stream in $streams.Values) { $stream.Dispose() }
}
