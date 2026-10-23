"""Save owner-authorized manual coexistence; no connection or order operations."""
import json
from contextlib import ExitStack
from pathlib import Path

from trading_app.services.p2_demo_run import paths, draft
from trading_app.p2.demo.controller import seal, unseal
from trading_app.p2.demo.manual_exposure import POLICY
from trading_app.p2.shadow.inputs import fingerprint
from trading_app.p2.storage.journal import WriterLock, atomic_json, utcnow


def enable(root):
    p=paths(root)
    with ExitStack() as stack:
        for name in ('demo','quotes','process'):
            stack.enter_context(WriterLock(root/f'.secrets/p2/{name}.lock'))
        settings=draft(root);secret=p['key'].read_bytes()
        approval=unseal(p['approval'],secret)
        native=json.loads(p['ledger'].read_text())
        account=fingerprint([native['binding'],native['epoch']])
        if (approval.get('account_key')!=account or not account
                or approval['settings_digest']!=settings.digest
                or native['settings_digest']!=settings.digest):
            raise ValueError('P2_MANUAL_POLICY_BINDING_CHANGED')
        target=p['ledger'].with_suffix('.manual.json')
        value=dict(policy=POLICY,scope='owner_demo',account_key=account,
                   settings_digest=settings.digest)
        if target.exists():
            old=unseal(target,secret)
            if any(old.get(k)!=v for k,v in value.items()):
                raise ValueError('P2_MANUAL_POLICY_BINDING_CHANGED')
        else:
            atomic_json(target,seal(dict(value,approved_at=utcnow().isoformat()),secret))
    return dict(status='P2_MANUAL_COEXISTENCE_SAVED',orders_sent=0,
                risk_settings_changed=False,controller_started=False,
                interpretation='OBSERVE_EXPOSURE_ONLY_NEVER_MANAGE_MANUAL_TICKETS')


def main():
    print(json.dumps(enable(Path.cwd()),indent=2))


if __name__=='__main__':main()
