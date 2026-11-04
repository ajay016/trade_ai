from django.http import JsonResponse
from django.views.decorators.http import require_http_methods
from accounts.views import authenticated
from .models import ExecutionCommand
from .readiness import readiness_report


@require_http_methods(["GET", "POST"])
@authenticated
def commands(request):
    if not request.user.is_superuser:
        return JsonResponse({"error":"root_required"}, status=403)
    if request.method == "POST":
        # There is no public submission path until the real worker/identity
        # contract and broker migration are separately accepted.
        return JsonResponse({"error":"execution_bridge_unavailable"}, status=503)
    from portal.tables import paginate
    from django.db.models import Prefetch
    from .models import CommandTransition
    try:
        page,paging,_=paginate(request,ExecutionCommand.objects.select_related('batch','account').prefetch_related(
            Prefetch('transitions',queryset=CommandTransition.objects.order_by('pk'),to_attr='ordered_transitions')),
            {'time':'created_at','state':'state','account':'account__label'},'-time',prefix='commands_')
    except ValueError:return JsonResponse({'error':'invalid_table_query'},status=400)
    rows = []
    for command in page:
        rows.append({"id":str(command.id), "account_label":command.account.label, "action":command.batch.action,
                     "state":command.state, "result_code":command.result_code, "simulated":command.batch.simulated,
                     "snapshot":command.result_snapshot,
                     "created_at":command.created_at.isoformat(), "updated_at":command.updated_at.isoformat(),
                     "transitions":[{"state":t.state, "code":t.code, "at":t.recorded_at.isoformat()} for t in command.ordered_transitions]})
    return JsonResponse({"commands":rows, "paging":paging,"controls_enabled":False, "execution_connected":False})


@require_http_methods(["GET"])
@authenticated
def readiness(request):
    if not request.user.is_superuser:
        return JsonResponse({"error":"root_required"}, status=403)
    return JsonResponse(readiness_report())


@require_http_methods(["GET"])
@authenticated
def fleet_status(request):
    if not request.user.is_superuser:
        return JsonResponse({"error":"root_required"}, status=403)
    from .fleet import status_rows
    from .models import WorkerHost
    try:
        offset = int(request.GET.get('fleet_offset', 0))
        if offset < 0:
            raise ValueError
    except ValueError:
        return JsonResponse({'error':'invalid_offset'}, status=400)
    if 'fleet_offset' in request.GET:
        result = status_rows(offset=offset)
    else:
        from .models import AccountWorker
        from django.db.models import Q
        from portal.tables import paginate
        search=request.GET.get('fleet_search','').strip()
        state=request.GET.get('fleet_state','')
        if len(search)>100 or len(state)>40:return JsonResponse({'error':'invalid_filter'},status=400)
        query=AccountWorker.objects.select_related('account','slot__host')
        if search:query=query.filter(Q(account__label__icontains=search)|Q(account__owner__email__icontains=search)|Q(code__icontains=search))
        if state:query=query.filter(state=state)
        try:
            page,paging,headers=paginate(request,query,{'account':'account__label','state':'state','failures':'failures','time':'last_success_at'},'account',prefix='fleet_')
        except ValueError:return JsonResponse({'error':'invalid_table_query'},status=400)
        result=status_rows(query=page.object_list,limit=paging['size'])
        result.update(total=paging['count'],paging=paging,headers=headers,offset=page.start_index()-1)

    result['hosts'] = [dict(name=h.name,label=h.label,mode=h.mode,capacity=h.capacity,concurrency=h.concurrency,enabled=h.enabled,heartbeat_at=h.heartbeat_at) for h in WorkerHost.objects.order_by('name')]
    return JsonResponse(result)
