"""Isolated fixed-window collection and single-use frozen-model evaluation."""
from collections import Counter
from datetime import UTC, datetime
import json
from pathlib import Path
from html import escape

from trading_app.p2 import exit_experiment, exit_training, exit_ties, market_features
from trading_app.p2 import prospective_market as market, prospective_dataset as dataset
from trading_app.p2.config import local_path
from trading_app.p2.storage.journal import WriterLock, atomic_json, replace_with_retry

WORKSPACE='data/p2/research/exit_holdout_v2'
REPORT='data/p2/reports/exit_holdout'


def workspace(root):
    return local_path(Path(root),WORKSPACE)


def frozen(root):
    experiment=exit_experiment.verify(root)
    trained,_=exit_training.build(root,status_only=True)
    if trained['status']!='BOUNDED_TRAINING_COMPLETE' or trained['completed_fits']!=12:
        raise ValueError('P2_EXIT_HOLDOUT_MODELS_NOT_SEALED')
    training=local_path(Path(root),exit_training.OUTPUT)
    seal=json.loads((training/'selection.json').read_bytes())
    start=datetime.fromisoformat(experiment['holdout']['start'])
    if datetime.fromisoformat(seal['sealed_at'])>=start:
        raise ValueError('P2_EXIT_HOLDOUT_LATE_MODEL_SELECTION')
    plan=dict(version='exit-holdout-v2',start=experiment['holdout']['start'],end=experiment['holdout']['end'],
        page_seconds=300,warmup_minutes=180,max_pages=4032,max_rows=market.MAX_ROWS,
        max_bytes=market.MAX_BYTES,max_wall_seconds=1800,orders_enabled=False)
    binding=dict(plan=plan,training_ledger=market.digest((training/'ledger.json').read_bytes()),
        registration=market.digest(local_path(Path(root),exit_experiment.OUTPUT+'/manifest.json').read_bytes()),
        code={Path(m.__file__).name:market.digest(Path(m.__file__).read_bytes())
            for m in (market,dataset,exit_ties,market_features,exit_training)},
        evaluator=market.digest(Path(__file__).read_bytes()))
    # The holdout must use the training source's broker/symbol, not whichever
    # terminal happens to be connected on the first collection day.
    from trading_app.p2 import exit_extension
    prior_manifest=json.loads((exit_extension.workspace(root)/market.OUTPUT/'manifest.json').read_bytes())
    prior_binding=json.loads(local_path(Path(root),exit_extension.OUTPUT+'/binding.json').read_bytes())
    if market.digest(json.dumps(prior_manifest,sort_keys=True).encode())!=prior_binding['source']:
        raise ValueError('P2_EXIT_HOLDOUT_TRAINING_MARKET_CHANGED')
    binding['market_identity']=prior_manifest['source_identity']
    protocol=json.loads(local_path(Path(root),exit_experiment.OUTPUT+'/protocol.json').read_bytes())
    models={phase:json.loads((training/(key.replace(':','_')+'.json')).read_bytes())['model_state']
            for phase,key in seal['selected'].items()}
    return plan,binding,protocol,models


def register(root,*,now=None):
    w=workspace(root)
    with WriterLock(w/'holdout.lock'):
        if (w/'binding.json').exists():return inspect(root)
        plan,binding,_,_=frozen(root)
        if (now or market.clock())>=datetime.fromisoformat(plan['start']):
            raise ValueError('P2_EXIT_HOLDOUT_REGISTRATION_TOO_LATE')
        folder=w/market.OUTPUT
        if (folder/'manifest.json').exists():raise ValueError('P2_EXIT_HOLDOUT_UNBOUND_SOURCE')
        atomic_json(folder/'plan.json',plan)
        atomic_json(folder/'manifest.json',dict(state='REGISTERED',plan_sha256=market.digest((folder/'plan.json').read_bytes()),
            next_from=plan['start'],pages=[],rows=0,bytes=0,source_identity=None,orders_sent=0,
            training_fits=0,training_ready=False,last_error=None))
        atomic_json(w/'binding.json',binding)
        result=inspect(root);publish(root,result);return result


