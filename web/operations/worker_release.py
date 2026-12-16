"""Generate the operator's PowerShell setup command from independently trusted release metadata."""
from base64 import b64encode
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import re
from ssl import PEM_cert_to_DER_cert
from zipfile import BadZipFile, ZIP_DEFLATED, ZipFile, ZipInfo

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import transaction
from .remote_agent import trusted_origin


def current_release():
    if not settings.WORKER_RELEASE_DIR:
        raise ValidationError('Publish a Windows worker release first.')
    folder = Path(settings.WORKER_RELEASE_DIR)
    try:
        digest = (folder / 'current.sha256').read_text(encoding='ascii').strip()
        if re.fullmatch('[a-f0-9]{64}', digest):
            path = folder / (digest + '.zip')
            if path.is_file():
                return digest, path
    except (OSError, UnicodeError):
        pass
    raise ValidationError('The Windows worker release is unavailable.')


def reviewed_templates():
    from .models import BrokerTerminalTemplate
    _, path = current_release()
    try:
        with ZipFile(path) as release:
            build = release.read('terminal.sha256').decode('ascii').strip()
            size = release.getinfo('broker/terminal64.exe').file_size
    except (BadZipFile, OSError, UnicodeError, KeyError):
        raise ValidationError('The release has an invalid broker template.') from None
    return BrokerTerminalTemplate.objects.filter(sha256=build, size=size,
        host__enabled=True, actor__is_active=True, actor__is_superuser=True)


def compatible_presets():
    from .models import BrokerAutomationPreset
    return BrokerAutomationPreset.objects.filter(template__in=reviewed_templates(),
        actor__is_active=True, actor__is_superuser=True).select_related('template__host')


def inherit_main_configuration(host):
    """Enable only the broker scopes reviewed on the configured reference machine."""
    source = settings.WORKER_REFERENCE_HOST
    if not source or source == host.name:
        return
    from .remote_hosts import pin_template
    for template in reviewed_templates().filter(host__name=source).select_related('actor'):
        pin_template(template.actor, host, template.broker, template.sha256, template.size)
    for preset in compatible_presets().filter(template__host__name=source).select_related('actor'):
        apply_reviewed_preset(preset.actor, host.pk, preset.pk)


@transaction.atomic
def apply_reviewed_preset(actor, host_id, preset_id):
    from .automation import install_broker_policy, validate_broker_policy
    from .models import WorkerHost, BrokerAutomationPreset
    from .remote_hosts import pin_template
    from .services import _root
    _root(actor)
    host = WorkerHost.objects.select_for_update().get(pk=host_id, enabled=True)
    source = compatible_presets().filter(pk=preset_id).exclude(template__host=host).first()
    if source is None:
        raise ValidationError('Choose a reviewed preset matching the published terminal build on another machine.')
    broker = source.policy.get('settings', {}).get('broker_name', '').casefold()
    target_scope = (source.policy['settings']['expected_server'].casefold()
                    if source.template.broker == '*' and broker != '*' else '*')
    # A deployed server-family policy may sit on a dedicated broker template.
    # Preserve its explicit scope when copying to a newly paired host.
    exact = (source.server != '*' and source.template.broker == broker and broker != '*'
             and source.server == source.policy['settings'].get('expected_server', '').casefold())
    if target_scope != source.server and not exact:
        raise ValidationError('This preset requires a separately reviewed server scope.')
    template = pin_template(actor, host, source.template.broker, source.template.sha256, source.template.size)
    policy = {**source.policy, 'origin':settings.REMOTE_WORKER_ORIGIN}
    existing = BrokerAutomationPreset.objects.filter(template=template, server=source.server).first()
    if existing:
        if existing.policy != policy or existing.renew_while_active != source.renew_while_active:
            raise ValidationError('This machine has a different policy for that server. Review it before making changes.')
        return existing
    if exact:
        validate_broker_policy(actor, template.pk, json.dumps(policy))
        return BrokerAutomationPreset.objects.create(template=template, server=source.server,
            actor=actor, policy=policy, renew_while_active=source.renew_while_active)
    return install_broker_policy(actor, template.pk, json.dumps(policy), renew=source.renew_while_active)


def release_configuration():
    digest, _ = current_release()
    try:
        origin = trusted_origin(settings.REMOTE_WORKER_ORIGIN).geturl().rstrip('/')
        ca = ''
        if settings.WORKER_RELEASE_CA:
            pem = Path(settings.WORKER_RELEASE_CA).read_text(encoding='ascii').strip()
            # Only publish a single public certificate; reject mixed PEM or key files.
            if pem.count('-----BEGIN') != 1 or pem.count('-----END') != 1:
                raise ValueError
            PEM_cert_to_DER_cert(pem)
            ca = b64encode(pem.encode('ascii')).decode('ascii')
    except (OSError, ValueError):
        raise ValidationError('Check the gateway origin and its public trust certificate.') from None
    return [origin, digest, ca]


def pairing_installer(config=None):
    # Reproducible across the web and gateway processes. The owner command
    # verifies this exact byte stream before it extracts any executable code.
    archive = BytesIO()
    with ZipFile(archive, 'w') as bundle:
        for name in ('worker_download.py', 'Start TradeHum.cmd', 'Setup.ps1', 'deployment.json'):
            entry = ZipInfo(name)
            entry.create_system = 0
            if name == 'deployment.json':
                content = json.dumps(config or release_configuration())
            else:
                content = Path(__file__).with_name(name).read_text(encoding='utf-8')
                if name.endswith(('.cmd', '.ps1')):
                    content = content.replace('\n', '\r\n')
            bundle.writestr(entry, content)
    return archive.getvalue()


UPDATE_SALT = 'tradehum.idle-update.v1'


