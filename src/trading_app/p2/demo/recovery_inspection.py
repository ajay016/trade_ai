"""Run the real recovery checks against disposable local journals, never arm trading."""
import hashlib
from pathlib import Path

from trading_app.p2.demo.native_broker import NativeBroker
from trading_app.p2.demo.run_control import recover_halt
from trading_app.p2.storage.journal import utcnow
from trading_app.services.p2_demo_shadow import safe_code


class ReadOnlyModule:
    """Defence in depth: even an accidental submission path cannot send."""
    def __init__(self, module):
        self.module = module

    def __getattr__(self, name):
        if name in {'order_send', 'order_check'}:
            raise ValueError('P2_RECOVERY_INSPECTION_SUBMISSION_FORBIDDEN')
        return getattr(self.module, name)


class AcceptanceModule(ReadOnlyModule):
    """Keep an account's MT5 connection observable during a no-order acceptance run."""
    def __init__(self, module, hold):
        super().__init__(module)
        self.hold = hold

    def __getattr__(self, name):
        if name in {'order_send', 'order_check'}:
            def guarded(*args, **kwargs):
                try:
                    self.hold.stat()
                except FileNotFoundError:
                    return getattr(self.module, name)(*args, **kwargs)
                raise ValueError('PRODUCT_ACCEPTANCE_ORDERS_BLOCKED')
            return guarded
        return getattr(self.module, name)


def inventory(directory):
    # All recovery sidecars share this account directory. Reject links rather
    # than copying a journal whose provenance escapes the locked source folder.
    result = {}
    for path in directory.iterdir():
        if path.is_symlink():
            raise ValueError('P2_RECOVERY_INSPECTION_LINKED_SOURCE')
        if path.is_file() and path.suffix in {'.json', '.stop'}:
            result[path.name] = path.read_bytes()
    return result


def inspect_recovery(source, settings, root, scratch, clock=utcnow, *, allow_owned_open=False):
    from trading_app.services.p2_demo_run import paths, pending_approved
    p = paths(root)
    report = dict(status='P2_RECOVERY_INSPECTION_BLOCKED', checked_at=clock().isoformat(),
                  orders_enabled=False, orders_sent_this_command=0, halt_cleared=False,
                  restart_check_would_pass=False, source_state_unchanged=False,
                  interpretation='INSPECTION_ONLY_NOT_RESTART_AUTHORIZATION')
    before = None
    original_module = None
    try:
        before = inventory(p['ledger'].parent)
        if not all(p[k].name in before for k in ('ledger', 'engine', 'approval')):
            raise ValueError('P2_RECOVERY_INSPECTION_SOURCE_MISSING')
        scratch = Path(scratch)
        scratch.mkdir(parents=True, exist_ok=True)
        for name, content in before.items():
            (scratch/name).write_bytes(content)
        report['saved_halt_present'] = p['engine'].with_suffix('.stop').exists()
        # Hashes prove the snapshot used, without exporting journal/account contents.
        report['source_fingerprints'] = {name: hashlib.sha256(v).hexdigest() for name,v in before.items()}
        secret = p['key'].read_bytes()
        copied = {k: scratch/v.name for k,v in p.items()}
        source.initialize()
        original_module = source.module
        source.module = ReadOnlyModule(original_module)
        broker = NativeBroker(source, settings, copied['ledger'], copied['engine'], secret,
                              clock=clock, pending_enabled=pending_approved(copied, settings, secret))
        from trading_app.p2.demo.concurrency import configure
        configure(broker,scratch/'concurrency_approval.json',secret)
        # Preserve current exposure counts even if a later evidence/protection
        # check blocks. None means unknown, never a flat account.
        positions, orders = source.module.positions_get(), source.module.orders_get()
        if positions is None or orders is None:
            raise ValueError('P2_DEMO_EXPOSURE_UNKNOWN')
        report.update(open_position_count=len(positions), pending_order_count=len(orders),
                      positions_without_sl=sum(float(position.sl)==0 for position in positions))
        if allow_owned_open and (positions or orders):
            # Policy migration only: keep every existing request and server stop.
            # This must not clear a halt or retire/resubmit any live allocation.
            from trading_app.p2.demo.controller import bind_consent
            from trading_app.p2.demo.engine import Engine
            from trading_app.p2.demo.native_groups import NativeGroups
            bind_consent(copied['approval'], settings, secret, broker)
            native=broker.reconcile()
            facts=broker.snapshot(require_fresh_quote=False)
            engine=Engine(copied['engine'],settings,clock).reconcile(broker,monitoring=True)
            if (any(r['state'] not in ('OPEN_PAIR','OPEN_PARTIAL','PENDING_PAIR','SETTLED')
                    for r in engine['signals'].values())
                    or any(a['status'] not in ('FILLED','PENDING','CLOSED','CANCELED','EXPIRED','REJECTED')
                           for a in native['attempts'].values())):
                raise ValueError('P2_SETTINGS_OPEN_EXPOSURE_UNRESOLVED')
            adapter=NativeGroups(broker)
            if adapter.sync()['status']!='RECONCILED':
                raise ValueError('P2_SETTINGS_OPEN_EXPOSURE_UNRESOLVED')
            if any(l['state'] not in ('OPEN','PENDING','CLOSED','CANCELLED','REJECTED')
                   for g in adapter.store().read()['groups'].values() for l in g['legs'].values()):
                raise ValueError('P2_SETTINGS_OPEN_EXPOSURE_UNRESOLVED')
            checked=dict(facts,tracked_attempts=len(native['attempts']),recovered_partial_pairs=0)
            report.update(open_positions_preserved=True,
                          interpretation='OWNED_EXPOSURE_VERIFIED_POLICY_MIGRATION_ONLY')
        else:
            checked = recover_halt(broker, settings, copied['approval'], secret,
                                   scratch/'inspection_result.json', clock)
        report.update({k:checked[k] for k in ('balance_usd','equity_usd','realized_net_usd',
                                             'tracked_attempts','recovered_partial_pairs')})
        report.update(status='P2_RECOVERY_INSPECTION_PASSED',
                      restart_check_would_pass=not report.get('open_positions_preserved',False))
    except Exception as error:
        report['error'] = safe_code(error)
    finally:
        if original_module is not None:
            source.module = original_module
        try:
            source.close()
        except Exception:
            report.update(status='P2_RECOVERY_INSPECTION_BLOCKED', restart_check_would_pass=False,
                          error='P2_RECOVERY_INSPECTION_DISCONNECT_FAILED')
        if before is not None:
            try:
                report['source_state_unchanged'] = inventory(p['ledger'].parent) == before
            except Exception:
                report['source_state_unchanged'] = False
            if not report['source_state_unchanged']:
                report.update(status='P2_RECOVERY_INSPECTION_BLOCKED', restart_check_would_pass=False,
                              error='P2_RECOVERY_INSPECTION_SOURCE_CHANGED')
    return report
