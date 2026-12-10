"""Commands used only by the isolated one-PC demo acceptance."""
import json
import sys
from uuid import uuid4
from django.conf import settings
from django.contrib.auth import get_user_model
from operations import remote_hosts
from operations.models import WorkerHost, AccountRuntimeControl, AccountWorker, BrokerEnrollment
from trading.models import TradingAccount

def main():
    if settings.DATABASES['default']['NAME']!='tradehum_phase1_local':
        raise RuntimeError('Isolated acceptance database required')
    data=json.load(sys.stdin)
    name=data['name']
    if not name.startswith('phase2-demo-'):
        raise RuntimeError('Invalid fixture')
    user=get_user_model()
    action=data['action']
    if action=='reuse':
        owner=user.objects.get(username=name,is_active=False)
        host=WorkerHost.objects.get(name=name,enabled=False)
        account=TradingAccount.objects.get(owner=owner,environment='demo')
        if not BrokerEnrollment.objects.filter(account=account,host=host,enabled=False).exists():
            raise RuntimeError('Only a retired demo fixture can be reused')
        owner.is_active=True; owner.save(update_fields=['is_active'])
        host.enabled=True; host.save(update_fields=['enabled'])
        return {'invitation':remote_hosts.invite(owner,host.pk)}
    if action=='new':
        from operations.host_setup import save_host
        owner=user.objects.create_superuser(name,name+'@example.invalid')
        host=save_host(owner,name,'Phase 2 isolated demo',1,1)
        return {'invitation':remote_hosts.invite(owner,host.pk)}
    owner=user.objects.get(username=name)
    host=WorkerHost.objects.get(name=name)
    if action=='bind':
        from trading.services import create_draft_account
        from operations import provisioning,enrollment,automation
        template=remote_hosts.pin_template(owner,host,data['broker'],data['sha256'],data['size'])
        automation.install_broker_policy(owner,template.pk,json.dumps(data['policy']))
        existing=TradingAccount.objects.filter(owner=owner,label='Phase 2 demo',environment='demo',broker=data['broker'],server=data['server']).first()
        if existing:
            account=existing
        elif data['broker']=='Exness':
            account,_=create_draft_account(owner,{'label':'Phase 2 demo','broker':data['broker'],'server':data['server'],
                        'login':data['login'],'environment':'demo','request_id':str(uuid4())})
        elif data['broker']=='IC Markets' and data['server']=='ICMarketsSC-Demo':
            # Fixture for an existing legacy demo. New customer registration remains Exness only.
            import hashlib,hmac
            from django.db import transaction
            from trading.identity_claims import reserve_key,assign
            from operations.fleet import enqueue
            raw=json.dumps([data['broker'].lower(),data['server'].lower(),str(int(data['login']))]).encode()
            with transaction.atomic():
                key=reserve_key(data['server'],data['login'])
                account=TradingAccount.objects.create(owner=owner,label='Phase 2 demo',broker=data['broker'],
                    server=data['server'],environment='demo',masked_login='***',identity_claim_key=key,
                    pending_fingerprint=hmac.new(settings.ACCOUNT_FINGERPRINT_KEY.encode(),raw,hashlib.sha256).hexdigest())
                assign(key,account)
                enqueue(account)
        else:
            raise ValueError('Unsupported acceptance demo')
        from trading.lot_rules import defaults
        account.lot_overrides=[[str(k),'0.01'] for k in defaults()]
        account.channel_lot_increases=False
        account.save(update_fields=['lot_overrides','channel_lot_increases'])
        if not existing:
            provisioning.prepare(owner,account.pk,template.pk)
        enrollment.enroll(owner,account.pk,data['login'],data['password'])
        return {'account':str(account.pk)}
    if action=='retire':
        from django.utils import timezone
        from operations.models import AccountExecutionApproval,AccountLease
        accounts=TradingAccount.objects.filter(owner=owner,environment='demo')
        AccountExecutionApproval.objects.filter(account__in=accounts).update(enabled=False)
        AccountRuntimeControl.objects.filter(account__in=accounts).update(desired='stopped')
        AccountLease.objects.filter(account__in=accounts).update(expires_at=timezone.now())
        from worker_gateway.models import Worker
        Worker.objects.filter(label=name+'-publisher').update(active=False)
        remote_hosts.revoke(owner,host.pk)
        BrokerEnrollment.objects.filter(account__in=accounts).update(protected_secret=b'',enabled=False)
        host.enabled=False
        host.save(update_fields=['enabled'])
        owner.is_active=False
        owner.save(update_fields=['is_active'])
        return {'retired':True}
    a=TradingAccount.objects.get(owner=owner,environment='demo',label='Phase 2 demo')
    if action=='publisher':
        from operations.models import LiveSignalRoute
        from operations.entry_control import group_size
        from worker_gateway.models import Worker
        from worker_gateway.security import issue_key
        route=LiveSignalRoute.objects.get(account=a,enabled=True)
        if (route.stream.interpretationbinding.chat_id!=-1009876501234 or group_size()!=2 or
                LiveSignalRoute.objects.filter(stream=route.stream,enabled=True).exclude(account=a).exists()):
            raise ValueError('Expected a private two-leg acceptance route')
        w=Worker.objects.create(label=name+'-publisher')
        w.streams.add(route.stream)
        key,secret=issue_key(w,['signals.publish'],days=1)
        return {'key':str(key.pk),'secret':secret,'stream':route.stream_id}
    if action=='delivery':
        from operations.models import LiveSignalDelivery
        delivery=LiveSignalDelivery.objects.filter(account=a,receipt__payload__message_id=data['message']).first()
        if not delivery:
            return {'state':'waiting'}
        result={'state':delivery.state,'outcome':delivery.outcome,'decision':delivery.decision}
        if delivery.state=='done':
            from django.test import Client,override_settings
            # Exercise the owner-facing page in a fixture session independently of the login/MFA flow.
            with override_settings(REQUIRE_ROOT_MFA=False):
                client=Client(HTTP_HOST='localhost')
                client.force_login(owner)
                page=client.get(f'/accounts/{a.pk}/signals/?message={data["message"]}')
                html=page.content.decode()
                result['page_status']=page.status_code
                result['tickets_rendered']=[leg['order'] for leg in delivery.decision.get('legs',[])
                    if leg.get('order') and f"order {leg['order']}" in html]
        return result
    if action=='status':
        from operations.models import AccountLease
        from django.utils import timezone
        w=AccountWorker.objects.get(account=a)
        e=BrokerEnrollment.objects.get(account=a)
        lease=AccountLease.objects.filter(account=a,expires_at__gt=timezone.now()).first()
        return {'epoch':lease.epoch if lease else None,'code':e.code,'snapshot':w.snapshot,'capabilities':e.capabilities,'lease':
            AccountLease.objects.filter(account=a,expires_at__gt=timezone.now()).exists()}
    if action=='activate':
        from operations.automation import set_automation
        set_automation(owner,a.pk,True)
        return {'requested':True}
    raise ValueError('Unrecognized acceptance operation')

print(json.dumps(main()))
