"""Staged count-only policy; adoption on next session preserves all exposure."""
from copy import deepcopy
import json

from trading_app.p2.demo.controller import seal, unseal
from trading_app.p2.shadow.inputs import fingerprint
from trading_app.p2.storage.journal import WriterLock, atomic_json, utcnow

POLICY = 'EQUITY_RISK_GROUP_CAPACITY_V1'


def stage(root):
    """Only write a new sidecar. A running controller never reads this file."""
    from trading_app.services.p2_demo_run import paths, draft
    p=paths(root);secret=p['key'].read_bytes();settings=draft(root)
    base=unseal(p['ledger'].with_name('concurrency_approval.json'),secret)
    native=json.loads(p['ledger'].read_text())
    account=fingerprint([native['binding'],native['epoch']])
    if (base.get('account_key')!=account or base.get('settings_digest')!=settings.digest
            or base.get('policy')!='INDEPENDENT_GROUPS_V1' or base.get('max_groups',0)<2):
        raise ValueError('P2_CAPACITY_APPROVAL_INVALID')
    value=dict(policy=POLICY,account_key=account,settings_digest=settings.digest,
               concurrency_digest=fingerprint(base),scope='owner_demo',max_groups=None)
    path=p['ledger'].with_name('group_capacity_approval.json')
    with WriterLock(path.with_suffix('.lock')):
        if path.exists():
            if unseal(path,secret)!=value:raise ValueError('P2_CAPACITY_APPROVAL_CHANGED')
        else:atomic_json(path,seal(value,secret))
    return dict(status='P2_GROUP_COUNT_REMOVAL_STAGED',effective='NEXT_SESSION',
                controller_restarted=False,orders_sent=0,risk_settings_changed=False)


def configure_capacity(broker,base_path,secret):
    path=base_path.with_name('group_capacity_approval.json')
    if not path.exists():return
    value=unseal(path,secret)
    expected=dict(policy=POLICY,account_key=broker.account_key(),settings_digest=broker.settings.digest,
                  concurrency_digest=fingerprint(unseal(base_path,secret)),scope='owner_demo',max_groups=None)
    if value!=expected:raise ValueError('P2_CAPACITY_APPROVAL_INVALID')
    base=unseal(base_path,secret)
    old=broker.path.with_name(base.get('group_ledger') or broker.path.stem+'.groups.json')
    destination=broker.path.with_name(broker.path.stem+'.groups.equity.json')
    # Session owns the demo/process locks. Copy the latest reservations, including
    # open, pending and unknown legs; removing a count cap is never a risk reset.
    with WriterLock(old.with_suffix('.lock')), WriterLock(destination.with_suffix('.lock')):
        state=json.loads(old.read_text());binding=deepcopy(state['binding'])
        if (binding['account_key']!=broker.account_key() or binding['settings_digest']!=broker.settings.digest
                or not binding.get('independent_groups')):raise ValueError('P2_CAPACITY_LEDGER_MISMATCH')
        binding['max_groups']=None
        if destination.exists():
            if json.loads(destination.read_text())['binding']!=binding:raise ValueError('P2_CAPACITY_LEDGER_MISMATCH')
        else:
            state['binding']=binding
            atomic_json(destination,state)
            atomic_json(destination.with_suffix('.migration.json'),dict(policy=POLICY,
                at=utcnow().isoformat(),source=old.name,original_preserved=True,orders_sent=0))
    previous_guard=broker.concurrency_guard
    def guard():
        previous_guard()
        if unseal(path,secret)!=expected or not broker.group_count_unlimited or broker.group_reservation_path!=destination:
            raise ValueError('P2_CAPACITY_APPROVAL_CHANGED')
    broker.group_count_unlimited=True
    broker.group_reservation_path=destination
    broker.concurrency_guard=guard
