"""Read-only setup inventory. A completed setup item is never an order grant."""
from django.conf import settings
from django.db.models import Count, Exists, OuterRef, Q
from django.utils import timezone
from trading.models import TradingAccount
from billing.models import Subscription
from billing.services import owner_plan_exempt
from .models import (AccountWorker, BrokerEnrollment, AccountConfiguration,
                     AccountExecutionApproval, LiveSignalRoute, PlatformControl)
from .services import _root
from portal.tables import paginate


def inventory(actor, request):
    _root(actor)
    search=request.GET.get('search','').strip()
    if len(search)>100:raise ValueError('Search is too long')
    now=timezone.now()
    query=TradingAccount.objects.select_related('owner').annotate(
        has_slot=Exists(AccountWorker.objects.filter(account=OuterRef('pk'),slot__isnull=False)),
        verified=Exists(BrokerEnrollment.objects.filter(account=OuterRef('pk'),enabled=True,
            verified_at__isnull=False,code__in=('DEMO_LOGIN_VERIFIED','LIVE_LOGIN_VERIFIED'))),
        configured=Exists(AccountConfiguration.objects.filter(account=OuterRef('pk'))),
        approved=Exists(AccountExecutionApproval.objects.filter(account=OuterRef('pk'),enabled=True,expires_at__gt=now)),
        subscribed=Exists(Subscription.objects.filter(owner_id=OuterRef('owner_id'))),
        routed=Exists(LiveSignalRoute.objects.filter(account=OuterRef('pk'),enabled=True)))
    if search:query=query.filter(Q(label__icontains=search)|Q(owner__email__icontains=search)|Q(broker__icontains=search))
    page,paging,headers=paginate(request,query,{'account':'label','customer':'owner__email','broker':'broker'},'account')
    from worker_gateway.models import Worker,Credential
    from .account_credentials import SCOPES
    selected=list(page)
    workers=Worker.objects.annotate(account_count=Count('accounts',distinct=True),stream_count=Count('streams',distinct=True)).filter(
        account_count=1,stream_count=0,active=True,accounts__in=selected)
    keyed=set(Credential.objects.filter(worker__in=workers,active=True,expires_at__gt=now,scopes=sorted(SCOPES)).values_list('worker__accounts',flat=True))
    rows=[]
    for account in selected:
        base=f'/controllers/accounts/{account.pk}'
        steps=[
            ('Terminal assigned',account.has_slot,'/controllers/provisioning/'),
            ('Demo connection verified',account.verified,f'/accounts/{account.pk}/connection/'),
            ('Owner access — no plan required',True,'/accounts/') if owner_plan_exempt(account.owner) else ('Subscription record',account.subscribed,'/users/'),
            ('Dedicated transport credential',account.pk in keyed,base+'/configuration/'),
            ('Configuration staged',account.configured,base+'/configuration/'),
            ('Unexpired approval record',account.approved,base+'/configuration/'),
            ('Live message route configured',account.routed,base+'/configuration/'),
        ]
        rows.append(dict(account=str(account.pk),label=account.label,customer=account.owner.email,
            broker=account.broker,environment=account.environment,
            steps=[dict(label=label,recorded=bool(done),url=url) for label,done,url in steps],
            recorded=sum(bool(done) for _,done,_ in steps),runtime_url=base+'/runtime/',
            access_command='.\\web\\.venv\\Scripts\\python.exe web/manage.py product_entry_access --user '+actor.username+' --account '+str(account.pk)))
    control=PlatformControl.objects.filter(pk=1).first()
    return dict(rows=rows,paging=paging,headers=headers,orders_sent=0,
        native_enabled=settings.NATIVE_GRANTS_ENABLED,signals_enabled=settings.LIVE_SIGNALS_ENABLED,
        entries_blocked=not control or control.entries_blocked,
        readiness_verified=False,checked_at=now.isoformat())
