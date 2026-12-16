"""One-time deployment of reviewed broker settings. Never transfer account authority."""
import os
import re
import stat
import tempfile

from django.conf import settings
from django.db import transaction
from dotenv import dotenv_values

from worker_gateway.models import HostConnection
from . import account_configuration as config
from .automation import PRESET_FIELDS, validate_broker_policy
from .models import (AccountExecutionApproval, AccountRuntimeControl, BrokerAutomationPreset,
                     BrokerTerminalTemplate, LiveSignalRoute)
from .publisher_setup import COLLECTOR_SETTINGS, TELEGRAM_FIELDS
from .remote_agent import trusted_origin
from .services import _root


class TransferError(Exception):
    """Only fixed, non-sensitive operator messages may cross the SSH boundary."""


def require(condition, message):
    if not condition:
        raise TransferError(message)


def _validate_source(record, broker):
    from dataclasses import fields
    from trading_app.p2.demo.account_adapter import AccountFeatures, AccountSettings
    policy = record['policy']
    require(set(record) == {'server', 'renew', 'policy'} and type(record['renew']) is bool
            and set(policy) == set(PRESET_FIELDS) - {'origin'}, 'Unexpected policy fields.')
    details = policy['settings']
    require(set(details) == {f.name for f in fields(AccountSettings)}
            and set(details['features']) == {f.name for f in fields(AccountFeatures)},
            'Unexpected strategy fields.')
    checked = AccountSettings(**dict(details, features=AccountFeatures(**details['features'])))
    require(checked.digest == policy['settings_digest'] and checked.broker_name.casefold() == broker
            and record['server'] == checked.expected_server.casefold()
            and re.fullmatch(r'[a-z0-9][a-z0-9-]{0,119}', record['server']),
            'The broker, server scope or settings digest does not match.')
    from trading_app.p2.config import validate_providers
    providers = {int(k): v for k, v in policy['providers'].items()}
    validate_providers(providers)
    require({str(k): v for k, v in providers.items()} == policy['providers']
            and policy['version'] == 1 and policy['source_clock'] in ('utc', 'icmarkets-server')
            and type(policy['retention_days']) is int and 1 <= policy['retention_days'] <= 365,
            'Invalid source policy.')


def export_reviewed(broker):
    """Export only active owner-reviewed presets. The local URL and identities stay local."""
    records = {}
    rows = BrokerAutomationPreset.objects.filter(
        template__host__enabled=True, template__actor__is_active=True, template__actor__is_superuser=True,
        template__broker__in=(broker, '*'), actor__is_active=True, actor__is_superuser=True)
    for row in rows:
        if row.policy.get('settings', {}).get('broker_name', '').casefold() != broker:
            continue
        _root(row.actor)
        require(set(row.policy) == set(PRESET_FIELDS), 'Unexpected stored policy fields.')
        record = {'server': row.server, 'renew': row.renew_while_active,
                  'policy': {k: row.policy[k] for k in PRESET_FIELDS if k != 'origin'}}
        _validate_source(record, broker)
        require(records.setdefault(row.server, record) == record,
                'Source machines disagree. Review the broker settings before exporting.')
    require(records, 'No enabled owner-reviewed server policy for this broker.')
    return {'version': 1, 'broker': broker, 'records': [records[k] for k in sorted(records)],
            'runtime': runtime()}


def runtime():
    # Report parity separately. A transfer must never grant execution or broaden AI access.
    return {'native': settings.NATIVE_GRANTS_ENABLED, 'gateway': settings.WORKER_GATEWAY_ENABLED,
            'signals': settings.LIVE_SIGNALS_ENABLED, 'fallback': settings.SIGNAL_FALLBACK_MODE,
            'all_accounts': '*' in settings.SIGNAL_FALLBACK_ACCOUNTS,
            'model': settings.SIGNAL_FALLBACK_MODEL}


def _telegram(values, records):
    from trading_app.p2.config import load_recorder_settings
    require(set(values) == set(TELEGRAM_FIELDS) and all(
        isinstance(v, str) and v and v.isascii() and v.isprintable() and "'" not in v and '\\' not in v
        for v in values.values()), 'Expected only the five private Telegram fields.')
    aliases = config.parse(values['P2_CHANNELS'])
    require(all(type(i) is int for i in aliases.values()), 'Invalid channel mapping.')
    checked = load_recorder_settings(settings.BASE_DIR.parent, environ=values)
    for item in records:
        providers = item['policy']['providers']
        require(all(checked.providers.get(int(chat)) == name for chat, name in providers.items()),
                'Telegram channels differ from the reviewed policy.')
    # Single quoting preserves JSON identically in systemd and python-dotenv.
    return ''.join(f"{name}='{values[name]}'\n" for name in TELEGRAM_FIELDS).encode('ascii')


