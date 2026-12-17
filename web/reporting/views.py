import csv
import io
from datetime import date, datetime, time, timedelta, timezone as tz
from decimal import Decimal
from uuid import UUID
from django.db.models import Sum
from django.http import JsonResponse, HttpResponse
from django.utils import timezone
from django.views.decorators.http import require_GET
from accounts.views import authenticated
from trading.models import TradingAccount
from .models import Deal, Observation, BrokerSnapshot
from .deal_clock import effective_deals, report_at


def scope(request):
    from trading.workspace_scope import accounts as scoped_accounts
    accounts = scoped_accounts(request)
    values=request.GET.getlist('account')
    if len(values)>1:
        try:
            identifiers={UUID(value) for value in values}
            selected=accounts.filter(pk__in=identifiers)
            return selected if len(identifiers)<=100 and selected.count()==len(identifiers) else None
        except ValueError:return None
    value = request.GET.get("account", "all")
    if value != "all":
        try:
            accounts = accounts.filter(pk=UUID(value))
        except ValueError:
            return None
        if not accounts.exists():
            return None
    return accounts


def deal_query(request, accounts):
    today = timezone.now().date()
    start = date.fromisoformat(request.GET.get("start", str(today - timedelta(days=29))))
    end = date.fromisoformat(request.GET.get("end", str(today + timedelta(days=1))))
    if not 0 < (end - start).days <= 366:
        raise ValueError
    query = effective_deals().filter(account__in=accounts, report_at__gte=datetime.combine(start, time(), tz.utc),
                                report_at__lt=datetime.combine(end, time(), tz.utc)).order_by("-report_at", "-id")
    kind=request.GET.get('kind','all')
    if kind not in ('all','trade','cashflow','adjust'):raise ValueError
    if kind!='all':query=query.filter(kind=kind)
    from django.db.models import Q
    search=request.GET.get('search','').strip()
    if len(search)>100:raise ValueError
    if search:query=query.filter(Q(symbol__icontains=search)|Q(source_id__icontains=search)|Q(account__label__icontains=search))
    side=request.GET.get('side','')
    if side not in ('','BUY','SELL'):raise ValueError
    if side:query=query.filter(side=side)
    origin = request.GET.get("origin", "all")
    if origin not in ("all", "bot", "manual", "unknown", "test"):
        raise ValueError
    if origin == 'bot':
        from django.db.models import Q
        query = query.filter(Q(origin='bot') | Q(attribution__isnull=False),test_evidence__isnull=True)
    elif origin == 'unknown':
        query = query.filter(origin='unknown',attribution__isnull=True,test_evidence__isnull=True)
    elif origin == 'manual':
        query = query.filter(origin='manual',attribution__isnull=True,test_evidence__isnull=True)
    elif origin == 'test':
        query = query.filter(test_evidence__isnull=False)
    offset = int(request.GET.get("offset", "0"))
    if not 0 <= offset <= 100000:
        raise ValueError
    return query, start, end, offset


def deal_data(obj):
    attributed = getattr(obj,'attribution',None)
    return {"id": str(obj.id), "account": str(obj.account_id), "account_label": obj.account.label,
            "occurred_at": report_at(obj).isoformat(), "kind": obj.kind, "origin": 'test' if getattr(obj,'test_evidence',None) else 'bot' if attributed else obj.origin,
            "signal_key": attributed.signal_key if attributed else None,
            "allocation": attributed.allocation if attributed else None,
            "currency": obj.currency, "symbol": obj.symbol, "side": obj.side, "entry": obj.entry,
            "volume": str(obj.volume), "net": str(obj.profit + obj.commission + obj.swap + obj.fee),
            "cashflow": str(obj.cashflow)}


