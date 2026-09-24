"""Bounded 90-day VIP backfill using the existing private session, never orders."""
import argparse
import asyncio
from datetime import datetime, timedelta, UTC
import json
from pathlib import Path
import time
from trading_app.p2.config import load_recorder_settings, local_path
from trading_app.p2.storage.journal import Journal, WriterLock, atomic_json
from trading_app.p2.telegram_gateway.telethon_source import TelethonSource
from trading_app.p2.telegram_gateway.recorder_source import RetryableSourceError, SourceError


async def acquire(source, journal, output, *, now=None, max_pages=300, max_seconds=600):
    end=now or datetime.now(UTC); start=end-timedelta(days=90)
    if not 1<=max_pages<=300 or not 1<=max_seconds<=600:
        raise ValueError('P2_VIP_HISTORY_BOUNDS')
    aliases=[c for c,a in journal.providers.items() if a=='fxtradingvision_vip']
    if len(aliases)!=1: raise ValueError('P2_VIP_ALLOWLIST_REQUIRED')
    chat=aliases[0]; before=0; began=time.monotonic(); count=0
    result={'from_utc':start.isoformat(),'until_utc':end.isoformat(),'pages':0,
            'retained_observations':0,'state':'BOUNDED_PARTIAL','orders_sent':0,
            'capture_mode':'HISTORICAL_BACKFILL','original_receipts_known':False}
    if output.exists():
        old=json.loads(output.read_text())
        if old.get('state') in {'REQUESTED_BOUNDARY_REACHED','ACCESSIBLE_HISTORY_EXHAUSTED'}:
            return old
        if old.get('state') in {'RETRY_REQUIRED','BOUNDED_PARTIAL'}:
            result=old; start=datetime.fromisoformat(old['from_utc']); end=datetime.fromisoformat(old['until_utc'])
            before=old.get('next_before',journal.cursor('fxtradingvision_vip:history_before')); count=old['retained_observations']
            result['state']='BOUNDED_PARTIAL'
    try:
        await source.connect()
        await source.health()
        for _ in range(max_pages-result['pages']):
            if time.monotonic()-began>=max_seconds: break
            try: page=await source.history(chat,before,100)
            except RetryableSourceError as error:
                result.update(state='RETRY_REQUIRED',retry_after_seconds=error.retry_after,error_code=error.code)
                break
            if not page.exhausted and (page.next_before<=0 or (before and page.next_before>=before)):
                raise ValueError('P2_HISTORY_CURSOR_INVALID')
            if any(e.chat_id!=chat for e in page.events): raise ValueError('P2_HISTORY_CHANNEL_MISMATCH')
            selected=[e for e in page.events if e.published_at and start<=e.published_at<=end]
            journal.commit(selected,{'fxtradingvision_vip:history_before':page.next_before,
                                     'fxtradingvision_vip:history_exhausted':page.exhausted})
            count+=len(selected); before=page.next_before
            result.update(pages=result['pages']+1,retained_observations=count,next_before=before)
            if selected:
                oldest=min(e.published_at for e in selected).isoformat()
                result['oldest_retained_publication']=min(oldest,result.get('oldest_retained_publication',oldest))
            if page.exhausted:
                result['state']='ACCESSIBLE_HISTORY_EXHAUSTED'
            elif any(e.published_at and e.published_at<start for e in page.events):
                result['state']='REQUESTED_BOUNDARY_REACHED'
            atomic_json(output,result)
            if result['state']!='BOUNDED_PARTIAL': break
            if result['pages']%20==0:
                await source.health()
                print(json.dumps(result),flush=True)
            await asyncio.sleep(1)
        journal.expire(journal.policy.get('retention_days',10))
        result['completed_at']=datetime.now(UTC).isoformat(); atomic_json(output,result)
        return result
    except SourceError as error:
        if str(error) in {'P2_ACCESS_LOST','P2_CHANNEL_PROTECTED','P2_ACCESS_OR_PROTECTION_CHANGED','P2_CHANNEL_NOT_ACCESSIBLE_IN_BOUNDED_DIALOG_LIST'}:
            journal.purge_provider('fxtradingvision_vip')
        raise
    finally: await source.close()


def main():
    argparse.ArgumentParser(description=__doc__).parse_args()
    root=Path.cwd(); settings=load_recorder_settings(root)
    with WriterLock(local_path(root,'.secrets/p2/process.lock')):
        journal=Journal(local_path(root,'data/p2/raw/journal.jsonl'),settings.providers)
        journal.record_policy(settings.retention_days,settings.terms_reviewed_on)
        source=TelethonSource(settings,local_path(root,'.secrets/p2/user'))
        result=asyncio.run(acquire(source,journal,root/'data/p2/reports/vip_history.json'))
    print(json.dumps(result,indent=2))

if __name__=='__main__':
    try: main()
    except Exception as error:
        from trading_app.services.p2_demo_shadow import safe_code
        from trading_app.p2.storage.diagnostics import record_error
        record_error(Path.cwd()/'data/p2/logs','vip_history',error)
        print(safe_code(error)+': VIP backfill incomplete; saved cursor retained')
        raise SystemExit(2)
