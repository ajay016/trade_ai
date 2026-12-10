"""Product Telegram collector. Uses its own session, never the demo session."""
from dataclasses import replace
import argparse
import asyncio
import json
import os
from pathlib import Path
from trading_app.p2.config import load_recorder_settings,local_path
from trading_app.p2.demo.account_publisher import PublisherClient,LivePublisherOutbox,collect
from trading_app.p2.demo.account_runtime import safe_error
from trading_app.p2.storage.journal import WriterLock


async def login_only(source):
    try:await source.login()
    finally:await source.close()


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=['login','validate','run'])
    parser.add_argument('--routes',type=Path,help='Private JSON mapping Telegram chat IDs to product stream IDs')
    parser.add_argument('--origin')
    parser.add_argument('--key-id')
    args=parser.parse_args(argv)
    root=Path(__file__).resolve().parents[3]
    try:
        settings=load_recorder_settings(root)
        folder=local_path(root,'data/product_platform/telegram_collector')
        if args.action=='login':
            # The operator enters phone/code/2FA through hidden local prompts.
            # Never copy a legacy session, collect messages or launch a worker.
            with WriterLock(folder/'collector.lock'):
                from trading_app.p2.telegram_gateway.telethon_source import TelethonSource
                asyncio.run(login_only(TelethonSource(settings,folder/'telegram')))
            print('PRODUCT_COLLECTOR_LOGIN_READY_NOT_STARTED');return 0
        if not args.routes or not args.origin or not args.key_id:
            raise ValueError('PRODUCT_COLLECTOR_ROUTES_OR_TRANSPORT_REQUIRED')
        routes={int(k):v for k,v in json.loads(args.routes.read_text()).items()}
        if not routes or not routes.keys()<=settings.providers.keys():raise ValueError('PRODUCT_COLLECTOR_ROUTES_MISMATCH')
        settings=replace(settings,providers={k:settings.providers[k] for k in routes})
        client=PublisherClient(args.origin,args.key_id,os.environ.get('PRODUCT_PUBLISHER_HMAC_SECRET','0'*64) if args.action=='validate' else os.environ.get('PRODUCT_PUBLISHER_HMAC_SECRET',''),1)
        if args.action=='validate':
            if any(type(v) is not int or v<1 for v in routes.values()):raise ValueError('PRODUCT_STREAM_INVALID')
            print('PRODUCT_COLLECTOR_CONFIG_VALID_NO_CONNECTION');return 0
        with WriterLock(folder/'collector.lock'):
            from trading_app.p2.telegram_gateway.telethon_source import TelethonSource
            if not (folder/'telegram.session').exists():raise ValueError('PRODUCT_COLLECTOR_SEPARATE_LOGIN_REQUIRED')
            if (folder/'collector.stop').exists():raise ValueError('PRODUCT_COLLECTOR_STOP_REQUESTED')
            outbox=LivePublisherOutbox(folder/'outbox.json',routes)
            outbox.recover_interrupted_queue()
            source=TelethonSource(settings,folder/'telegram')
            asyncio.run(collect(source,outbox,client,folder/'collector.stop',reload_path=args.routes.with_suffix('.reload')))
        return 0
    except KeyboardInterrupt:
        print('PRODUCT_COLLECTOR_STOPPED');return 130
    except Exception as error:
        print(safe_error(error));return 1


if __name__=='__main__':raise SystemExit(main())
