"""Acceptance-only native reply loss. Never installed in operational workers."""
import json
from pathlib import Path
import sys


def main():
    lose_replies = '--lose-replies' in sys.argv
    if lose_replies: sys.argv.remove('--lose-replies')
    lose_pending = '--lose-pending-replies' in sys.argv
    if lose_pending: sys.argv.remove('--lose-pending-replies')
    from trading_app.p2.demo.account_launcher import load_config
    path = Path(sys.argv[sys.argv.index('--config')+1]).resolve()
    root = Path(__file__).resolve().parents[2] / 'data/product_platform/acceptance'
    if not path.is_relative_to(root.resolve()) or not path.parts[len(root.parts)].startswith('acceptance_demo_'):
        raise RuntimeError('Isolated acceptance configuration required')
    cfg = load_config(path)
    if cfg.binding.environment != 'demo':
        raise RuntimeError('Demo only')
    import MetaTrader5 as mt5
    original = mt5.order_send
    account_info = mt5.account_info
    outage = path.with_suffix('.read-outage.json')
    def read_account():
        import time
        if outage.exists() and time.time() < json.loads(outage.read_text())['until']:
            return None
        return account_info()
    mt5.account_info = read_account
    faults = path.with_suffix('.reply-loss.json')
    def send(request):
        state = json.loads(faults.read_text()) if faults.exists() else {}
        kind = ('entry' if request['action'] == mt5.TRADE_ACTION_DEAL and not request.get('position')
                else 'close' if request['action'] == mt5.TRADE_ACTION_DEAL
                else 'protection' if request['action'] == mt5.TRADE_ACTION_SLTP else None)
        inject = lose_replies and kind is not None and kind not in state
        if lose_pending:
            if request['action']==mt5.TRADE_ACTION_PENDING:
                count=sum(k.startswith('pending_') for k in state)
                kind='pending_'+str(count+1);inject=count<4
            elif request['action']==mt5.TRADE_ACTION_REMOVE:
                kind='cancel';inject=kind not in state
        if inject:
            state[kind] = {'attempted': True}
            faults.write_text(json.dumps(state), encoding='utf8')
        result = original(request)
        if inject:
            # This evidence is for the test auditor only; runtime recovery never
            # reads it. The real worker receives neither ticket nor return code.
            state[kind].update(retcode=getattr(result,'retcode',None), order=getattr(result,'order',None),
                               deal=getattr(result,'deal',None))
            faults.write_text(json.dumps(state), encoding='utf8')
            raise TimeoutError('Acceptance deliberately withheld native response')
        return result
    mt5.order_send = send
    from trading_app.services.p2_account_worker import main as worker
    return worker()


if __name__ == '__main__':
    raise SystemExit(main())
