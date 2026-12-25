import json
from decimal import Decimal, InvalidOperation
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.contrib.auth import get_user_model
from django.http import JsonResponse
from django.views.decorators.http import require_GET, require_http_methods, require_POST
from accounts.views import authenticated
from .models import Subscription, PackageVersion, ExtensionRequest, BillingAudit
from .services import entitlement, decide_extension, extend_trial, extend_paid_access, issue_invoice, subscription_revision


def customer_subscription_state(sub, *, at=None):
    from .customer_access import trading_access
    from .presentation import first_payment_invoice, subscription_display
    access = trading_access(sub.owner, sub, at=at)
    return {**access, **subscription_display(sub, access, first_payment_invoice(sub))}


def package_data(p):
    return {"id":str(p.id),"catalogue_id":str(p.catalogue_key or p.id),"name":p.name,"version":p.version,"mode":p.mode,
            "price":str(p.price),"effective_price":str(p.effective_price),"discount":p.discount(),"currency":p.currency,"bundle_size":p.bundle_size,"active":p.active,
            'removed':p.removed_at is not None,'billing_type':p.billing_type,'share_percent':str(p.share_percent),'minimum_profit':str(p.minimum_profit)}


@require_GET
@authenticated
def subscription(request):
    from django.conf import settings
    from .payment_providers import get_provider
    try:
        get_provider(settings.CRYPTO_PROVIDER).configuration()
        gateway_ready = True
    except ValidationError:
        gateway_ready = False
    sub = Subscription.objects.select_related("package", "owner").filter(owner=request.user).first()
    if not sub:
        return JsonResponse({"subscription":None,"payments_connected":gateway_ready})
    from portal.tables import paginate
    from .presentation import invoice_rows, invoice_state
    try:rows,paging,_=paginate(request,invoice_rows(sub.invoices.all()),{'time':'period_start','amount':'amount'},'-time',prefix='invoices_')
    except ValueError:return JsonResponse({'error':'invalid_table_query'},status=400)
    invoices = [{"id":str(i.id),"period_start":i.period_start.isoformat(),"period_end":i.period_end.isoformat(),
                 "amount":str(i.amount),"discount":i.discount_terms,"currency":i.currency,"paid_at":i.paid_at.isoformat() if i.paid_at else None,
                 "withdrawn":i.withdrawn, "review_required":i.review_required,
                 "payment_status":invoice_state(i)[1], "deadline":i.deadline,
                 "access_end":i.access_end.isoformat()} for i in rows]
    return JsonResponse({"subscription":{"id":str(sub.id),"package":package_data(sub.package),
                        **customer_subscription_state(sub),"invoices":invoices,"invoice_pages":paging},"payments_connected":gateway_ready})


