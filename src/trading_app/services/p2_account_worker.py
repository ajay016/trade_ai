"""Explicit product worker process; does not control the legacy demo controller."""
import argparse
import json
import os
import sys
from pathlib import Path
from trading_app.p2.demo.account_launcher import load_config,run
from trading_app.p2.demo.account_runtime import safe_error
from trading_app.p2.recorder import read_status


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=['validate','prepare','reconcile','run','status','close-all'])
    parser.add_argument('--close-command',help='Exact owner Close all command UUID; required for close-all only')
    parser.add_argument('--config',required=True,type=Path)
    parser.add_argument('--secrets-stdin',action='store_true',help='Host-injected credentials; never put secrets in arguments')
    args=parser.parse_args(argv)
    try:
        if (args.action=='close-all')!=bool(args.close_command):raise ValueError('PRODUCT_CLOSE_COMMAND_REQUIRED')
        config=load_config(args.config)
        if args.action=='validate':
            result=dict(status='CONFIG_VALID',account_id=config.binding.account_id,
                        settings_digest=config.settings.digest,orders_sent=0,approval_checked=False,
                        identity=config.binding.identity_fingerprint,terminal_path=config.binding.terminal_path,environment=config.binding.environment,
                        key_id=config.key_id,workspace=str(config.workspace),expires_at=config.expires_at,
                        manifest_digest=config.manifest_digest)
        elif args.action=='status':
            result=read_status(config.workspace/config.binding.account_id/'runtime.json')
        else:
            remote={}
            if args.secrets_stdin:
                values=json.loads(sys.stdin.read(8193))
                if 'identity_proof' in values:
                    proof=values.pop('identity_proof')
                    if not isinstance(proof,str) or len(proof)!=64 or any(c not in '0123456789abcdef' for c in proof):
                        raise ValueError('PRODUCT_SECRETS_INVALID')
                    remote={'identity_proof':proof}
                    if 'ledger_secret' in values:
                        secret_hex=values.pop('ledger_secret')
                        if not isinstance(secret_hex,str) or len(secret_hex)!=64:
                            raise ValueError('PRODUCT_LEDGER_SECRET_INVALID')
                        remote['ledger_secret']=bytes.fromhex(secret_hex)
                if set(values)!={'identity','transport'}:raise ValueError('PRODUCT_SECRETS_INVALID')
                identity=values['identity'].encode();secret=values['transport']
            else:
                identity=os.environ.get('PRODUCT_ACCOUNT_IDENTITY_SECRET','').encode()
                secret=os.environ.get('PRODUCT_WORKER_HMAC_SECRET','')
            result=run(config,identity,secret,prepare_only=args.action=='prepare',reconcile_only=args.action=='reconcile',close_command=args.close_command,**remote)
        print(json.dumps(result));return 0
    except KeyboardInterrupt:
        print('PRODUCT_WORKER_STOPPED_POSITIONS_UNCHANGED');return 130
    except Exception as error:
        print(safe_error(error));return 1


if __name__=='__main__':raise SystemExit(main())