def _idle_worker(host_id):
    from worker_gateway.models import HostConnection
    return HostConnection.objects.filter(
        host_id=host_id, worker__active=True, host__enabled=True, host__draining=True,
        host__slots__isnull=True, host__bookings__isnull=True,
    ).values_list('worker_id', flat=True).first()


def authorize_update(host_id, token, digest):
    from django.core import signing
    from worker_gateway.security import Rejected
    try:
        binding = signing.loads(token, salt=UPDATE_SALT, max_age=600)
    except signing.BadSignature:
        binding = None
    if binding and binding[:2] == [str(host_id), digest]:
        worker = _idle_worker(host_id)
        if worker and binding[2] == str(worker):
            return
    raise Rejected('UPDATE_NOT_AUTHORIZED', 403)


def setup_command(actor, host=None):
    """One paste. Updates cannot pair a machine or authorize trading."""
    from django.core import signing
    from .services import _root
    _root(actor)
    config = release_configuration()
    origin, digest, ca = config
    if not re.fullmatch(r'https://(?:[a-zA-Z0-9.-]+|\[[0-9a-fA-F:]+\])(?::[0-9]+)?', origin):
        raise ValidationError('Check the worker gateway address.')
    expected = sha256(pairing_installer(config)).hexdigest()
    command = [
        "$ErrorActionPreference='Stop'",
        "if (-not ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) { throw 'Run Windows PowerShell as administrator.' }",
        "$d=Join-Path $env:TEMP ('TradeHum-'+[guid]::NewGuid())",
        "New-Item -ItemType Directory -Path $d | Out-Null",
        "try { $z=Join-Path $d 'setup.zip'",
    ]
    if ca:
        command += ["$ca=Join-Path $d 'trust.pem'",
                    f"[IO.File]::WriteAllBytes($ca,[Convert]::FromBase64String('{ca}'))"]
    # Our private LAN CA has no public revocation service. Schannel still
    # verifies the trusted chain, hostname and any available revocation data.
    trust = '--cacert $ca --ssl-revoke-best-effort ' if ca else ''
    command += [
        f"curl.exe -q --noproxy '*' --fail --show-error --silent --connect-timeout 15 --max-time 60 {trust}--output $z '{origin}/setup/windows/'",
        "if ($LASTEXITCODE) { throw 'Cannot download setup. Check the gateway address and certificate.' }",
        f"if ((Get-FileHash -LiteralPath $z -Algorithm SHA256).Hash -ne '{expected}') {{ throw 'Setup changed. Get a fresh command.' }}",
        'Expand-Archive -LiteralPath $z -DestinationPath $d',
    ]
    invoke = r'& "$env:SystemRoot\System32\WindowsPowerShell\v1.0\powershell.exe" -NoProfile -ExecutionPolicy RemoteSigned -File "$d\Setup.ps1"'
    if host is not None:
        worker = _idle_worker(host.pk)
        if not worker:
            raise ValidationError('Pause new assignments and wait until no terminals, reservations or cleanups remain.')
        token = signing.dumps([str(host.pk), digest, str(worker)], salt=UPDATE_SALT)
        invoke = f"'{host.pk}.{token}' | " + invoke + ' -Update'
    command += [invoke, "if ($LASTEXITCODE) { throw 'TradeHum setup stopped. See the message above.' }"]
    return "& { " + '; '.join(command) + " } finally { Remove-Item -LiteralPath $d -Recurse -Force } }"


def installation_command():
    script = Path(__file__).with_name('worker_download.py').read_text(encoding='utf-8')
    # Base64 configuration avoids interpolating deployment input as PowerShell syntax.
    config = b64encode(json.dumps(release_configuration()).encode()).decode('ascii')
    return ("& {\n$setup = Join-Path $env:TEMP ('tradehum-' + [guid]::NewGuid() + '.py')\n"
            "@'\n" + script.rstrip() + "\n'@ | Set-Content -LiteralPath $setup -Encoding UTF8\n"
            "try {\n$py = (Get-ItemProperty -LiteralPath "
            "'HKLM:\\SOFTWARE\\Python\\PythonCore\\3.13\\InstallPath' -ErrorAction SilentlyContinue).ExecutablePath\n"
            "if ($py) { & $py $setup " + config + " } else { py -3.13 $setup " + config + " }\n"
            "if ($LASTEXITCODE) { throw 'Windows worker setup failed. See the message above.' }\n"
            "} finally { Remove-Item -LiteralPath $setup }\n}")

def update_kit(actor, host):
    """Export reviewed worker code for the existing service identity."""
    from hashlib import file_digest, sha256
    from worker_gateway.models import HostConnection
    from .services import _root
    _root(actor)
    if not HostConnection.objects.filter(host=host,worker__active=True).exists():
        raise ValidationError('Choose an enrolled Windows worker.')
    digest, path = current_release()
    output = BytesIO()
    with path.open('rb') as source:
        if file_digest(source, 'sha256').hexdigest() != digest:
            raise ValidationError('Published release checksum mismatch.')
        source.seek(0)
        try:
            archive = ZipFile(source)
        except BadZipFile:
            raise ValidationError('The published worker archive is unreadable.') from None
        with archive as release, ZipFile(output,'w',ZIP_DEFLATED) as kit:
            try:
                for name in ('Update-Worker.ps1','worker_boot.py'):
                    kit.writestr(name,release.read(name))
                payload = release.read('windows-worker.zip')
            except KeyError:
                raise ValidationError('Publish a worker release that supports upgrades.') from None
            kit.writestr('windows-worker.zip',payload)
            kit.writestr('update.json', json.dumps(dict(host=str(host.pk),digest=digest,payload=sha256(payload).hexdigest())))
    return output.getvalue()
