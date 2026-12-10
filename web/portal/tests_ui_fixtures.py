"""Synthetic UI-only records. Called solely inside Django's isolated test database."""
import uuid
from datetime import timedelta
from django.utils import timezone
from django.contrib import admin
from trading.models import TradingAccount, BrokerServer, Broker
from billing.models import Invoice, PaymentRoute, PaymentQuote, PaymentClaim, ExtensionRequest, BillingPolicy
from operations import models as ops
from reporting.test_broker_import import fixture_report
from reporting.broker_import import import_capture, fingerprint
from reporting.services import record_deal


def seed_audit(test):
    from django.contrib.auth.models import Group
    Group.objects.create(name='Visual review group')
    now=timezone.now()
    for i in range(12):
        TradingAccount.objects.create(owner=test.a,label=f'Portfolio {i:02} — international account with a long label',broker='Fixture',server='Fixture-Demo',masked_login='***')
        record_deal(test.account,dict(source_id=f'visual-deal-{i}',occurred_at=now-timedelta(minutes=i),kind='trade',origin='bot',currency='USD',symbol='XAUUSD',side='BUY',entry='out',volume='0.02',profit=str(i-6),commission='-1'))
    data=fixture_report()
    test.account.server=data['account']['server']
    test.account.identity_fingerprint=fingerprint('Fixture',test.account.server,data['account']['login'])
    test.account.save();import_capture(test.account,data)
    Broker.objects.get_or_create(name='Fixture International Brokerage')
    invoice=Invoice.objects.create(subscription=test.sub,period_start=now,period_end=now+timedelta(days=30),access_end=now+timedelta(days=31),maximum_access_end=now+timedelta(days=45),amount=25,currency='USDT')
    route=PaymentRoute.objects.create(label='Fixture wallet — synthetic receiving route',method='wallet',network='BEP20',destination='0x'+'1'*40,qr_payload='0x'+'1'*40,created_by=test.owner)
    quote=PaymentQuote.objects.create(invoice=invoice,route=route,amount_usdt=25,expires_at=now+timedelta(days=1),created_by=test.owner)
    PaymentClaim.objects.create(quote=quote,reference='synthetic-long-reference-'+'a'*100)
    ExtensionRequest.objects.create(subscription=test.sub,days=3,reason='Fixture request with enough detail to exercise wrapping and review controls.')
    BillingPolicy.objects.get_or_create(pk=1)
    host=ops.WorkerHost.objects.create(name='visual-audit-host',display_name='Windows host — synthetic capacity record',mode='simulation',capacity=20,concurrency=2)
    slot=ops.TerminalSlot.objects.create(host=host,name='visual-slot',terminal_path='C:/NONEXISTENT-UI-FIXTURE/terminal64.exe',broker='Fixture',server='Fixture-Demo')
    worker=ops.AccountWorker.objects.create(account=test.account,slot=slot,mode='simulation',state='backoff',code='SYNTHETIC_CONNECTION_UNAVAILABLE',failures=2)
    ops.WorkerEvent.objects.create(worker=worker,code='SYNTHETIC_CONNECTION_UNAVAILABLE',generation=1)
    ops.WorkerControlRequest.objects.create(actor=test.owner,worker=worker,request_id=uuid.uuid4(),action='stop',reason='Synthetic saved receipt; no real worker exists.',source='web',result_code='STOP_REQUEST_RECORDED')
    template=ops.BrokerTerminalTemplate.objects.create(host=host,broker='Fixture',sha256='a'*64,size=100,actor=test.owner)
    ops.TerminalPreparation.objects.create(account=test.account,template=template,slot=slot,actor=test.owner,code='PREPARATION_FAILED',detail='Synthetic path unavailable; no executable created.')
    stream=ops.SignalStream.objects.create(name='visual-audit-replay')
    ops.SignalRoute.objects.create(stream=stream,account=test.account,actor=test.owner)
    envelope=ops.SignalEnvelope.objects.create(stream=stream,sequence=1,event_key=uuid.uuid4(),provider_message_id=1,kind='new',text='Synthetic message for visual review only',published_at=now,digest='a'*64,actor=test.owner)
    delivery=ops.SignalDelivery.objects.create(envelope=envelope,account=test.account,state='replay_done')
    binding=ops.InterpretationBinding.objects.create(stream=stream,provider='fixture',chat_id=-1,actor=test.owner)
    interpretation=ops.AccountInterpretation.objects.create(account=test.account,binding=binding,sequence=1,code='SYNTHETIC_REVIEW_ONLY')
    result=ops.InterpretationResult.objects.create(interpretation=interpretation,delivery=delivery,grammar='visual-fixture',result={'status':'review','detail':'Not executable'})
    intent=ops.AccountOrderIntent.objects.create(account=test.account,source=result,request_key=uuid.uuid4(),semantic_key='a'*64,allocation=1,operation='open',request={'fixture':True},digest='b'*64,valid_until=now,rehearsal=True,state='expired')
    ops.OrderIntentEvent.objects.create(intent=intent,code='SYNTHETIC_UNSENT',state='expired')
    ops.AccountRuntimeControl.objects.create(account=test.account,desired='stopped')
    ops.RuntimeControlEvent.objects.create(account=test.account,actor=test.owner,request_id=uuid.uuid4(),action='stop',reason='Synthetic record only',source='web',revision=1)
    ops.TerminalResourceSample.objects.create(actor=test.owner,request_id=uuid.uuid4(),report={'machine':'Synthetic Windows host','terminal_count':1,'logical_processors':8,'elapsed_seconds':2,'available_bytes':8000000000,'physical_bytes':16000000000,'terminals':[{'pid':321,'rss_bytes':200000000,'private_bytes':180000000,'handles':140,'machine_cpu_percent':2.5,'matching_slots':[{'host':host.label,'slot':slot.name}]}]})
    # Include maintenance lists and real populated detail forms, not only its landing page.
    from django.test import RequestFactory
    from django.contrib.admin.models import CHANGE, LogEntry
    request=RequestFactory().get('/admin/')
    request.user=test.owner
    paths=['/admin/', '/admin/password_change/']
    for model, model_admin in admin.site._registry.items():
        app_path=f'/admin/{model._meta.app_label}/'
        if app_path not in paths:
            paths.append(app_path)
        stem=f'/admin/{model._meta.app_label}/{model._meta.model_name}/'
        paths.append(stem)
        obj=model.objects.first()
        if obj:
            if model._meta.model_name in ('user','packageversion','invoice'):
                LogEntry.objects.log_actions(user_id=test.owner.pk,queryset=model.objects.filter(pk=obj.pk),
                    action_flag=CHANGE,change_message='Updated in the isolated panel review.')
            detail=stem+str(obj.pk)+'/'
            paths.extend([detail+'change/',detail+'history/'])
            if model_admin.has_delete_permission(request,obj):
                paths.append(detail+'delete/')
            if model._meta.model_name=='user':
                paths.append(detail+'password/')
        if model_admin.has_add_permission(request):
            paths.append(stem+'add/')
    return paths