def inspect(root):
    w=workspace(root);plan,binding,_,_=frozen(root)
    if json.loads((w/'binding.json').read_bytes())!=binding:
        raise ValueError('P2_EXIT_HOLDOUT_BINDING_CHANGED')
    manifest=market.inspect(w)
    if json.loads((w/market.OUTPUT/'plan.json').read_bytes())!=plan or len(manifest['pages'])>4032:
        raise ValueError('P2_EXIT_HOLDOUT_PLAN_CHANGED')
    return dict(status='HOLDOUT_COLLECTION_STATUS',window_start=plan['start'],window_end=plan['end'],
        collection=market.compact(manifest),evaluation_started=(w/'evaluation.json').exists(),
        orders_sent=0,training_fits=0,execution_eligible=False)


def collect(root,source,*,max_pages=12,now=None,receipt_clock=market.clock):
    w=workspace(root)
    with WriterLock(w/'holdout.lock'):
        inspect(root)
        if (w/'evaluation.json').exists():raise ValueError('P2_EXIT_HOLDOUT_EVALUATION_ALREADY_STARTED')
        expected=frozen(root)[1]['market_identity']
        class SameMarket:
            def __getattr__(self,name):return getattr(source,name)
            def market_identity(self):
                identity=source.market_identity()
                if identity!=expected:raise ValueError('P2_EXIT_HOLDOUT_WRONG_MARKET')
                return identity
        market.collect(w,SameMarket(),max_pages=max_pages,now=now,receipt_clock=receipt_clock)
        result=inspect(root);publish(root,result);return result


def assemble(root,manifest,plan,protocol):
    bars,ticks,receipts,samples,revisions=dataset.load_pages(workspace(root),manifest)
    rows=[];labels=[];episodes=[];alignment={'status':'NO_DATA'}
    if bars is None or not len(bars):return rows,labels,dict(alignment=alignment,episode_statuses={})
    values,_=market_features.compute_features(bars)
    alignment=market_features.alignment(bars,samples,(-120,-60,0,60,120),.01)
    aligned=alignment['status']=='SAMPLED_RELATIVE_ALIGNMENT' and alignment['best']['offset_minutes']==0
    start=int(datetime.fromisoformat(plan['start']).timestamp());end=int(datetime.fromisoformat(plan['end']).timestamp())
    selected,selection=dataset.select_registered(bars,values,start,end)
    for setup in selected:
        at=setup['decision_epoch'];record=dict(setup)
        # Fixed embargo/horizon filters are applied without consulting outcomes.
        if at<start+protocol['holdout']['embargo_seconds']:state='EMBARGO'
        elif at+protocol['holdout']['reserved_horizon_seconds']>=end:state='OUTSIDE_HORIZON'
        elif not aligned:state='ALIGNMENT_UNRESOLVED'
        else:
            window=ticks[(ticks['time_msc']>=at*1000)&(ticks['time_msc']<=(at+7203)*1000)]
            f,y,q=exit_ties.episode_rows(window,setup,bars,values,'development_evaluation')
            for r in f:
                r.update(provenance='REGISTERED_WINDOW_RECONSTRUCTION_NOT_LIVE_DECISIONS',
                         live_receipt_parity=False,feature_bar_received_at=receipts[r['feature_bar_closed_epoch']-60])
            rows.extend(f);labels.extend(y);record['quality']=q
            state='ASSEMBLED' if f else 'NO_USABLE_DECISIONS'
        record['status']=state;episodes.append(record)
    return rows,labels,dict(alignment=alignment,selection=selection,selected_episodes=len(episodes),
        episode_statuses=dict(Counter(e['status'] for e in episodes)),later_bar_revisions_ignored=revisions)


def verdict(comparisons,complete,aligned,protocol):
    h=protocol['holdout'];missing=[];failed=[]
    if not complete:missing.append('COLLECTION_INCOMPLETE_OR_BUDGET_EXHAUSTED')
    if not aligned:missing.append('RELATIVE_ALIGNMENT_UNRESOLVED')
    for r in comparisons:
        tag=f"{r['scope']}:{r['close_penalty_atr']}"
        if (r['shared_resolved']<h['minimum_resolved_episodes_per_stage'] or
            r['shared_fraction']<h['minimum_shared_resolved_fraction'] or
            r['policies']['SELECTED_ML']['dates']<h['minimum_distinct_decision_dates_utc']):
            missing.append(tag)
        for name,v in r['ml_minus_baseline'].items():
            if v['lower95'] is None or v['lower95']<=0 or v['p10'] is None or v['p10']<-.25:
                failed.append(tag+':'+name)
    if len(comparisons)!=9:missing.append('COMPARISON_GRID_INCOMPLETE')
    status='INCONCLUSIVE' if missing else 'NO_PROMOTION' if failed else 'GROSS_CRITERIA_MET_DEPLOYMENT_BLOCKED'
    return dict(status=status,insufficient=missing,failed_comparisons=failed)


