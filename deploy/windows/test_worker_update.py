"""Stage an actual archive in disposable folders with a simulated scheduler."""
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest
from uuid import uuid4
from zipfile import ZipFile

from worker_boot import choose


@unittest.skipUnless(os.name == 'nt', 'Windows staging test')
class WorkerUpdateTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name).resolve()
        self.root = self.base / 'installed'
        (self.root / 'state').mkdir(parents=True)
        self.identity = self.root / 'state' / 'host.dpapi'
        self.identity.write_bytes(b'disposable-identity')
        self.payload = self.base / 'windows-worker.zip'
        with ZipFile(self.payload,'w') as archive:
            archive.writestr('operations/remote_agent.py','VERSION = 2')
        (self.base / 'worker_boot.py').write_bytes(Path(__file__).with_name('worker_boot.py').read_bytes())
        self.digest = 'a' * 64
        (self.base / 'update.json').write_text(json.dumps(dict(host=str(uuid4()),digest=self.digest,
            payload=sha256(self.payload.read_bytes()).hexdigest())))
        source = Path(__file__).with_name('Update-Worker.ps1').read_text()
        source = source.replace('#Requires -RunAsAdministrator','').replace(
            r"$root = 'C:\ProgramData\TradeHum\worker'", '$root = $env:DISPOSABLE_ROOT').replace(
            r'Global\TradeHumWorkerReleaseSetup',str(uuid4()))
        self.script = self.base/'stage.ps1'
        self.script.write_text(source)
        self.action = self.base / 'selected.txt'

    def stage(self, interrupt=False, activate=False, rejected=False):
        shell = """
$ErrorActionPreference = 'Stop'
function Get-ScheduledTask {
    param($TaskPath,$TaskName)
    $old = if (Test-Path $env:ACTION_PATH) { (Get-Content $env:ACTION_PATH -Raw).Trim() } else { $env:DISPOSABLE_ROOT }
    $argsText = if ($old -eq $env:DISPOSABLE_ROOT) {'-E -s -m operations.remote_agent serve'} else {'-E -s worker_boot.py'}
    $state = if ($TaskName -eq 'TradeHum Remote Worker' -and $global:restarted) {'Running'} else {'Ready'}
    [pscustomobject]@{State=$state;Actions=@([pscustomobject]@{Execute=($env:DISPOSABLE_ROOT+'\\env\\Scripts\\python.exe');WorkingDirectory=$old;Arguments=$argsText});Principal=@{UserId='LOCAL SERVICE'}}
}
function New-ScheduledTaskPrincipal {}
function Register-ScheduledTask {}
function Unregister-ScheduledTask {}
function Stop-ScheduledTask { Set-Content "$env:ACTION_PATH.stop" 'stopped' }
function Start-ScheduledTask {param($TaskPath,$TaskName) if ($TaskName -eq 'TradeHum Remote Worker') { $global:restarted = $true } }
function Get-ScheduledTaskInfo { [pscustomobject]@{LastRunTime=Get-Date;LastTaskResult=[int]$env:REJECTED} }
function New-ScheduledTaskAction {param($Execute,$Argument,$WorkingDirectory) @{folder=$WorkingDirectory}}
function Set-ScheduledTask {param($TaskPath,$TaskName,$Action)
    if ($env:INTERRUPT -eq 'yes') {throw 'Simulated interruption before task commit'}
    Set-Content $env:ACTION_PATH $Action.folder -Encoding Ascii
}
& $env:UPDATE_SCRIPT -ActivateIdle:($env:ACTIVATE -eq 'yes')
"""
        return subprocess.run(['powershell.exe','-NoProfile','-Command',shell],capture_output=True,text=True,
            timeout=35,env={**{k:v for k,v in os.environ.items() if k.upper()!='PSMODULEPATH'},
                'DISPOSABLE_ROOT':str(self.root),'ACTION_PATH':str(self.action),
                'UPDATE_SCRIPT':str(self.script),'INTERRUPT':'yes' if interrupt else 'no',
                'ACTIVATE':'yes' if activate else 'no','REJECTED':str(int(rejected))})

    def test_idle_update_checks_identity_and_terminal_folders_before_restart(self):
        terminals=self.base/'terminals'/'occupied'
        terminals.mkdir(parents=True)
        self.assertIn('terminal directory',self.stage(activate=True).stderr)
        terminals.rmdir()
        self.assertIn('Could not verify',self.stage(activate=True,rejected=True).stderr)
        self.assertFalse(self.action.exists())
        self.assertFalse(self.action.with_suffix('.txt.stop').exists())
        result=self.stage(activate=True)
        self.assertEqual(result.returncode,0,result.stderr)
        self.assertIn('Worker task restarted',result.stdout)
        self.assertTrue(self.action.with_suffix('.txt.stop').exists())
        self.assertEqual(self.identity.read_bytes(),b'disposable-identity')

    def test_interrupted_stage_retry_rollback_and_repeat(self):
        result = self.stage(interrupt=True)
        self.assertIn('Simulated interruption',result.stderr)
        self.assertFalse(self.action.exists())
        result = self.stage()
        self.assertEqual(result.returncode,0,result.stderr)
        self.assertIn('next worker task start', result.stdout)
        self.assertIn('No PC reboot is required', result.stdout)
        self.assertNotIn('Worker task restarted', result.stdout)
        selected = Path(self.action.read_text().strip())
        self.assertEqual(choose(selected,self.root,lambda *_: True),selected)
        self.assertEqual(choose(selected,self.root,lambda *_: False),self.root)
        self.assertEqual((selected/'operations/remote_agent.py').read_text(),'VERSION = 2')
        self.assertEqual(self.stage().returncode,0)
        self.assertEqual(Path(self.action.read_text().strip()),selected)
        self.assertEqual(self.identity.read_bytes(),b'disposable-identity')

    def test_invalid_payload_leaves_original_selected(self):
        self.payload.write_bytes(b'incomplete file')
        self.assertIn('checksum mismatch',self.stage().stderr)
        self.assertFalse(self.action.exists())
        self.assertEqual(self.identity.read_bytes(),b'disposable-identity')
