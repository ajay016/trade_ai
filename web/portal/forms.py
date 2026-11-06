"""HTML form specifications map only to an explicit allowlist of existing APIs."""
from datetime import datetime, timezone
from uuid import UUID, uuid4
from accounts import views as accounts
from billing import views as billing
from billing import payment_views as payments


def field(name, label, type="text", value="", options=None, required=True):
    options_url='/workspace/options/'+{'owner':'customers','package':'packages','invoice':'invoices','route':'payment-routes'}.get(name,'')+'/' if type=='select' and name in ('owner','package','invoice','route') else ''
    return dict(name=name,label=label,type=type,value=value,options=options,required=required,options_url=options_url)


def form(action, title, fields, target="", note=""):
    return dict(action=action,title=title,fields=fields,target=target,note=note)


# Conversion is explicit: submitted arbitrary fields cannot select a handler,
# grant owner privileges, set payment status or change an execution command.
ACTIONS = {
 "account":(accounts.accounts,"accounts",None,"label broker server login environment request_id",{}),
 "package":(billing.packages,"packages",None,"name version mode price currency bundle_size",{"version":"int","bundle_size":"int"}),
 "request_extension":(billing.request_extension,"subscription",None,"days reason",{"days":"int"}),
 "trial":(billing.root_trial,"users",None,"owner package slots days",{"slots":"int","days":"optional_int"}),
 "extend":(billing.root_direct_extension,"users","subscription_id","days reason expected_revision",{"days":"int"}),
 "extension_decision":(billing.root_extension_decision,"users","request_id","approve reason",{"approve":"bool"}),
 "route":(payments.routes,"packages",None,"label method network destination qr_payload receiving_verified",{"receiving_verified":"bool"}),
 "retire":(payments.retire_route,"packages","route_id","reason",{}),
 "invoice":(payments.invoices,"packages",None,"owner package slots",{"slots":"int"}),
 "quote":(payments.quotes,"packages",None,"invoice route amount_usdt expires_at",{"expires_at":"date"}),
 "claim":(payments.claims,"subscription",None,"quote reference",{}),
 "review":(payments.reviews,"packages","claim_id","approve reason verified_reference received_amount_usdt received_at credited_confirmed",{"approve":"bool","credited_confirmed":"bool","received_at":"optional_date"}),
}


def decode(action, post):
    view, destination, target_name, names, types = ACTIONS[action]
    payload={name:post.get(name,"") for name in names.split()}
    if action=='account' and post.get('broker_profile') and post.get('server_entry')!='custom':
        from trading.models import BrokerServer
        from django.core.exceptions import ValidationError
        try:profile=BrokerServer.objects.get(pk=post['broker_profile'],active=True)
        except (BrokerServer.DoesNotExist,ValueError):raise ValidationError('Choose an available broker server') from None
        payload.update(broker=profile.broker,server=profile.server,environment=profile.environment)
    for name, kind in types.items():
        value=payload[name]
        if kind=='int': payload[name]=int(value)
        elif kind=='optional_int': payload[name]=int(value) if value else None
        elif kind=='bool':
            if value not in ('','false','true','on'):raise ValueError('Invalid boolean')
            payload[name]=value in ('true','on')
        elif 'date' in kind:
            # Form labels explicitly say UTC, so no browser timezone guess can
            # silently shift verified receipt time or quote validity.
            payload[name]=datetime.fromisoformat(value).replace(tzinfo=timezone.utc).isoformat() if value else None
    kwargs={target_name:UUID(post.get('target',''))} if target_name else {}
    return view, destination, payload, kwargs


def account_form():
    from trading.models import BrokerServer
    active = BrokerServer.objects.filter(active=True)
    server_modes = set(active.order_by().values_list('environment', flat=True).distinct())
    if server_modes:
        # Native fallback offers the first page. The searchable widget pages the full catalogue.
        servers = active.order_by('broker','server','pk')[:25]
        profile=field('broker_profile','MT5 server','select',options=[(str(row.pk), str(row)) for row in servers])
        profile['options_url']='/workspace/options/broker-servers/'
        spec = form('account','Register account details',[field('label','Account label'),profile,
            field('login','MT5 login'),field('request_id','','hidden',str(uuid4()))],
            note='Choose a Demo or Real server. Registration does not enable trading; connection and readiness are shown separately.')
        spec['server_modes'] = server_modes
        return spec
    return form('account','Register account details',[
        field('label','Account label'),field('broker','Broker name'),field('server','MT5 server'),
        field('login','MT5 login'),field('environment','Environment','select',options=[('demo','Demo'),('live','Live metadata only')]),
        field('request_id','','hidden',str(uuid4()))],note='Reserves a subscribed account slot. No password, broker connection or order is sent.')


def package_form():
    return form('package','Publish plan',[
        field('name','Plan name'),field('version','Version','number',1),
        field('mode','Billing mode','select',options=[('bundle','Account bundle'),('per_account','Per account (size 1)')]),
        field('price','Monthly price','number'),field('currency','Currency','text','USDT'),field('bundle_size','Accounts per bundle','number',4)],note='Publish a new version to change pricing. Existing subscriptions keep their current terms.')


def payment_forms(data,customers,packages):
    forms=[]
    for method,label in [('wallet','USDT wallet'),('binance_pay','Binance Pay')]:
        fields=[field('label','Route name'),field('method','','hidden',method),
          field('network','Receiving network','select',options=list(data['networks'].items())) if method=='wallet' else field('network','','hidden',''),
          field('destination','Receiving wallet address' if method=='wallet' else 'Binance receiving UID / Pay ID'),
          field('qr_payload','Original Binance Pay receive/share link','url',required=False) if method=='binance_pay' else field('qr_payload','','hidden',''),
          field('receiving_verified','I verified these receiving details in my Binance account.','checkbox')]
        forms.append(form('route','Save '+label+' receiving instructions',fields,note='Verify asset, network and destination before publishing. Network presets do not confirm account availability.'))
    forms.append(form('invoice','Create invoice',[
        field('owner','Invoice customer','select',options=[(c['id'],c['username']) for c in customers]),
        field('package','Invoice package','select',options=[(p['id'],p['name']) for p in packages]),field('slots','Invoice account slots','number',1)]))
    forms.append(form('quote','Publish USDT quote',[
        field('invoice','Invoice','select',options=[(i['id'],f"{i['username']} · {i['currency']} {i['amount']}") for i in data['invoices']]),
        field('route','Quote receiving route','select',options=[(r['id'],r['label']+' · '+r['network_label']) for r in data['routes'] if r['active']]),
        field('amount_usdt','Quoted USDT amount','number'),field('expires_at','Quote expires (UTC)','datetime-local')]))
    return forms


def receipt_form(claim):
    return form('review','Save receipt decision',[
        field('approve','Receipt decision','select',options=[('false','Reject claim'),('true','Approve verified receipt')]),
        field('verified_reference','Verified Binance transaction reference',value=claim['reference'],required=False),
        field('received_amount_usdt','Actually credited USDT','number',claim['quote']['amount_usdt'],required=False),
        field('received_at','Receipt time (UTC)','datetime-local',required=False),
        field('credited_confirmed','I checked the credited receipt, USDT, network, receiving destination, amount and time in Binance.','checkbox',required=False),
        field('reason','Review reason','textarea')],target=claim['id'],note='Approval requires every receipt field and independent verification. A customer reference is not proof.')
