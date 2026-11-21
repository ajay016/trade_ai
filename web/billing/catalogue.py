"""Customer package selection and the owner's custom-plan enquiry inbox."""
from django import forms
from django.core.exceptions import ValidationError
from django.http import HttpResponseBadRequest
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods
from portal.tables import paginate
from trading.models import TradingAccount
from .commercial import choose_plan, request_paid_access
from .models import PackageVersion, SalesEnquiry, Subscription
from .portal import access
from .transitions import request_change


class AccountCountForm(forms.Form):
    accounts = forms.IntegerField(min_value=1, max_value=1000, label='Accounts needed')


class EnquiryForm(forms.ModelForm):
    class Meta:
        model = SalesEnquiry
        fields = ('accounts', 'message')
        labels = {'accounts':'Accounts needed', 'message':'What do you need?'}
        widgets = {'message':forms.Textarea(attrs={'rows':3, 'maxlength':500})}


@never_cache
@require_http_methods(['GET', 'POST'])
def offers(request):
    denied = access(request)
    if denied:
        return denied
    if request.user.is_superuser:
        return redirect('/packages/')
    sub = Subscription.objects.select_related('package').filter(owner=request.user).first()
    current_count = TradingAccount.objects.filter(owner=request.user).count()
    suggested = current_count + 1 if request.GET.get('upgrade') else max(1, current_count)
    data = request.POST if request.method == 'POST' else request.GET
    form = AccountCountForm(data if 'accounts' in data or request.method == 'POST' else {'accounts':suggested})
    choices = []
    if form.is_valid():
        count = form.cleaned_data['accounts']
        for offer in PackageVersion.objects.filter(active=True).order_by('billing_type', 'price', 'name'):
            try:
                total = offer.cost(count)
            except ValueError:
                continue
            choices.append((offer, total))
        if request.method == 'POST':
            chosen = next((p for p, _ in choices if str(p.pk) == data.get('package')), None)
            if chosen is None:
                form.add_error(None, 'Choose a published package that covers the requested accounts.')
            else:
                try:
                    if sub is None:
                        choose_plan(request.user, chosen.pk, slots=count)
                    elif sub.package_id == chosen.pk and not sub.paid_through and not sub.profit_started_at:
                        request_paid_access(request.user, sub.pk, count)
                    else:
                        request_change(request.user, sub.pk, chosen.pk, count)
                        return redirect(f'/billing/subscriptions/{sub.pk}/change/')
                    return redirect('/billing/')
                except PackageVersion.DoesNotExist:
                    form.add_error(None, 'This package is no longer available. Refresh to see current offers.')
                except (ValueError, ValidationError) as exc:
                    form.add_error(None, ' '.join(exc.messages) if isinstance(exc, ValidationError) else str(exc))
    return render(request, 'billing/offers.html', {'title':'Choose a package', 'form':form, 'choices':choices,
                  'count':form.cleaned_data.get('accounts'), 'sub':sub})


@never_cache
@require_http_methods(['GET', 'POST'])
def sales(request):
    denied = access(request)
    if denied:
        return denied
    if request.user.is_superuser:
        if request.method == 'POST':
            raw_id = request.POST.get('enquiry', '')
            if not raw_id.isascii() or not raw_id.isdecimal() or len(raw_id) > 18:
                return HttpResponseBadRequest('Choose an enquiry to review.')
            enquiry = get_object_or_404(SalesEnquiry, pk=int(raw_id))
            SalesEnquiry.objects.filter(pk=enquiry.pk, reviewed_at__isnull=True).update(reviewed_at=timezone.now())
            return redirect('sales-enquiries')
        try:
            items, paging, _ = paginate(request, SalesEnquiry.objects.select_related('customer'),
                                        {'date':'created_at'}, '-date')
        except ValueError:
            return HttpResponseBadRequest('Choose a valid enquiry page.')
        return render(request, 'billing/sales.html', {'title':'Sales enquiries',
                      'items':items, 'paging':paging})
    form = EnquiryForm(request.POST if request.method == 'POST' else None)
    pending = SalesEnquiry.objects.filter(customer=request.user, reviewed_at__isnull=True).first()
    if request.method == 'POST' and form.is_valid():
        SalesEnquiry.objects.get_or_create(customer=request.user, reviewed_at__isnull=True,
                                          defaults=form.cleaned_data)
        return redirect('sales-enquiries')
    return render(request, 'billing/sales.html', {'title':'Contact sales', 'form':form, 'pending':pending})
