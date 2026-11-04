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
    rows = []
    for command in ExecutionCommand.objects.select_related("batch", "account").order_by("-created_at")[:100]:
        rows.append({"id":str(command.id), "account_label":command.account.label, "action":command.batch.action,
                     "state":command.state, "result_code":command.result_code, "simulated":command.batch.simulated,
                     "snapshot":command.result_snapshot,
                     "created_at":command.created_at.isoformat(), "updated_at":command.updated_at.isoformat(),
                     "transitions":[{"state":t.state, "code":t.code, "at":t.recorded_at.isoformat()} for t in command.transitions.order_by("pk")]})
    return JsonResponse({"commands":rows, "controls_enabled":False, "execution_connected":False})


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
    result = status_rows(offset=offset)
    result['hosts'] = [dict(name=h.name,label=h.label,mode=h.mode,capacity=h.capacity,concurrency=h.concurrency,enabled=h.enabled,heartbeat_at=h.heartbeat_at) for h in WorkerHost.objects.order_by('name')]
    return JsonResponse(result)
