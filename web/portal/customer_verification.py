from django.contrib import messages
from django.http import JsonResponse, HttpResponse, Http404
from django.shortcuts import redirect
from django.template.loader import render_to_string
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST
from django.core.exceptions import ValidationError
from accounts.models import User
from accounts.verification import send_for_customer, with_verification, summary
from .views import allowed


@never_cache
@require_POST
def send(request, customer_id):
    if not allowed(request):
        if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            return JsonResponse({'detail':'Your session expired. Sign in again before sending.'}, status=401)
        return redirect('/login/')
    if not request.user.is_superuser:
        return HttpResponse('Administrator access required.', status=403)
    status = 200
    try:
        result = send_for_customer(request.user, customer_id)
        if not result['sent']: status = 503
    except User.DoesNotExist:
        raise Http404 from None
    except ValidationError as exc:
        result = {'sent':False, 'detail':exc.messages[0]}
        status = 400
    user = with_verification(User.objects.filter(team_membership__isnull=True)).get(public_id=customer_id)
    customer = {'id':str(user.public_id), 'verification':summary(user)}
    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        return JsonResponse({**result, 'html':render_to_string('portal/customer_verification.html', {'customer':customer}, request=request)},status=status)
    (messages.success if result['sent'] else messages.error)(request,result['detail'])
    return redirect('/users/')
