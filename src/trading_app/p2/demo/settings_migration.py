"""Owner-directed flat-account sizing migration; never submits or clears a halt."""
from dataclasses import asdict, replace
import json

from trading_app.p2.demo.controller import seal, unseal
from trading_app.p2.demo.recovery_inspection import inventory, inspect_recovery
from trading_app.p2.demo.workflow_activation import acceptance_ready
from trading_app.p2.storage.journal import atomic_json, utcnow, encode


def transaction_path(root):
    return root/'data/p2/demo/settings_migration.json'


def guard(root):
    p = transaction_path(root)
    if p.exists() and json.loads(p.read_text())['value']['state'] == 'APPLYING':
        raise ValueError('P2_SETTINGS_MIGRATION_INTERRUPTED')


def rollback(root, secret):
    """Recover an interrupted publication, rejecting any external file changes.

    Called under demo/quote locks BEFORE loading settings. The signed transaction
    is also the exact pre-change backup; paths cannot escape the repository.
    """
    p = transaction_path(root)
    if not p.exists(): return
    value = unseal(p, secret)
    if value['state'] != 'APPLYING': return
    for item in value['files']:
        target = (root/item['path']).resolve()
        if not target.is_relative_to(root.resolve()) or target.is_symlink():
            raise ValueError('P2_SETTINGS_MIGRATION_PATH')
        current = target.read_text(encoding='utf-8') if target.exists() else None
        if current not in (item['before'], item['after']):
            raise ValueError('P2_SETTINGS_MIGRATION_EXTERNAL_CHANGE')
    for item in value['files']:
        target = root/item['path']
        if item['before'] is None: target.unlink(missing_ok=True)
        else: atomic_json(target, json.loads(item['before']))
    atomic_json(p, seal(dict(value, state='ROLLED_BACK'), secret))


