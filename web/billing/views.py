import json
from decimal import Decimal, InvalidOperation
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.contrib.auth import get_user_model
from django.http import JsonResponse
from django.views.decorators.http import require_GET, require_http_methods, require_POST
from accounts.views import authenticated
from .models import Subscription, PackageVersion, ExtensionRequest, BillingAudit
from .services import entitlement, grant_trial, decide_extension, extend_trial, extend_paid_access, issue_invoice, subscription_revision


def package_data(p):
    return {"id":str(p.id),"name":p.name,"version":p.version,"mode":p.mode,
            "price":str(p.price),"currency":p.currency,"bundle_size":p.bundle_size,"active":p.active,
            'billing_type':p.billing_type,'share_percent':str(p.share_percent),'minimum_profit':str(p.minimum_profit)}


@require_GET
@authenticated
def subscription(request):
    sub = Subscription.objects.select_related("package").filter(owner=request.user).first()
    if not sub:
        return JsonResponse({"subscription":None,"payments_connected":False})
    from portal.tables import paginate
    try:invoice_rows,paging,_=paginate(request,sub.invoices.all(),{'time':'period_start','amount':'amount'},'-time',prefix='invoices_')
    except ValueError:return JsonResponse({'error':'invalid_table_query'},status=400)
    invoices = [{"id":str(i.id),"period_start":i.period_start.isoformat(),"period_end":i.period_end.isoformat(),
                 "amount":str(i.amount),"currency":i.currency,"paid_at":i.paid_at.isoformat() if i.paid_at else None,
                 "access_end":i.access_end.isoformat()} for i in invoice_rows]
    return JsonResponse({"subscription":{"id":str(sub.id),"package":package_data(sub.package),
                        **entitlement(sub),"invoices":invoices,"invoice_pages":paging},"payments_connected":False})


@require_http_methods(["GET","POST"])
@authenticated
@transaction.atomic
def packages(request):
    if request.method == "GET":
        rows = PackageVersion.objects.order_by("name","version")
        if not request.user.is_superuser:
            rows = rows.filter(active=True)
        from portal.tables import paginate
        search = request.GET.get('plan_search','').strip()
        state = request.GET.get('plan_state','')
        kind = request.GET.get('plan_type','')
        if len(search)>100 or state not in ('','active','inactive') or kind not in ('','monthly','profit_share'):
            return JsonResponse({'error':'invalid_plan_filter'},status=400)
        if search: rows = rows.filter(name__icontains=search)
        if state: rows = rows.filter(active=state=='active')
        if kind: rows = rows.filter(billing_type=kind)
        try:rows,paging,headers=paginate(request,rows,{'name':'name','version':'version','price':'price'},'name',prefix='packages_')
        except ValueError:return JsonResponse({'error':'invalid_table_query'},status=400)
        return JsonResponse({"packages":[package_data(p) for p in rows],"package_pages":paging,"plan_headers":headers})
    if not request.user.is_superuser:
        return JsonResponse({"error":"root_required"},status=403)
    try:
        body = json.loads(request.body)
        if not isinstance(body,dict) or set(body) != {"name","version","mode","price","currency","bundle_size"}:
            raise ValueError
        if type(body["version"]) is not int or type(body["bundle_size"]) is not int:
            raise ValueError
        price = Decimal(str(body["price"]))
        if not price.is_finite():
            raise ValueError
        package = PackageVersion(name=body["name"],version=body["version"],mode=body["mode"],price=price,
                                 currency=body["currency"],bundle_size=body["bundle_size"])
        package.save()
        BillingAudit.objects.create(actor=request.user,action="package_created",reason="Root created a package version",
                                    after={"package_id":str(package.id),"name":package.name,"version":package.version})
    except (ValueError,TypeError,InvalidOperation,ValidationError,IntegrityError):
        return JsonResponse({"error":"invalid_package","detail":"Check unique name/version, positive price and bundle size."},status=400)
    return JsonResponse({"package":package_data(package)},status=201)


@require_POST
@authenticated
def request_extension(request):
    sub = Subscription.objects.filter(owner=request.user).first()
    if not sub:
        return JsonResponse({"error":"subscription_required"},status=409)
    try:
        body=json.loads(request.body)
        days,reason=body["days"],body["reason"]
        if type(days) is not int or not 1<=days<=366 or not isinstance(reason,str) or not 1<=len(reason.strip())<=300:
            raise ValueError
    except (ValueError,TypeError,KeyError):
        return JsonResponse({"error":"invalid_request"},status=400)
    try:
        with transaction.atomic():
            entry=ExtensionRequest.objects.create(subscription=sub,days=days,reason=reason.strip())
    except IntegrityError:
        return JsonResponse({"error":"request_already_pending"},status=409)
    # A request records intent only. It must never mutate the access deadline.
    return JsonResponse({"id":str(entry.id),"status":"pending","access_changed":False},status=201)


