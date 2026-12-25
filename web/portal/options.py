from django.contrib.auth import get_user_model
from django.db.models import Q
from django.http import JsonResponse
from django.views.decorators.http import require_GET
from accounts.views import authenticated
from trading.models import TradingAccount
from billing.models import PackageVersion,Invoice


@require_GET
@authenticated
def options(request,kind):
    try:
        term=request.GET.get('q','').strip()
        page=int(request.GET.get('page','1'))
        if len(term)>100 or not 1<=page<=4000:raise ValueError
    except ValueError:return JsonResponse({'error':'invalid_search'},status=400)
    if kind=='brokers':
        from trading.catalogue import registration_brokers
        query=registration_brokers().filter(name__icontains=term).order_by('name','pk')
        convert=lambda row:dict(id=str(row.pk),text=row.name)
    elif kind=='broker-servers':
        from trading.models import BrokerServer
        query=BrokerServer.objects.filter(active=True).filter(Q(broker__icontains=term)|Q(server__icontains=term)).order_by('broker','server','pk')
        if 'environment' in request.GET:
            mode = request.GET['environment']
            if mode not in ('demo', 'live'):
                return JsonResponse({'error':'invalid_environment'}, status=400)
            query = query.filter(environment=mode)
        convert=lambda row:dict(id=str(row.pk),text=str(row))
    elif kind=='worker-presets':
        if not request.user.is_superuser:return JsonResponse({'error':'owner_required'},status=403)
        from django.core.exceptions import ValidationError
        from operations.worker_release import compatible_presets
        try:
            query=compatible_presets().exclude(template__host__name=request.GET.get('machine','')).filter(
                Q(template__broker__icontains=term)|Q(template__host__name__icontains=term)|
                Q(template__host__display_name__icontains=term)|Q(policy__settings__expected_server__icontains=term)
            ).order_by('template__broker','pk')
        except ValidationError:
            return JsonResponse({'results':[],'more':False})
        convert=lambda row:dict(id=str(row.pk),text=' · '.join([row.template.broker,
            row.policy.get('settings',{}).get('expected_server',''),row.template.host.label]))
    elif kind in ('worker-hosts','preparation-hosts','broker-templates'):
        if not request.user.is_superuser:return JsonResponse({'error':'owner_required'},status=403)
        from operations.models import WorkerHost, BrokerTerminalTemplate
        if kind=='broker-templates':
            query=BrokerTerminalTemplate.objects.select_related('host').filter(
                Q(broker__icontains=term)|Q(host__name__icontains=term)|Q(host__display_name__icontains=term)).order_by('broker','host__name','pk')
            convert=lambda row:dict(id=str(row.pk),text=('Shared MT5 base' if row.broker=='*' else row.broker)+' · '+row.host.label)
        else:
            query=WorkerHost.objects.filter(Q(name__icontains=term)|Q(display_name__icontains=term)).order_by('name','pk')
            if kind=='preparation-hosts':
                query=query.filter(enabled=True,mode='mt5_readonly')
            convert=lambda row:dict(id=str(row.pk),text=row.label)
    elif kind=='streams':
        if not request.user.is_superuser:return JsonResponse({'error':'owner_required'},status=403)
        from operations.models import SignalStream
        query=SignalStream.objects.filter(name__icontains=term).order_by('name','pk')
        convert=lambda row:dict(id=row.name,text=row.name)
    elif kind in ('fleet-accounts','demo-fleet-accounts'):
        if not request.user.is_superuser:return JsonResponse({'error':'owner_required'},status=403)
        query=TradingAccount.objects.select_related('owner').filter(Q(label__icontains=term)|Q(broker__icontains=term)|Q(owner__email__icontains=term)).order_by('label','pk')
        if kind=='demo-fleet-accounts':query=query.filter(environment='demo')
        convert=lambda row:dict(id=str(row.pk),text=row.label+' · '+row.broker+' · '+row.owner.email)
    elif kind in ('accounts','demo-accounts'):
        from trading.workspace_scope import accounts as scoped_accounts
        query=scoped_accounts(request).filter(Q(label__icontains=term)|Q(broker__icontains=term)).order_by('label','pk')
        if kind=='demo-accounts':query=query.filter(environment='demo')
        convert=lambda row:dict(id=str(row.pk),text=row.label+' · '+row.broker)
    elif kind in ('payment-routes','unprepared-accounts','existing-terminals'):
        if not request.user.is_superuser:return JsonResponse({'error':'owner_required'},status=403)
        if kind=='payment-routes':
            from billing.models import PaymentRoute
            query=PaymentRoute.objects.filter(active=True,label__icontains=term).order_by('label','pk')
            convert=lambda row:dict(id=str(row.pk),text=row.label+' · '+row.network)
        else:
            from operations.models import AccountWorker
            query=AccountWorker.objects.filter(mode='mt5_readonly',enabled=True,account__environment__in=('demo','live'),account__owner__is_active=True).select_related('account')
            query=query.filter(slot__isnull=True) if kind=='unprepared-accounts' else query.filter(slot__isnull=False,account__terminalpreparation__isnull=True)
            query=query.filter(Q(account__label__icontains=term)|Q(account__broker__icontains=term)).order_by('account__label','pk')
            convert=lambda row:dict(id=str(row.pk),text=row.account.label+' · '+row.account.broker)
    elif kind=='customers':
        if not request.user.is_superuser:return JsonResponse({'error':'owner_required'},status=403)
        query=get_user_model().objects.filter(is_superuser=False).exclude(
            team_membership__isnull=False, team_membership__accepted_at=None
        ).filter(Q(email__icontains=term)|Q(username__icontains=term)).order_by('email','pk')
        convert=lambda row:dict(id=str(row.public_id),text=row.email or row.username)
    elif kind=='directory-countries':
        if not request.user.is_superuser:return JsonResponse({'error':'owner_required'},status=403)
        from accounts.models import Country
        query=Country.objects.filter(Q(name__icontains=term)|Q(code__iexact=term)).order_by('name','code')
        convert=lambda country:dict(id=country.code,text=country.name)
    elif kind=='directory-packages':
        if not request.user.is_superuser:return JsonResponse({'error':'owner_required'},status=403)
        # Keep retired names searchable without repeating every price revision.
        query=PackageVersion.objects.filter(name__icontains=term).order_by('name').values_list('name',flat=True).distinct()
        convert=lambda name:dict(id=name,text=name)
    elif kind=='packages':
        query=PackageVersion.objects.filter(active=True,name__icontains=term).order_by('name','pk')
        convert=lambda row:dict(id=str(row.pk),text=str(row))
    elif kind=='invoices':
        query=Invoice.objects.select_related('subscription__owner').filter(subscription__owner__email__icontains=term)
        if not request.user.is_superuser:query=query.filter(subscription__owner=request.user)
        query=query.order_by('-period_start','pk')
        convert=lambda row:dict(id=str(row.pk),text=row.subscription.owner.email+' · '+str(row.amount)+' '+row.currency)
    else:return JsonResponse({'error':'not_found'},status=404)
    rows=list(query[(page-1)*25:page*25+1])
    results=[convert(row) for row in rows[:25]]
    if kind in ('directory-packages','directory-countries') and page==1 and not term:
        results.insert(0,dict(id='',text='All packages' if kind=='directory-packages' else 'All countries'))
    return JsonResponse({'results':results,'more':len(rows)>25})
