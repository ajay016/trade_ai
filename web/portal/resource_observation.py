from uuid import uuid4
from django.core.exceptions import ValidationError
from django.http import JsonResponse
from django.views.decorators.http import require_http_methods
from .views import allowed
from operations import resource_observation as service
from operations.models import ResourceObservation


@require_http_methods(['GET','POST'])
def observation(request):
    if not allowed(request) or not request.user.is_superuser:
        return JsonResponse({'error':'Owner sign-in and MFA are required.'},status=403)
    try:
        if request.method=='GET':identifier=request.GET.get('run')
        else:
            action=request.POST.get('action');identifier=request.POST.get('run')
            if action=='start':
                identifier=service.start(request.user,request.POST.get('request_id') or uuid4(),
                    seconds=int(request.POST.get('seconds','300')),interval=int(request.POST.get('interval','15'))).pk
            elif action=='tick':service.tick(request.user,identifier)
            elif action=='stop':service.stop(request.user,identifier)
            else:raise ValueError
        result=service.status(request.user,identifier)
    except ResourceObservation.DoesNotExist:
        return JsonResponse({'error':'Observation not found.'},status=404)
    except (ValidationError,ValueError,TypeError):
        return JsonResponse({'error':'The observation could not run. Check for an existing active observation and use a supported duration. Trading was not changed.'},status=400)
    response=JsonResponse(result);response['Cache-Control']='no-store';return response