def migrate(source, old, root, scratch, lots, max_groups, clock=utcnow, *, stop_policy=None):
    from trading_app.services.p2_demo_run import paths, pending_approved, management_approved, stop_cap_approved, replacement_mode
    from trading_app.p2.demo.concurrency import POLICY
    from trading_app.p2.demo.group_reservations import TERMINAL
    from trading_app.p2.demo.equity_sizing import POLICY as EQUITY_POLICY, DISTANCE_RISK, risk_limit
    from trading_app.p2.demo.equity_stop import POLICY as EQUITY_STOP
    p = paths(root); secret = p['key'].read_bytes()
    # This release implements the owner's exact request, not a risk-setting editor.
    if lots not in ('0.02',EQUITY_POLICY) or max_groups != 2:
        raise ValueError('P2_SETTINGS_MIGRATION_UNSUPPORTED_REQUEST')
    if stop_policy is not None and (stop_policy!=EQUITY_STOP or lots!=EQUITY_POLICY):
        raise ValueError('P2_SETTINGS_MIGRATION_UNSUPPORTED_REQUEST')
    proposal_path = root/'data/p2/demo/settings.proposed.json'
    proposal_bytes = proposal_path.read_bytes()
    saved_proposal = json.loads(proposal_bytes)
    if saved_proposal['settings_digest'] != old.digest or saved_proposal['proposal'] != asdict(old):
        raise ValueError('P2_SETTINGS_SOURCE_CHANGED')
    approval = unseal(p['approval'], secret)
    if approval['settings_digest'] != old.digest or approval['settings'] != asdict(old):
        raise ValueError('P2_DEMO_APPROVAL_INVALID')
    policy = p['ledger'].with_name('concurrency_approval.json')
    revised = replace(old, lots_per_allocation=lots,
                      max_combined_risk_usd=(stop_policy or DISTANCE_RISK) if lots==EQUITY_POLICY else old.max_combined_risk_usd)
    if old == revised and policy.exists():
        value = unseal(policy, secret)
        if (value.get('settings_digest') == old.digest and value.get('max_groups') == max_groups
                and value.get('linked_entries') is True):
            return dict(status='P2_SETTINGS_ALREADY_APPLIED', lots_per_allocation=lots, orders_sent=0)
        raise ValueError('P2_SETTINGS_EXISTING_POLICY_DIFFERS')
    acceptance_ready(root)
    pending_approved(p, old, secret); stop_cap_approved(p, old, secret); replacement_mode(p, old, secret)
    if not management_approved(p, old, secret): raise ValueError('P2_MANAGEMENT_NOT_APPROVED')
    previous_policy = unseal(policy,secret) if policy.exists() else None
    if previous_policy:
        if (lots!=EQUITY_POLICY or previous_policy.get('settings_digest')!=old.digest
                or previous_policy.get('max_groups')!=max_groups
                or previous_policy.get('account_key')!=approval['account_key']
                or previous_policy.get('linked_entries') is not True
                or previous_policy.get('group_ledger') not in (None,p['ledger'].stem+'.groups.concurrent.json')):
            raise ValueError('P2_SETTINGS_EXISTING_POLICY_DIFFERS')
    before = inventory(p['ledger'].parent)
    allow_owned_open = stop_policy==EQUITY_STOP and lots==old.lots_per_allocation==EQUITY_POLICY
    checked = inspect_recovery(source, old, root, scratch, clock, allow_owned_open=allow_owned_open)
    if checked['status'] != 'P2_RECOVERY_INSPECTION_PASSED':
        return dict(status='P2_SETTINGS_MIGRATION_BLOCKED', inspection=checked, orders_sent=0)
    if inventory(p['ledger'].parent) != before or proposal_path.read_bytes() != proposal_bytes:
        raise ValueError('P2_SETTINGS_SOURCE_CHANGED')
    files = []
    def change(target, value):
        files.append(dict(path=target.relative_to(root).as_posix(),
                          before=target.read_text(encoding='utf-8') if target.exists() else None,
                          after=encode(value).decode('utf-8')))
    # Only top-level bindings change. Original requests, client keys, volumes,
    # epoch, accounting anchors and message decisions are never rewritten.
    for key in ('ledger', 'engine'):
        value = json.loads((scratch/p[key].name).read_text())
        if value['settings_digest'] != old.digest: raise ValueError('P2_SETTINGS_SOURCE_CHANGED')
        value['settings_digest'] = revised.digest
        if key == 'engine':
            original = json.loads(p[key].read_text())
            value['halted'] = original['halted']
            if 'halt_reason' in original: value['halt_reason'] = original['halt_reason']
        change(p[key], value)
    for name in before:
        target = p['ledger'].parent/name
        if name == p['ledger'].with_suffix('.management.json').name:
            value = json.loads((scratch/name).read_text())
            if value['settings_digest'] != old.digest: raise ValueError('P2_SETTINGS_SOURCE_CHANGED')
            value['settings_digest'] = revised.digest
            change(target, value)
        elif name.startswith(p['ledger'].stem+'.workflow-'):
            value = json.loads(before[name])
            if value['binding'][1] != old.digest: raise ValueError('P2_SETTINGS_SOURCE_CHANGED')
            value['binding'][1] = revised.digest
            change(target, value)
        elif name == p['ledger'].with_suffix('.provisional.json').name:
            value = json.loads(before[name])
            if value['settings_digest'] != old.digest: raise ValueError('P2_SETTINGS_SOURCE_CHANGED')
            value['settings_digest'] = revised.digest
            change(target,value)
    for key in ('approval','pending_approval','management_approval','stop_cap_approval','replacement_approval'):
        if not p[key].exists(): continue
        value = unseal(p[key], secret)
        if value['settings_digest'] != old.digest: raise ValueError('P2_SETTINGS_SOURCE_CHANGED')
        value.update(settings_digest=revised.digest)
        if key == 'approval':
            value.update(settings=asdict(revised),previous_settings_digest=old.digest,sizing_changed_at=clock().isoformat())
        change(p[key], seal(value, secret))
    old_group_name = (previous_policy or {}).get('group_ledger') or p['ledger'].stem+'.groups.json'
    groups = json.loads((scratch/old_group_name).read_text())
    allowed_states = TERMINAL | {'OPEN','PENDING'} if checked.get('open_positions_preserved') else TERMINAL
    if any(l['state'] not in allowed_states for g in groups['groups'].values() for l in g['legs'].values()):
        raise ValueError('P2_SETTINGS_GROUPS_NOT_SETTLED')
    groups['binding'].update(settings_digest=revised.digest,max_groups=max_groups,independent_groups=True,
                             risk_limit=risk_limit(revised))
    if lots==EQUITY_POLICY:
        groups['binding']['margin_limit']=None  # Use current broker funding, not the historical $100 anchor.
    group_name=p['ledger'].stem+'.groups.concurrent.json'
    change(p['ledger'].with_name(group_name), groups)
    change(policy, seal(dict(policy=POLICY,scope='owner_demo',account_key=approval['account_key'],
        settings_digest=revised.digest,gross_risk_limit_usd=revised.max_combined_risk_usd,
        max_groups=max_groups,linked_entries=True,group_ledger=group_name),secret))
    proposal=json.loads(proposal_path.read_text())
    change(proposal_path,dict(proposal,proposal=asdict(revised),settings_digest=revised.digest,orders_enabled=False))
    # Persist the fence and exact backups before any binding changes. A crash
    # cannot start a mixed configuration; the same command restores then retries.
    transaction=dict(state='APPLYING',at=clock().isoformat(),old_digest=old.digest,
                     new_digest=revised.digest,files=files)
    atomic_json(transaction_path(root),seal(transaction,secret))
    for item in files: atomic_json(root/item['path'],json.loads(item['after']))
    atomic_json(transaction_path(root),seal(dict(transaction,state='COMMITTED'),secret))
    return dict(status='P2_SETTINGS_APPLIED',lots_per_allocation=lots,
                total_lots_per_signal='TWICE_EQUITY_TIER' if lots==EQUITY_POLICY else '0.04',
                max_groups=max_groups,max_combined_risk_usd=revised.max_combined_risk_usd,
                settings_digest=revised.digest,orders_sent=0,orders_enabled=False,halt_cleared=False,
                inspection=checked,interpretation='CONFIGURED_START_SEPARATELY_AFTER_RECOVERY')