@require_GET
@authenticated
def root_customers(request):
    if not request.user.is_superuser:
        return JsonResponse({"error":"root_required"},status=403)
    from django.db.models import Count
    query=get_user_model().objects.filter(is_superuser=False).select_related('subscription').annotate(account_count=Count('tradingaccount'))
    from accounts.verification import with_verification, summary
    query=with_verification(query)
    paging=None;headers={}
    if request.GET.get('page') or request.GET.get('page_size') or request.GET.get('sort'):
        from portal.tables import paginate
        from django.db.models import Q
        try:
            search=request.GET.get('search','').strip()
            if len(search)>100:raise ValueError
            if search:query=query.filter(Q(username__icontains=search)|Q(email__icontains=search))
            users,paging,headers=paginate(request,query,{'email':'email','name':'username','joined':'date_joined'},'email')
        except (ValueError,OverflowError):return JsonResponse({'error':'invalid_table_query'},status=400)
    else:users=query.order_by('pk')[:100]
    data=[]
    for user in users:
        sub=getattr(user,'subscription',None)
        data.append({"id":str(user.public_id),"username":user.username,"email":user.email,"ever_paid":bool(user.ever_paid_at),"account_count":user.account_count,
                     "verification":summary(user),
                     "subscription":({"id":str(sub.id),"revision":subscription_revision(sub),
                                      "paid_through":sub.paid_through,"trial_end":sub.trial_end,**entitlement(sub)} if sub else None)})
    requests=ExtensionRequest.objects.select_related("subscription__owner").filter(status="pending").order_by("created_at")[:100]
    return JsonResponse({"customers":data,"paging":paging,"headers":headers,"requests":[{"id":str(r.id),"username":r.subscription.owner.username,
                         "days":r.days,"reason":r.reason} for r in requests]})


@require_POST
@authenticated
def root_trial(request):
    if not request.user.is_superuser:
        return JsonResponse({"error":"root_required"},status=403)
    try:
        body=json.loads(request.body)
        owner=get_user_model().objects.get(public_id=body["owner"])
        package=PackageVersion.objects.get(pk=body["package"])
        days=body.get("days")
        if days is not None and (type(days) is not int or not 1<=days<=366):
            raise ValueError
        sub=grant_trial(request.user,owner,package,body.get("slots",1),days=days)
    except (ValueError,TypeError,KeyError,ValidationError,get_user_model().DoesNotExist,PackageVersion.DoesNotExist):
        return JsonResponse({"error":"invalid_trial","detail":"Check eligibility, package, slots and trial duration."},status=400)
    return JsonResponse({"id":str(sub.id),**entitlement(sub)},status=201)


@require_POST
@authenticated
def root_extension_decision(request, request_id):
    if not request.user.is_superuser:
        return JsonResponse({"error":"root_required"},status=403)
    try:
        body=json.loads(request.body)
        if type(body["approve"]) is not bool or not isinstance(body["reason"],str) or not 1<=len(body["reason"].strip())<=300:
            raise ValueError
        item=decide_extension(request.user,request_id,body["approve"],body["reason"])
    except (ValueError,TypeError,KeyError,ValidationError,ExtensionRequest.DoesNotExist):
        return JsonResponse({"error":"invalid_decision","detail":"Request must meet the subscription extension policy."},status=400)
    return JsonResponse({"id":str(item.id),"status":item.status})


@require_POST
@authenticated
@transaction.atomic
def root_direct_extension(request, subscription_id):
    if not request.user.is_superuser:
        return JsonResponse({"error":"root_required"},status=403)
    try:
        body=json.loads(request.body)
        if type(body["days"]) is not int or not 1<=body["days"]<=366 or not isinstance(body["reason"],str) or not 1<=len(body["reason"].strip())<=300:
            raise ValueError
        sub=Subscription.objects.select_for_update().get(pk=subscription_id)
        # Direct grants use an expected deadline to make network retries non-additive.
        expected=body["expected_revision"]
        current=subscription_revision(sub)
        if current != expected:
            return JsonResponse({"error":"deadline_changed","detail":"Refresh before granting another extension."},status=409)
        if sub.paid_through:
            invoice=issue_invoice(sub.id)
            deadline=extend_paid_access(request.user,invoice.id,body["days"],body["reason"]).access_end
        else:
            deadline=extend_trial(request.user,sub.id,body["days"],body["reason"]).trial_end
        sub.refresh_from_db()
    except (ValueError,TypeError,KeyError,ValidationError,Subscription.DoesNotExist):
        return JsonResponse({"error":"invalid_extension","detail":"Check duration, reason and this subscription's extension ceiling."},status=400)
    return JsonResponse({"subscription":entitlement(sub),"revision":subscription_revision(sub),"deadline":deadline})