def _check_existing(path, values, gid):
    require(not path.is_symlink(), 'Refusing a linked collector settings file.')
    if not path.exists():
        return False
    info = path.stat()
    require(stat.S_ISREG(info.st_mode) and info.st_size <= 32768 and info.st_uid == os.geteuid()
            and info.st_gid == gid and stat.S_IMODE(info.st_mode) == 0o640,
            'Check ownership and access on the existing collector settings.')
    require(dict(dotenv_values(path, interpolate=False)) == values,
            'Existing collector settings differ. No credentials overwritten.')
    return True


def _publish(path, data, gid):
    # Link, never replace. A concurrent writer cannot have its credentials overwritten.
    with tempfile.NamedTemporaryFile(dir=path.parent) as stream:
        stream.write(data)
        stream.flush()
        os.fchown(stream.fileno(), -1, gid)
        os.fchmod(stream.fileno(), 0o640)
        os.fsync(stream.fileno())
        created = os.fstat(stream.fileno())
        os.link(stream.name, path)
        return created


def import_reviewed(actor, host, broker, raw, *, apply, path=COLLECTOR_SETTINGS, gid):
    """One server at a time. A check validates with the real worker but never writes a row."""
    _root(actor)
    require(settings.NOWPAYMENTS_ENVIRONMENT == 'sandbox', 'NOWPayments must remain in sandbox.')
    envelope = config.parse(raw)
    require(set(envelope) == {'data', 'digest'} and config.digest(envelope['data']) == envelope['digest'],
            'Invalid transfer checksum.')
    data = envelope['data']
    require(set(data) == {'source', 'telegram'}, 'Unexpected transfer fields.')
    source = data['source']
    require(set(source) == {'version', 'broker', 'records', 'runtime'} and source['version'] == 1
            and source['broker'] == broker and set(source['runtime']) == set(runtime()),
            'Wrong broker or transfer version.')
    records = source['records']
    require(isinstance(records, list) and records and len(records) == len({r['server'] for r in records}),
            'Missing or duplicate server scope.')
    for item in records:
        _validate_source(item, broker)
    values = data['telegram']
    content = _telegram(values, records)
    origin = settings.REMOTE_WORKER_ORIGIN
    trusted_origin(origin)
    created = None
    try:
        with transaction.atomic(durable=True):
            templates = BrokerTerminalTemplate.objects.filter(
                host__name=host, host__enabled=True, broker__in=(broker, '*'),
                actor__is_active=True, actor__is_superuser=True)
            if apply:
                templates = templates.select_for_update()
            template = templates.filter(broker=broker).first() or templates.filter(broker='*').first()
            require(template and HostConnection.objects.filter(host_id=template.host_id, worker__active=True).exists(),
                    'The destination needs a paired worker and an approved broker template.')
            existing = _check_existing(path, values, gid)
            require(all(os.environ.get(k, v) == v for k, v in values.items()),
                    'Process settings override the collector file. No settings changed.')
            pending = []
            for item in records:
                policy = dict(item['policy'], origin=origin)
                validate_broker_policy(actor, template.pk, config.encoded(policy))
                row = BrokerAutomationPreset.objects.filter(template=template, server=item['server']).first()
                if row:
                    require(row.policy == policy and row.renew_while_active == item['renew']
                            and row.actor.is_active and row.actor.is_superuser,
                            'Destination policy differs. No settings overwritten.')
                else:
                    pending.append((item, policy))
            if pending or not existing:
                require(not AccountRuntimeControl.objects.exclude(desired='stopped').exists()
                        and not AccountExecutionApproval.objects.filter(enabled=True).exists()
                        and not LiveSignalRoute.objects.filter(enabled=True).exists(),
                        'Active trading or signal routes detected. No changes made.')
                require(not BrokerAutomationPreset.objects.filter(template=template).exclude(
                    server__in=[r['server'] for r in records]).exists(),
                    'Another destination policy could change the match. Review it first.')
            if apply:
                for item, policy in pending:
                    # Keep the source server scope even on a dedicated broker template.
                    # A generic upload here would silently turn that scope into "*".
                    BrokerAutomationPreset.objects.create(template=template, actor=actor, server=item['server'],
                        policy=policy, renew_while_active=item['renew'])
                if not existing:
                    created = _publish(path, content, gid)
    except Exception:
        if created and path.exists() and os.path.samestat(path.lstat(), created):
            path.unlink()
        raise
    return {'status': 'applied' if apply else 'checked', 'policies': len(records),
            'new_policies': len(pending), 'new_telegram_file': not existing,
            'runtime_differences': sorted(k for k, v in runtime().items() if source['runtime'][k] != v),
            'payment': 'sandbox'}