@require_http_methods(["GET","POST"])
@authenticated
@transaction.atomic
def packages(request):
    if request.method == "GET":
        rows = PackageVersion.objects.filter(historical_terms=False).order_by("name","version")
        if not request.user.is_superuser:
            rows = rows.filter(active=True)
        from portal.tables import paginate
        search = request.GET.get('plan_search','').strip()
        state = request.GET.get('plan_state','')
        kind = request.GET.get('plan_type','')
        if len(search)>100 or state not in ('','active','inactive','removed') or kind not in ('','monthly','profit_share'):
            return JsonResponse({'error':'invalid_plan_filter'},status=400)
        if search: rows = rows.filter(name__icontains=search)
        rows = rows.filter(removed_at__isnull=state != 'removed')
        if state in ('active', 'inactive'): rows = rows.filter(active=state=='active')
        if kind: rows = rows.filter(billing_type=kind)
        try:rows,paging,headers=paginate(request,rows,{'name':'name','version':'version','price':'price'},'name',prefix='packages_')
        except ValueError:return JsonResponse({'error':'invalid_table_query'},status=400)
        return JsonResponse({"packages":[package_data(p) for p in rows],"package_pages":paging,"plan_headers":headers})
    if not request.user.is_superuser:
        return JsonResponse({"error":"root_required"},status=403)
    try:
        body = json.loads(request.body)
        if not isinstance(body,dict) or set(body) - {'version', 'description', *PackageVersion.DISCOUNT_FIELDS} != {"name","mode","price","currency","bundle_size"}:
            raise ValueError
        if ("version" in body and (type(body["version"]) is not int or body["version"] != 1)) or type(body["bundle_size"]) is not int:
            raise ValueError
        price = Decimal(str(body["price"]))
        if not price.is_finite():
            raise ValueError
        from .commercial import publish_package
        values = {k:v for k,v in body.items() if k not in PackageVersion.DISCOUNT_FIELDS or v not in ('', None)}
        values['price'] = price
        package = publish_package(request.user, **values)
    except ValidationError as exc:
        errors = [error for values in getattr(exc, 'error_dict', {}).values() for error in values]
        detail = ('Another package already uses that name.' if any(error.code == 'unique_together' for error in errors)
                  else ' '.join(exc.messages))
        return JsonResponse({"error":"invalid_package","detail":detail},status=400)
    except (ValueError,TypeError,InvalidOperation,IntegrityError):
        return JsonResponse({"error":"invalid_package","detail":"Check the package name, price and account allowance."},status=400)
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
def root_customers(request, *, payment_choices=False):
    if not request.user.is_superuser:
        return JsonResponse({"error":"root_required"},status=403)
    from django.db.models import Count, OuterRef, Prefetch, Subquery
    from django.utils import timezone
    from .services import format_subscription_revision, with_entitlement_facts
    from .trial_schedule import controls as trial_controls

    # One entitlement snapshot for this page only. Writes still recheck the latest audit.
    now = timezone.now()
    latest_audit = BillingAudit.objects.filter(subscription_id=OuterRef("pk")).order_by("-pk")
    subscriptions = with_entitlement_facts(
        Subscription.objects.select_related("package"), now
    ).annotate(directory_latest_audit=Subquery(latest_audit.values("pk")[:1]))
    query=get_user_model().objects.filter(is_superuser=False).exclude(
        team_membership__isnull=False, team_membership__accepted_at=None
    ).prefetch_related(Prefetch('subscription', queryset=subscriptions)).annotate(account_count=Count('tradingaccount'))
    from accounts.verification import with_verification, summary
    query=with_verification(query)
    from .customer_directory import directory, FILTERS
    paging=None;headers={};controls={}
    if payment_choices:
        # The payment form has its own filters and historically used this selection order.
        users=query.order_by('pk')[:100]
    elif any(key in request.GET for key in ('page','page_size','sort','search','package','country','joined_from','joined_to',*FILTERS)):
        try:
            users,paging,headers,controls=directory(request,query,now)
        except (ValueError,OverflowError):
            return JsonResponse({'error':'invalid_table_query','detail':'Check the customer filters and date range. The start date must be on or before the end date.'},status=400)
    else:users=query.order_by('-date_joined','pk')[:100]
    data=[]
    for user in users:
        sub=getattr(user,'subscription',None)
        revision = format_subscription_revision(sub, sub.directory_latest_audit) if sub else None
        data.append({"trial_schedule":trial_controls(sub, now, revision),"id":str(user.public_id),"username":user.username,"email":user.email,"ever_paid":bool(user.ever_paid_at),"account_count":user.account_count,
                     "name":user.get_full_name() or user.username, "joined":user.date_joined,
                     "country":getattr(user,'directory_country',None),
                     "source":FILTERS['source'].get(getattr(user,'directory_source',None)),
                     "trial":getattr(user,'directory_trial',None),
                     "verification":summary(user),
                     "subscription":({"id":str(sub.id),"revision":revision,"package":sub.package.name,
                                      "package_type":sub.package.get_billing_type_display(),
                                      "paid_through":sub.paid_through,"trial_end":sub.trial_end,**customer_subscription_state(sub, at=now)} if sub else None)})
    requests=ExtensionRequest.objects.select_related("subscription__owner").filter(status="pending").order_by("created_at","pk")
    from portal.tables import paginate_ordered
    try:
        requests, request_page=paginate_ordered(request,requests,prefix='extension_',default_size=10 if paging else 100)
    except ValueError:
        return JsonResponse({'error':'invalid_table_query'},status=400)
    return JsonResponse({"customers":data,"paging":paging,"headers":headers,"directory":controls,"request_page":request_page,"requests":[{"id":str(r.id),"username":r.subscription.owner.username,
                         "days":r.days,"reason":r.reason} for r in requests]})


@require_POST
@authenticated
def root_trial(request):
    if not request.user.is_superuser:
        return JsonResponse({"error":"root_required"},status=403)
    try:
        body=json.loads(request.body)
        owner=get_user_model().objects.exclude(team_membership__isnull=False,
                                               team_membership__accepted_at=None).get(public_id=body["owner"])
        package=PackageVersion.objects.get(pk=body["package"])
        days=body.get("days")
        if days is not None and (type(days) is not int or not 1<=days<=366):
            raise ValueError
        from .services import grant_trial
        sub = grant_trial(request.user, owner, package, body.get('slots', 1), days=days)
    except ValidationError as exc:
        return JsonResponse({"error":"invalid_trial", "detail":" ".join(exc.messages)}, status=400)
    except (ValueError,TypeError,KeyError,get_user_model().DoesNotExist,PackageVersion.DoesNotExist):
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


@require_POST
@authenticated
def root_trial_schedule(request, subscription_id):
    from .services import format_subscription_revision
    from .trial_schedule import adjust
    if not request.user.is_superuser:
        return JsonResponse({"error": "root_required"}, status=403)
    try:
        body = json.loads(request.body)
        keys = {"action", "reason", "expected_revision"}
        if not isinstance(body, dict) or not keys <= body.keys() <= keys | {"end_at", "confirmed"}:
            raise ValueError
        sub, audit = adjust(request.user, subscription_id, **body)
    except Subscription.DoesNotExist:
        return JsonResponse({"detail": "Subscription no longer available."}, status=404)
    except ValidationError as exc:
        return JsonResponse({"detail": " ".join(exc.messages)}, status=409 if getattr(exc, "code", "") == "stale" else 400)
    except (TypeError, ValueError):
        return JsonResponse({"detail": "Check the trial change and try again."}, status=400)
    return JsonResponse({"action": audit.action, "deadline": sub.trial_end,
                         "revision": format_subscription_revision(sub, audit.pk), "email": "queued"})
