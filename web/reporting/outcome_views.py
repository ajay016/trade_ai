"""Tenant-scoped, database-paginated execution outcome reports."""
import csv
import io
from datetime import date, datetime, time, timedelta, timezone as tz

from django.db.models import Q
from django.http import JsonResponse, HttpResponse
from django.utils import timezone
from django.views.decorators.http import require_GET
from accounts.views import authenticated
from portal.tables import paginate
from .models import AllocationOutcome, SignalOutcome, CollectionProgress
from .views import scope

REASONS = {
    'ENTRY_EXIT_AND_COSTS_VERIFIED':'Entry, full exit and all recorded costs agree.',
    'POSITION_OPEN_AT_CAPTURE':'The position was still open when captured.',
    'BROKER_HISTORY_NOT_VERIFIED':'The saved broker result is not yet confirmed by history.',
    'DEAL_HISTORY_MISSING':'The broker position or its deal history is missing.',
    'DEAL_HISTORY_CONFLICT':'The saved deal references conflict.',
    'STORED_DEALS_MISSING':'Some referenced deals have not been collected yet.',
    'DEAL_OWNERSHIP_OR_CHRONOLOGY_CONFLICT':'The deals do not agree on account, target, direction or time.',
    'ENTRY_OR_EXIT_VOLUME_INCOMPLETE':'The collected entry and exit volumes do not cover the full trade.',
    'DEAL_CHRONOLOGY_CONFLICT':'An exit appears before the completed entry.',
    'BROKER_COST_TOTAL_MISMATCH':'The recorded costs do not match the broker completion evidence.',
    'PARTIAL_EXIT_OR_POSITION_MISMATCH':'The exit history and remaining position do not match; more evidence is needed.',
    'PARTIAL_EXIT_POSITION_OPEN':'Part of this trade closed; the verified remaining volume is still open. Final profit is not yet available.',
    'ALL_TARGETS_RESOLVED':'All three targets have a confirmed outcome.',
    'BOTH_TARGETS_RESOLVED':'Both target allocations have a confirmed outcome.',
    'PARTIAL_PAIR_CLOSED_OTHER_TARGET_NOT_SENT':'The submitted target is resolved; the other target was not sent. This was a partial signal, not a complete two-trade entry.',
    'TARGET_MISSING_OR_UNRESOLVED':'At least one target is open, missing or awaiting confirmation.',
    **{'BROKER_CONFIRMED_'+s:'The broker confirmed the pending order was '+s.lower()+', without a fill.' for s in ('CANCELED','EXPIRED','REJECTED')},
}


def query_for(request, accounts):
    mode = request.GET.get('view', 'allocations')
    if mode not in ('allocations', 'signals'):
        raise ValueError
    today = timezone.now().date()
    start = date.fromisoformat(request.GET.get('start', str(today-timedelta(days=29))))
    end = date.fromisoformat(request.GET.get('end', str(today+timedelta(days=1))))
    if not 0 < (end-start).days <= 366:
        raise ValueError
    model = AllocationOutcome if mode == 'allocations' else SignalOutcome
    query = model.objects.filter(account__in=accounts, activity_at__gte=datetime.combine(start,time(),tz.utc),
                                  activity_at__lt=datetime.combine(end,time(),tz.utc)).select_related('account')
    search = request.GET.get('search','').strip()
    if len(search)>100:
        raise ValueError
    if search:
        match = Q(account__label__icontains=search)|Q(signal_key__icontains=search)
        if mode == 'allocations':match |= Q(symbol__icontains=search)
        query = query.filter(match)
    state = request.GET.get('state','')
    states = ('CLOSED','OPEN','INCOMPLETE','NO_TRADE') if mode == 'allocations' else ('COMPLETED','PARTIAL','OPEN','INCOMPLETE','NO_TRADE')
    if state and state not in states:
        raise ValueError
    if state:query=query.filter(state=state)
    return query, mode, start, end, states


