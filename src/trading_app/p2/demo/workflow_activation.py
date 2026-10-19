"""Read-only proposal, then explicit policy adoption while flat. Never sends orders."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path

from trading_app.p2.demo.concurrency import POLICY
from trading_app.p2.demo.controller import seal,unseal
from trading_app.p2.demo.group_reservations import TERMINAL
from trading_app.p2.demo.recovery_inspection import inspect_recovery,inventory
from trading_app.p2.shadow.inputs import fingerprint
from trading_app.p2.storage.journal import atomic_json,utcnow


def acceptance_ready(root):
    from trading_app.services.p2_workflow_acceptance import source_digest
    from trading_app.p2.demo.acceptance_matrix import summarize
    try:
        digest=source_digest(root)
        matrix=json.loads((root/'data/p2/reports/workflow_acceptance/report.json').read_text())
        week=json.loads((root/'data/p2/reports/workflow_week_acceptance/report.json').read_text())
        if (matrix.get('source_digest')!=digest or week.get('source_digest')!=digest or
                summarize(matrix.get('cases',[]))['status']!='OFFLINE_ACCEPTANCE_PASSED' or
                week.get('status')!='WEEK_SEQUENCE_CHECK_PASSED' or week.get('halted_rows')!=0 or
                not week.get('reviewed') or week.get('reviewed_passed')!=week.get('reviewed')):
            raise ValueError('P2_WORKFLOW_ACCEPTANCE_REQUIRED')
    except (OSError,ValueError,KeyError,TypeError,AttributeError) as error:
        # Missing/malformed local evidence must give the actionable instruction,
        # not the generic shadow-failure label used for unexpected exceptions.
        raise ValueError('P2_WORKFLOW_ACCEPTANCE_REQUIRED') from error


def prepare(source,settings,root,scratch,max_groups,clock=utcnow):
    from trading_app.services.p2_demo_run import paths,management_approved
    if type(max_groups) is not int or not 2<=max_groups<=10:
        raise ValueError('P2_WORKFLOW_GROUP_LIMIT_REQUIRED')
    p=paths(root);secret=p['key'].read_bytes()
    if not management_approved(p,settings,secret):raise ValueError('P2_MANAGEMENT_NOT_APPROVED')
    checked=inspect_recovery(source,settings,root,scratch,clock)
    if checked['status']!='P2_RECOVERY_INSPECTION_PASSED':
        return dict(status='P2_WORKFLOW_PREPARATION_BLOCKED',inspection=checked,orders_sent=0)
    approval=unseal(p['approval'],secret)
    value=dict(policy=POLICY,scope='owner_demo',account_key=approval['account_key'],
               settings_digest=settings.digest,gross_risk_limit_usd=settings.max_combined_risk_usd,
               max_groups=max_groups,linked_entries=True,group_ledger=p['ledger'].stem+'.groups.concurrent.json')
    return dict(status='P2_WORKFLOW_PROPOSAL_READY',proposal=value,proposal_digest=fingerprint(value),
                inspection=checked,lots_per_allocation=settings.lots_per_allocation,
                max_simultaneous_allocations=2*max_groups,orders_sent=0,orders_enabled=False,
                limits=['One linked child per original; no recursive add-ons',
                        'Complete fresh contracts and uniquely owned parents required',
                        'Gross account risk cap unchanged; no hedge risk discount'])


def adopt(source,settings,root,scratch,max_groups,approved_digest,clock=utcnow):
    """Publish a signed policy LAST; interruption cannot expose a half migration.

    Old journals/halt remain byte-identical. A separate generation is initialized
    from verified terminal reservations; the runtime selects it only after policy
    publication. Repeated adoption is idempotent and cannot overwrite active groups.
    The service owns demo/quotes locks across inspection and publication.
    """
    from trading_app.services.p2_demo_run import paths
    p=paths(root);policy=p['ledger'].with_name('concurrency_approval.json');secret=p['key'].read_bytes()
    expected=dict(policy=POLICY,scope='owner_demo',account_key=unseal(p['approval'],secret)['account_key'],
                  settings_digest=settings.digest,gross_risk_limit_usd=settings.max_combined_risk_usd,
                  max_groups=max_groups,linked_entries=True,group_ledger=p['ledger'].stem+'.groups.concurrent.json')
    if fingerprint(expected)!=approved_digest:raise ValueError('P2_WORKFLOW_PROPOSAL_NOT_APPROVED')
    if policy.exists():
        saved=unseal(policy,secret)
        if saved!=expected:raise ValueError('P2_WORKFLOW_POLICY_ALREADY_DIFFERENT')
        if not p['ledger'].with_name(expected['group_ledger']).exists():raise ValueError('P2_GROUP_MIGRATION_MISSING')
        return dict(status='P2_WORKFLOW_ALREADY_ADOPTED',orders_sent=0,orders_enabled=False)
    acceptance_ready(root)
    result=prepare(source,settings,root,scratch,max_groups,clock)
    if result['status']!='P2_WORKFLOW_PROPOSAL_READY':return result
    if result['proposal_digest']!=approved_digest:raise ValueError('P2_WORKFLOW_PROPOSAL_CHANGED')
    old=Path(scratch)/(p['ledger'].stem+'.groups.json')
    if not old.exists():raise ValueError('P2_WORKFLOW_RESERVATIONS_MISSING')
    state=json.loads(old.read_text());state=deepcopy(state)
    if any(l['state'] not in TERMINAL for g in state['groups'].values() for l in g['legs'].values()):
        raise ValueError('P2_WORKFLOW_MIGRATION_NOT_SETTLED')
    actual={name:hashlib.sha256(data).hexdigest() for name,data in inventory(p['ledger'].parent).items()}
    if actual!=result['inspection']['source_fingerprints']:raise ValueError('P2_WORKFLOW_SOURCE_CHANGED')
    state['binding'].update(max_groups=max_groups,independent_groups=True)
    destination=p['ledger'].with_name(expected['group_ledger'])
    atomic_json(destination,state)
    atomic_json(p['ledger'].with_name('concurrency_migration.json'),dict(at=clock().isoformat(),
        source_fingerprints=actual,proposal_digest=approved_digest,
        migrated_ledger_sha256=hashlib.sha256(destination.read_bytes()).hexdigest(),
        original_ledgers_preserved=True,halt_cleared=False))
    atomic_json(policy,seal(expected,secret))
    return dict(status='P2_WORKFLOW_ADOPTED',orders_sent=0,orders_enabled=False,
                max_groups=max_groups,halt_cleared=False,original_ledgers_preserved=True,
                interpretation='POLICY_SAVED_START_SEPARATELY_AFTER_RECOVERY')
