from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.db.models import OuterRef, Prefetch, Q, Subquery
from django.http import HttpResponseBadRequest, JsonResponse
from django.shortcuts import get_object_or_404, render
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET, require_POST

from billing.models import BillingAudit
from billing.portal import access
from billing.services import format_subscription_revision
from billing.trial_schedule import controls
from billing.trials import FILTERS, trial_options, decide, pending, requests
from operations.models import TrialNotification, TrialRequest
from .tables import paginate


def _server_name(item):
    # A saved display label can differ from the enrolled Windows server code.
    # Retain multi-server summaries and old records without a linked host.
    if item.host_id and len(item.host_layout) <= 1:
        return item.host.name
    return item.host_label


@never_cache
@require_GET
def queue(request):
    denied = access(request, root=True)
    if denied:
        return denied
    status = request.GET.get('status', 'pending')
    if status not in FILTERS:
        return HttpResponseBadRequest('Unknown trial status.')
    mail = TrialNotification.objects.filter(kind__in=('requested', 'approved')).order_by('pk')
    now = timezone.now()
    latest = BillingAudit.objects.filter(subscription_id=OuterRef('owner__subscription__pk')).order_by('-pk')
    rows = requests(now).filter(status=status).prefetch_related(
        Prefetch('trialnotification_set', queryset=mail, to_attr='customer_mail'))
    if status in ('active', 'expired'):
        change_mail = TrialNotification.objects.filter(change__subscription_id=OuterRef('owner__subscription__pk'))
        rows = rows.select_related('owner__subscription').annotate(
            latest_audit=Subquery(latest.values('pk')[:1]),
            latest_change=Subquery(change_mail.order_by('-pk').values('pk')[:1]))
    query = request.GET.get('q', '').strip()
    if query:
        rows = rows.filter(Q(owner__email__icontains=query) | Q(owner__username__icontains=query))
    try:
        if request.GET.get('request'):
            rows = rows.filter(pk=int(request.GET['request']))
        page, paging, _ = paginate(request, rows, {'date':'submitted_at'}, 'date')
    except ValueError:
        return HttpResponseBadRequest('Invalid request or page.')
    changes = TrialNotification.objects.in_bulk(
        [item.latest_change for item in page if getattr(item, 'latest_change', None)])
    for item in page:
        item.server_name = _server_name(item)
        if status in ('active', 'expired') and (sub := getattr(item.owner, 'subscription', None)):
            item.change_mail = changes.get(item.latest_change)
            item.schedule = controls(sub, now, format_subscription_revision(sub, item.latest_audit))
    return render(request, 'portal/trials.html', {'title':'Free trials', 'rows':page, 'paging':paging,
                  'filters':FILTERS, 'status':status, 'query':query})


@never_cache
@require_GET
def servers(request, pk):
    denied = access(request, root=True)
    if denied:
        return denied
    item = get_object_or_404(pending(), pk=pk)
    query = request.GET.get('q', '').strip().casefold()
    choices, split = trial_options(item.slots, request=item)
    matches = [(host, free) for host, free in choices
               if query in (host.display_name or host.name).casefold() or query in host.name.casefold()]
    page = Paginator(matches, 25).get_page(request.GET.get('page', 1))
    if split:
        layout = Paginator(split['servers'], 25).get_page(request.GET.get('page', 1))
        split.update(servers=list(layout), start=layout.start_index(), count=layout.paginator.count,
                     next=layout.next_page_number() if layout.has_next() else None)
    return JsonResponse({'servers':[{'id':str(host.pk), 'code':host.name,
                                     'name':host.display_name or host.name, 'free':free}
                                    for host, free in page], 'next':page.next_page_number() if page.has_next() else None,
                         'split': split})


@require_POST
def decision(request, pk):
    denied = access(request, root=True)
    if denied:
        return denied
    try:
        item = decide(request.user, pk, request.POST.get('action'), request.POST.get('server') or None,
                      split_token=request.POST.get('split_token'))
    except TrialRequest.DoesNotExist:
        return JsonResponse({'error':'Trial request no longer exists.'}, status=404)
    except ValidationError as exc:
        return JsonResponse({'error':' '.join(exc.messages)}, status=409)
    message = ('Trial request declined.' if item.state == 'declined' else
               f'Trial approved. {item.slots} slot{"s" if item.slots != 1 else ""} reserved on {_server_name(item)}.')
    return JsonResponse({'message':message, 'status':item.state, 'pending':pending().count()})