def row_data(obj):
    row = dict(id=obj.pk, account=str(obj.account_id), account_label=obj.account.label,
        signal_key=obj.signal_key, state=obj.state, reason=obj.reason,
        explanation=REASONS.get(obj.reason,'More execution evidence is required.'),
        activity_at=obj.activity_at.isoformat(), observed_at=obj.observed_at.isoformat())
    if isinstance(obj, AllocationOutcome):
        row.update(allocation=obj.allocation, symbol=obj.symbol, side=obj.side, currency=obj.currency,
            position_id=obj.position_id, broker_status=obj.broker_status, requested_volume=str(obj.requested_volume),
            entry_volume=str(obj.entry_volume), exit_volume=str(obj.exit_volume),
            net=str(obj.net) if obj.net is not None else None, costs=obj.costs, deal_count=len(obj.deal_sources),
            opened_at=obj.opened_at.isoformat() if obj.opened_at else None,
            closed_at=obj.closed_at.isoformat() if obj.closed_at else None)
    else:
        row.update(allocations=obj.allocations, totals=obj.totals)
    return row


@require_GET
@authenticated
def outcomes(request):
    accounts=scope(request)
    if accounts is None:return JsonResponse({'error':'not_found'},status=404)
    try:
        query,mode,start,end,states=query_for(request,accounts)
        page,paging,headers=paginate(request,query,{'time':'activity_at','account':'account__label','state':'state'},'-time')
    except (ValueError,OverflowError):
        return JsonResponse({'error':'invalid_outcome_filters','detail':'Choose a valid report, state and UTC range of 1 to 366 days.'},status=400)
    return JsonResponse(dict(rows=[row_data(o) for o in page],paging=paging,headers=headers,mode=mode,states=states,
        start=str(start),end_exclusive=str(end),record_type='verified_execution_outcomes',
        all_channel_messages_covered=False, execution_connected=False))


@require_GET
@authenticated
def export(request):
    accounts=scope(request)
    if accounts is None:return JsonResponse({'error':'not_found'},status=404)
    try:query,mode,start,end,_=query_for(request,accounts)
    except (ValueError,OverflowError):return JsonResponse({'error':'invalid_outcome_filters'},status=400)
    if query.count()>10000:return JsonResponse({'error':'narrow_export_window'},status=400)
    common=['account','account_label','signal_key','state','reason','explanation','activity_at','observed_at']
    fields=common+(['allocation','symbol','side','currency','position_id','broker_status','requested_volume','entry_volume',
        'exit_volume','net','opened_at','closed_at','deal_count','profit','commission','swap','fee'] if mode=='allocations'
        else ['tp1','tp2','tp3','verified_totals'])
    fields+=['requested_start_utc','requested_end_exclusive_utc','collected_from_utc','collected_until_utc','last_collection_utc']
    coverage={p.account_id:p for p in CollectionProgress.objects.filter(account__in=accounts)}
    stream=io.StringIO(newline='');writer=csv.DictWriter(stream,fieldnames=fields,extrasaction='ignore');writer.writeheader()
    for obj in query.order_by('-activity_at','pk').iterator():
        row=row_data(obj)
        if mode=='allocations':row.update(row['costs'])
        else:row.update(tp1=', '.join(obj.allocations.get('1',[])),tp2=', '.join(obj.allocations.get('2',[])),tp3=', '.join(obj.allocations.get('3',[])),
                        verified_totals='; '.join(k+' '+v for k,v in sorted(obj.totals.items())))
        p=coverage.get(obj.account_id)
        row.update(requested_start_utc=str(start),requested_end_exclusive_utc=str(end),
            collected_from_utc=p.covered_from.isoformat() if p and p.covered_from else '',
            collected_until_utc=p.covered_until.isoformat() if p and p.covered_until else '',
            last_collection_utc=p.succeeded_at.isoformat() if p and p.succeeded_at else '')
        for key in ('account_label','signal_key','symbol'):
            value=row.get(key)
            if value and (value.lstrip().startswith(('=','+','-','@')) or value.startswith(('\t','\r','\n'))):row[key]="'"+value
        writer.writerow(row)
    response=HttpResponse(stream.getvalue(),content_type='text/csv; charset=utf-8')
    response['Content-Disposition']=f'attachment; filename="{mode}-outcomes.csv"'
    return response