@require_GET
@authenticated
def reports(request):
    accounts = scope(request)
    if accounts is None:
        return JsonResponse({"error": "not_found"}, status=404)
    try:
        query, start, end, offset = deal_query(request, accounts)
    except (ValueError, OverflowError):
        return JsonResponse({"error": "invalid_window", "detail": "Choose a UTC date range of 1 to 366 days"}, status=400)
    sums = []
    # Aggregate every matching row, not just the displayed page. Never mix currencies.
    for row in query.order_by().values("currency").annotate(**{k: Sum(k) for k in ("profit", "commission", "swap", "fee", "cashflow")}):
        sums.append({"currency": row["currency"], "trading_net": str(sum((row[k] or Decimal(0) for k in ("profit", "commission", "swap", "fee")), Decimal(0))), "cashflow": str(row["cashflow"] or Decimal(0))})
    paging=None;headers={}
    if request.GET.get('page') or request.GET.get('page_size') or request.GET.get('sort'):
        from portal.tables import paginate
        try:
            page,paging,headers=paginate(request,query.select_related('account','attribution','test_evidence'),
                {'time':'report_at','account':'account__label','symbol':'symbol','volume':'volume','profit':'profit'},'-time')
        except (ValueError,OverflowError):return JsonResponse({'error':'invalid_table_query'},status=400)
        rows=page.object_list;offset=(page.number-1)*paging['size']
    else:rows=query.select_related('account','attribution','test_evidence')[offset:offset+100]
    return JsonResponse({"rows": [deal_data(o) for o in rows],"paging":paging,"headers":headers,
                         "record_type":"broker_accounting_rows","completed_trade_count":None,
                         "kind":request.GET.get('kind','all'),
                         "totals": sorted(sums, key=lambda x: x["currency"]), "count": query.count(), "offset": offset,
                         "start": str(start), "end_exclusive": str(end), "execution_connected": None,"endpoint_capability":"historical_reporting",
                         "reconciled": False})