def evaluate(root,*,now=None):
    w=workspace(root)
    with WriterLock(w/'holdout.lock'):
        inspect(root);plan,binding,protocol,models=frozen(root)
        receipt=w/'evaluation.json'
        if receipt.exists():
            saved=json.loads(receipt.read_bytes())
            if saved['state']!='COMPLETE':raise ValueError('P2_EXIT_HOLDOUT_EVALUATION_CONSUMED')
            raw=(w/'result.json').read_bytes()
            if market.digest(raw)!=saved['result_sha256']:raise ValueError('P2_EXIT_HOLDOUT_RESULT_CHANGED')
            result=json.loads(raw);publish(root,result);return result
        now=now or market.clock()
        if now<datetime.fromisoformat(plan['end']):
            raise ValueError('P2_EXIT_HOLDOUT_WINDOW_NOT_FINISHED')
        manifest=market.inspect(w)
        if manifest['state'] not in ('WINDOW_QUERIED','BUDGET_REACHED'):
            raise ValueError('P2_EXIT_HOLDOUT_COLLECTION_NOT_FINISHED')
        # Consume evaluation BEFORE labels are assembled. Failure cannot lead to
        # an unnoticed second look, changed model or outcome-driven extension.
        atomic_json(receipt,dict(state='STARTED',started_at=now.isoformat(),binding=binding,
            collection_sha256=market.digest(json.dumps(manifest,sort_keys=True).encode())))
        rows,labels,quality=assemble(root,manifest,plan,protocol)
        predictions={}
        for phase,model in models.items():
            ix=[i for i,r in enumerate(rows) if r['phase']==phase]
            predictions.update(zip(ix,exit_training.predict(model,[rows[i] for i in ix])))
        records,all_comparisons=exit_training.compare(rows,labels,predictions,protocol['costs']['additional_close_penalty_atr'])
        comparisons=[dict(c,split='reserved_holdout') for c in all_comparisons if c['split']=='development_evaluation']
        aligned=quality['alignment']['status']=='SAMPLED_RELATIVE_ALIGNMENT' and quality['alignment']['best']['offset_minutes']==0
        decision=verdict(comparisons,manifest['state']=='WINDOW_QUERIED',aligned,protocol)
        result=dict(decision,window_start=plan['start'],window_end=plan['end'],quality=quality,
            comparisons=comparisons,decision_rows=len(rows),resolved_rows=sum(y['close_minus_hold_atr'] is not None for y in labels),
            collection=market.compact(manifest),orders_sent=0,training_fits=0,execution_eligible=False,model_promoted=False,
            limitations=['Gross ATR proxies, not verified net returns','No broker rejects, margin or capital simulation',
                'Historical retrieval is not original live receipt timing','Broker setups, not VIP trades',
                'No automatic promotion or extra tuning even if gross criteria pass'])
        atomic_json(w/'policy_decisions.json',records)
        atomic_json(w/'result.json',result)
        saved=json.loads(receipt.read_bytes());saved.update(state='COMPLETE',result_sha256=market.digest((w/'result.json').read_bytes()))
        atomic_json(receipt,saved);publish(root,result);return result


def publish(root,result):
    folder=local_path(Path(root),REPORT);atomic_json(folder/'report.json',result)
    html='''<!doctype html><meta charset="utf-8"><title>P2 reserved ML evaluation</title>
<style>body{font:17px system-ui;max-width:1100px;margin:32px auto;padding:0 20px;line-height:1.5}pre{white-space:pre-wrap;overflow-wrap:anywhere}</style>
<h1>Phase 4.2: reserved evaluation</h1><p><strong>No trading or model fitting.</strong></p>
<p>Collection uses a separate research folder. Evaluation is unavailable until the
fixed window ends and collection finishes. No scheduler is installed; collect must
be run explicitly. Existing demo trading is not interrupted.</p><pre>'''+escape(json.dumps(result,indent=2))+'''</pre>'''
    p=folder/'index.tmp';p.write_text(html,encoding='utf-8');replace_with_retry(p,folder/'index.html')
