"""Foreground rotation of bounded paired captures; no execution or unattended service."""
import argparse
import json
from pathlib import Path
import re
import uuid

from trading_app.p2.config import local_path
from trading_app.p2.shadow.inputs import fingerprint
from trading_app.p2.shadow.scenario import load as load_scenario
from trading_app.p2.storage.journal import WriterLock,atomic_json,utcnow
from trading_app.services.p2_capture import run as capture_run,selected_run
from trading_app.p2.shadow.quote_capture import materialize
from trading_app.services.p2_shadow_replay import market_path


def validate_config(config):
    if type(config['segments']) is not int or not 1<=config['segments']<=24:
        raise ValueError('P2_LOOP_SEGMENT_LIMIT')
    if type(config['seconds']) is not int or not 1<=config['seconds']<=3600 or not .1<=config['interval']<=5:
        raise ValueError('P2_CAPTURE_BOUNDS_INVALID')
    # Leave headroom under the existing 100k-quote combined-report ceiling.
    if config['segments']*(config['seconds']/config['interval']+1)>95000:
        raise ValueError('P2_LOOP_SAMPLE_LIMIT')


def folder_for(root,loop_id):
    base=local_path(root,'data/p2/market/loops')
    if loop_id=='latest':
        loop_id=json.loads((base/'latest.json').read_text())['loop_id']
    if not re.fullmatch(r'\d{8}T\d{6}Z-[a-f0-9]{8}',loop_id):
        raise ValueError('P2_LOOP_ID_INVALID')
    return local_path(base,loop_id)


def read_state(folder):
    path=local_path(folder,'state.json')
    if path.stat().st_size>100000:
        raise ValueError('P2_LOOP_STATE_INVALID')
    wrapper=json.loads(path.read_text())
    state=wrapper['state']
    if fingerprint(state)!=wrapper['digest'] or state['loop_id']!=folder.name:
        raise ValueError('P2_LOOP_STATE_INVALID')
    validate_config(state['config'])
    if len(state['attempts'])>state['config']['segments']:
        raise ValueError('P2_LOOP_STATE_INVALID')
    return state


def save(folder,state):
    state['updated_at']=utcnow().isoformat()
    atomic_json(folder/'state.json',{'state':state,'digest':fingerprint(state)})


def public_status(state):
    return {k:state[k] for k in ('loop_id','phase','updated_at','attempts','orders_enabled')} | {
        'planned_segments':state['config']['segments'],
        'run_ids':[a['run_id'] for a in state['attempts'] if a.get('run_id')],
        'continuous_coverage_guaranteed':False,'automatic_shadow_evaluation':False}


def run(root,*,loop_id=None,segments=2,seconds=60,interval=1,scenario_file=None,
        terminal_path=None,expected_server=None,source_clock='utc',broker=None,broker_symbol=None,runner=capture_run):
    if not (root/'pyproject.toml').is_file():
        raise ValueError('P2_RUN_FROM_REPOSITORY_ROOT')
    with WriterLock(local_path(root,'.secrets/p2/capture_loop.lock')):
        if loop_id:
            folder=folder_for(root,loop_id);state=read_state(folder)
        else:
            config=dict(segments=segments,seconds=seconds,interval=interval,scenario_file=scenario_file,
                        terminal_path=terminal_path,expected_server=expected_server,source_clock=source_clock,
                        broker=broker,broker_symbol=broker_symbol)
            validate_config(config)
            policy=load_scenario(market_path(root,scenario_file)) if scenario_file else None
            ident=utcnow().strftime('%Y%m%dT%H%M%SZ')+'-'+uuid.uuid4().hex[:8]
            folder=folder_for(root,ident);folder.mkdir(parents=True,exist_ok=False)
            state={'loop_id':ident,'config':config,'scenario_digest':fingerprint(policy),
                   'attempts':[],'phase':'READY','orders_enabled':False}
            save(folder,state);atomic_json(folder.parent/'latest.json',{'loop_id':ident})
        config=state['config']
        # Never infer a crashed attempt from the global latest pointer, which
        # could belong to another operation. Only use the linked START callback.
        if state['attempts'] and state['attempts'][-1]['state']=='RUNNING':
            with WriterLock(local_path(root,'.secrets/p2/quotes.lock')):
                attempt=state['attempts'][-1]
                if attempt.get('run_id'):
                    report=materialize(selected_run(root,attempt['run_id']))
                    attempt['quote_issues']=report['issues']
                attempt['state']='INTERRUPTED_REQUIRES_REVIEW'
                save(folder,state)
        try:
            while len(state['attempts'])<config['segments']:
                policy=load_scenario(market_path(root,config['scenario_file'])) if config['scenario_file'] else None
                if fingerprint(policy)!=state['scenario_digest']:
                    raise ValueError('P2_LOOP_SCENARIO_CHANGED')
                attempt={'state':'RUNNING','run_id':None}
                state['attempts'].append(attempt);state['phase']='RUNNING';save(folder,state)
                def started(run_id):
                    selected_run(root,run_id)  # Validate the identifier before persisting.
                    attempt['run_id']=run_id;save(folder,state)
                report=runner(root,**{k:v for k,v in config.items() if k!='segments'},on_started=started)
                if report['run_id']!=attempt['run_id']:
                    raise ValueError('P2_LOOP_RUN_BINDING_MISMATCH')
                attempt.update(state='COMPLETED',started_at=report['started_at'],ended_at=report['ended_at'],
                               quote_issues=report['issues'],quotes_exported=report['quotes_exported'])
                save(folder,state)
                # Retain this completed attempt, but don't spend the rest of a
                # long session collecting unusable prices without operator review.
                if report['issues'] or not report['quotes_exported']:
                    raise ValueError('P2_LOOP_QUOTES_REQUIRE_REVIEW')
            state['phase']='COMPLETE_WITH_REVIEW' if any(a['state']!='COMPLETED' or a.get('quote_issues') or not a.get('quotes_exported') for a in state['attempts']) else 'COMPLETE'
            save(folder,state)
        except BaseException:
            state['phase']='STOPPED_REQUIRES_REVIEW';save(folder,state)
            raise
        return public_status(state)


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest='command',required=True)
    record=sub.add_parser('record')
    record.add_argument('--segments',type=int,default=2)
    record.add_argument('--seconds',type=int,default=60)
    record.add_argument('--interval',type=float,default=1)
    record.add_argument('--scenario',dest='scenario_file')
    record.add_argument('--broker',choices=('ICMarkets','Exness'))
    record.add_argument('--broker-symbol')
    record.add_argument('--terminal-path');record.add_argument('--expected-server')
    record.add_argument('--source-clock',choices=('utc','icmarkets-server'),default='utc')
    for command in ('resume','status'):
        sub.add_parser(command).add_argument('--loop-id',default='latest')
    args=vars(p.parse_args(argv));command=args.pop('command');root=Path.cwd().resolve()
    try:
        if command=='status':result=public_status(read_state(folder_for(root,args['loop_id'])))
        else:
            print('P2_LOOP_STARTING: foreground paired collection; Ctrl+C stops. Use status in another terminal.',flush=True)
            result=run(root,**args)
        print(json.dumps(result,indent=2));return 0
    except KeyboardInterrupt:
        print('P2_LOOP_INTERRUPTED: inspect status before resuming');return 130
    except Exception as error:
        code=str(error).partition(':')[0]
        if not re.fullmatch(r'P2_[A-Z0-9_]{1,70}',code):code='P2_LOOP_LOCAL_FAILURE'
        print(code+': see docs/p2_capture_loop.md; private details suppressed');return 2


if __name__=='__main__':raise SystemExit(main())