@require_GET
@authenticated
def export(request):
    accounts = scope(request)
    if accounts is None:
        return JsonResponse({"error": "not_found"}, status=404)
    try:
        query, start, end, _ = deal_query(request, accounts)
    except (ValueError, OverflowError):
        return JsonResponse({"error": "invalid_window"}, status=400)
    if query.count() > 10000:
        return JsonResponse({"error": "narrow_export_window"}, status=400)
    stream = io.StringIO(newline="")
    from .models import CollectionProgress
    coverage={str(p.account_id):p for p in CollectionProgress.objects.filter(account__in=accounts)}
    fields = ["account_label", "occurred_at", "kind", "origin", "currency", "symbol", "side", "entry", "volume", "net", "cashflow", "signal_key", "allocation",
              "record_type","requested_start_utc","requested_end_exclusive_utc","collected_from_utc","collected_until_utc","last_collection_utc"]
    writer = csv.DictWriter(stream, fieldnames=fields, extrasaction="ignore")
    writer.writeheader()
    for obj in query.select_related("account","attribution","test_evidence").iterator():
        row = deal_data(obj)
        progress=coverage.get(str(obj.account_id))
        row.update(record_type='broker_accounting_row',requested_start_utc=str(start),requested_end_exclusive_utc=str(end),
            collected_from_utc=progress.covered_from.isoformat() if progress and progress.covered_from else '',
            collected_until_utc=progress.covered_until.isoformat() if progress and progress.covered_until else '',
            last_collection_utc=progress.succeeded_at.isoformat() if progress and progress.succeeded_at else '')
        # Labels/symbols can come from users/providers; keep them literal in spreadsheets.
        for key in ("account_label", "symbol", "signal_key"):
            if row[key] and (row[key].lstrip().startswith(("=", "+", "-", "@")) or row[key].startswith(("\t", "\r", "\n"))):
                row[key] = "'" + row[key]
        writer.writerow(row)
    response = HttpResponse(stream.getvalue(), content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = 'attachment; filename="account-report.csv"'
    return response


@require_GET
@authenticated
def observations(request):
    accounts = scope(request)
    if accounts is None:
        return JsonResponse({"error": "not_found"}, status=404)
    now = timezone.now()
    states = []
    from django.db.models import OuterRef,Subquery
    latest=Observation.objects.filter(account_id=OuterRef('pk')).order_by('-occurred_at','-id')
    state_accounts=accounts.annotate(latest_at=Subquery(latest.values('occurred_at')[:1]),
                                    latest_state=Subquery(latest.values('status')[:1]))
    from portal.tables import paginate
    from django.db.models import Q
    try:
        state_search=request.GET.get('states_search','').strip()
        if len(state_search)>100:raise ValueError
        if state_search:state_accounts=state_accounts.filter(Q(label__icontains=state_search)|Q(broker__icontains=state_search))
        state_page,state_paging,_=paginate(request,state_accounts,{'name':'label'},'name',prefix='states_')
    except (ValueError,OverflowError):return JsonResponse({'error':'invalid_state_query'},status=400)
    for account in state_page:
        age = max(0, int((now-account.latest_at).total_seconds())) if account.latest_at else None
        states.append({"account": str(account.id), "label": account.label,
                       "status": account.latest_state if age is not None and age <= 120 else "unknown",
                       "last_reported_status": account.latest_state, "age_seconds": age,
                       "stale": age is None or age > 120})
    query=Observation.objects.filter(account__in=accounts).select_related('account')
    paging=None;headers={}
    if request.GET.get('page') or request.GET.get('page_size'):
        from portal.tables import paginate
        from django.db.models import Q
        try:
            search=request.GET.get('search','').strip();status=request.GET.get('status','')
            if len(search)>100 or status not in ('','running','halted','failed','stopped','unknown'):raise ValueError
            if search:query=query.filter(Q(code__icontains=search)|Q(account__label__icontains=search))
            if status:query=query.filter(status=status)
            page,paging,headers=paginate(request,query,{'time':'occurred_at','account':'account__label','status':'status','attempt':'attempt'},'-time')
            query=page.object_list
        except (ValueError,OverflowError):return JsonResponse({'error':'invalid_table_query'},status=400)
    else:query=query[:100]
    rows = []
    for obj in query:
        rows.append({"id": str(obj.id), "account": str(obj.account_id), "account_label": obj.account.label, "occurred_at": obj.occurred_at.isoformat(),
                     "received_at": obj.received_at.isoformat(), "status": obj.status, "code": obj.code,
                     "operation": obj.operation, "retryable": obj.retryable, "attempt": obj.attempt,
                     "broker_retcode": obj.broker_retcode, "correlation_id": str(obj.correlation_id) if obj.correlation_id else None})
    return JsonResponse({"states": states,"states_paging":state_paging,"observations": rows,"paging":paging,"headers":headers,"execution_connected": None, "controls_enabled": False,"endpoint_capability":"historical_observations"})


@require_GET
@authenticated
def broker_snapshots(request):
    accounts = scope(request)
    if accounts is None:
        return JsonResponse({'error':'not_found'},status=404)
    from django.db.models import OuterRef,Subquery
    from portal.tables import paginate
    # Page accounts before loading their latest snapshots: bounded queries even
    # when hundreds of customers are registered, with tenant scope retained.
    try:
        page,paging,_=paginate(request,accounts,{'name':'label'},'name',prefix='snapshots_')
    except ValueError:return JsonResponse({'error':'invalid_table_query'},status=400)
    selected=page.object_list.annotate(latest_snapshot_id=Subquery(
        BrokerSnapshot.objects.filter(account_id=OuterRef('pk')).order_by('-occurred_at','-pk').values('pk')[:1]))
    selected=list(selected)
    snapshots=BrokerSnapshot.objects.in_bulk([a.latest_snapshot_id for a in selected if a.latest_snapshot_id])
    rows = []
    for account in selected:
        latest = snapshots.get(account.latest_snapshot_id)
        if latest is None:
            rows.append({'account':str(account.pk),'label':account.label,'available':False})
            continue
        age = max(0,int((timezone.now()-latest.occurred_at).total_seconds()))
        rows.append({'account':str(account.pk),'label':account.label,'available':True,
            'observed_at':latest.occurred_at.isoformat(),'received_at':latest.received_at.isoformat(),
            'age_seconds':age,'stale':age>120,'currency':latest.currency,
            **{k:str(getattr(latest,k)) for k in ('balance','equity','floating_profit','margin','free_margin','credit','trading_net','cashflow')},
            'positions':latest.positions,'history_start':latest.window_start.isoformat(),
            'history_end':latest.window_end.isoformat(),'captured_deals':latest.deal_count})
    return JsonResponse({'snapshots':rows,'paging':paging,'execution_connected':False,'controller_health_verified':False,
                         'note':'Point-in-time read-only captures; not a live broker connection or a controller heartbeat.'})


@require_GET
@authenticated
def controller_workspace(request):
    if not request.user.is_superuser:
        return JsonResponse({'error': 'root_required'}, status=403)
    from .models import ControllerEvidence, CollectionProgress
    evidence = ControllerEvidence.objects.filter(owner=request.user)
    paging=None
    try:
        offset = int(request.GET.get('offset', '0'))
        if not 0 <= offset <= 1000000: raise ValueError
    except ValueError:
        return JsonResponse({'error': 'invalid_offset'}, status=400)
    def row(obj):
        return {'kind': obj.kind, 'occurred_at': obj.occurred_at.isoformat(),
                'received_at': obj.received_at.isoformat(), **obj.payload}
    overdue_before = CollectionProgress.overdue_before(timezone.now())
    status = evidence.filter(kind='status').first()
    age = (timezone.now()-status.occurred_at).total_seconds() if status else None
    fresh = age is not None and 0 <= age <= 30
    saved = status.payload if status else {}
    # A fresh file is still only a report, never independent process/broker proof.
    label = 'unknown'
    if fresh:
        if saved.get('state') == 'FAILED' or saved.get('mode') == 'HALTED': label = 'reported failure'
        elif saved.get('state') == 'STOPPED': label = 'reported stopped'
        elif saved.get('mode') in ('EXECUTION_PAUSED', 'WAITING_FOR_MT5'): label = 'reported paused'
        else: label = 'recent report — readiness unverified'
    event_rows=evidence[offset:offset+100]
    if request.GET.get('evidence_page') or not request.GET.get('offset'):
        from portal.tables import paginate
        try:event_rows,paging,_=paginate(request,evidence,{'time':'occurred_at','kind':'kind'},'-time',prefix='evidence_')
        except ValueError:return JsonResponse({'error':'invalid_table_query'},status=400)
    return JsonResponse({'scope': 'Owner workspace; not attributed to customer accounts',
        'summary': label, 'stale': not fresh, 'age_seconds': int(age) if age is not None else None,
        'last_status': row(status) if status else None,
        'last_halt': row(evidence.filter(kind='halt').first()) if evidence.filter(kind='halt').exists() else None,
        'last_recovery': row(evidence.filter(kind='recovery').first()) if evidence.filter(kind='recovery').exists() else None,
        'events': [row(o) for o in event_rows], 'paging':paging,'count': evidence.count(),
        'offset': offset, 'next_offset': offset+100 if evidence.count()>offset+100 else None,
        'previous_offset': max(0,offset-100) if offset else None,
        'collections': [{'account_label':p.account.label,'status':p.status,
                         'overdue':p.next_due_at is not None and p.next_due_at < overdue_before,
                         'controller_status':p.controller_status,'attempted_at':p.attempted_at,
                         'succeeded_at':p.succeeded_at,'covered_from':p.covered_from,
                         'covered_until':p.covered_until,'failure_count':p.failure_count}
                        for p in CollectionProgress.objects.filter(account__owner=request.user).select_related('account')],
        'controls_enabled': False, 'current_process_verified': False})
