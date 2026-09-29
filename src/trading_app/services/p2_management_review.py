"""Offline management replay. Never connects to Telegram or MT5."""
import argparse
from collections import Counter
from dataclasses import fields
from datetime import datetime, timezone
import hashlib
from html import escape
import json
from pathlib import Path

from trading_app.p2.config import local_path
from trading_app.p2.schemas import CaptureMode, MessageEventKind, MessageObservation
from trading_app.p2.signals.management import interpret
from trading_app.p2.signals.parser import parse_observation, PROFILES
from trading_app.p2.storage.journal import WriterLock, atomic_json, replace_with_retry


def build(root, source='data/p2/reports/message_review_20260929_refresh.json', provider='fxtradingvision_vip'):
    path=local_path(root,source)
    if not path.is_relative_to(local_path(root,'data/p2')) or path.suffix!='.json':
        raise ValueError('P2_MANAGEMENT_REVIEW_INPUT_PATH')
    if path.stat().st_size>5_000_000:raise ValueError('P2_MANAGEMENT_REVIEW_INPUT_LIMIT')
    raw=path.read_bytes();payload=json.loads(raw)
    messages=payload['messages']
    if provider not in PROFILES or len(messages)>1000:raise ValueError('P2_MANAGEMENT_REVIEW_INPUT_LIMIT')
    if len({m['chat_id'] for m in messages})!=1:raise ValueError('P2_MANAGEMENT_REVIEW_CHANNEL_SCOPE')
    observations=[]
    for row in messages:
        item={f.name:row[f.name] for f in fields(MessageObservation) if f.name in row}
        for name in ('observed_at','published_at','edited_at'):
            if item.get(name):item[name]=datetime.fromisoformat(item[name])
        item['kind']=MessageEventKind(item['kind']);item['capture_mode']=CaptureMode(item['capture_mode'])
        observations.append(MessageObservation(**item))
    # Historical publication order is only for reference review, never receipt replay.
    observations.sort(key=lambda e:(e.published_at or e.observed_at,e.message_id,e.observed_at))
    signals={};seen=set();rows=[];duplicates=0
    for event in observations:
        intent=interpret(event,provider)
        if intent['event_id'] in seen:
            duplicates+=1;continue
        seen.add(intent['event_id'])
        parsed=parse_observation(event,provider,intent['event_id'])
        if parsed.status=='PARSED' and parsed.action=='NEW_SIGNAL':
            signals[parsed.source_key]=event.published_at
        reference=None
        if event.reply_to_message_id:
            chat=event.reply_to_chat_id if event.reply_to_chat_id is not None else event.chat_id
            key=f'{event.transport}:{chat}:{event.reply_to_message_id}'
            if chat==event.chat_id and key in signals and signals[key]<=event.published_at:
                reference=key
        rows.append(dict(message_id=event.message_id, published_at=str(event.published_at),
                         observed_at=str(event.observed_at),capture_mode=event.capture_mode,
                         intent=intent, reference_status='INITIAL_SIGNAL_REFERENCE' if reference else 'UNRESOLVED_REFERENCE',
                         reference_key=reference,broker_link_status='BROKER_CONTEXT_UNAVAILABLE',
                         category='INITIAL_SIGNAL' if parsed.status=='PARSED' and parsed.action=='NEW_SIGNAL'
                         else 'MANAGEMENT' if intent['status']=='INTERPRETED' else intent['status']))
    report=dict(status='MANAGEMENT_REPLAY_COMPLETE_NO_EXECUTION',generated_at=datetime.now(timezone.utc).isoformat(),
                input_sha256=hashlib.sha256(raw).hexdigest(),messages=len(observations),duplicates=duplicates,
                statuses=dict(Counter(r['intent']['status'] for r in rows)),
                categories=dict(Counter(r['category'] for r in rows)),
                interpreted_references=sum(r['intent']['status']=='INTERPRETED' and r['reference_key'] is not None for r in rows),
                linked_broker_positions=0,orders_sent=0,training_fits=0,rows=rows)
    out=local_path(root,'data/p2/reports/management_review')
    with WriterLock(local_path(root,'.secrets/p2/management_review.lock')):
        atomic_json(out/'report.json',report)
        table=''.join('<tr><td>'+str(r['message_id'])+'</td><td>'+escape(r['published_at'])+'</td><td>'+
                      escape(r['intent']['status'])+'</td><td>'+escape(json.dumps(r['intent']['operations']))+
                      '</td><td>'+escape(r['intent']['reason'])+'</td><td>'+escape(r['reference_status'])+'</td></tr>' for r in rows)
        html='<!doctype html><meta charset="utf-8"><title>P2 management review</title><style>body{font:16px system-ui;margin:32px;max-width:1400px}td,th{padding:10px;border-bottom:1px solid #ccc;text-align:left}table{border-collapse:collapse}h1{color:#164e63}</style><h1>Channel management replay</h1><p>'+escape(json.dumps(report['categories']))+'</p><p>UNKNOWN includes commentary, media and unsupported wording; it does not mean all such posts were missed management calls.</p><p>Offline interpretation only. No orders or broker position links. Message target claims are not our fills. Publication order is not original live receipt order.</p><p>Approved next workflow: first allocation closes at TP1 or applicable early instruction; after confirmed close move runner SL to actual entry. Sizing unchanged. Broker execution is not implemented by this review.</p><table><tr><th>Message</th><th>Source time</th><th>Interpretation</th><th>Operations</th><th>Reason</th><th>Message reference only</th></tr>'+table+'</table>'
        tmp=out/'index.html.tmp';tmp.write_text(html,encoding='utf-8');replace_with_retry(tmp,out/'index.html')
    return report


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input',default='data/p2/reports/message_review_20260929_refresh.json')
    parser.add_argument('--provider',choices=sorted(PROFILES),default='fxtradingvision_vip')
    args=parser.parse_args()
    try:
        r=build(Path.cwd(),args.input,args.provider)
    except (ValueError,OSError,KeyError,TypeError) as error:
        from trading_app.services.p2_demo_shadow import safe_code
        print(safe_code(error));return 2
    print(json.dumps({k:r[k] for k in ('status','messages','duplicates','statuses','interpreted_references','linked_broker_positions','orders_sent','training_fits')},indent=2))
    print('Report: data/p2/reports/management_review/index.html');return 0


if __name__=='__main__':raise SystemExit(main())
