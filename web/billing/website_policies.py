"""Public policy text and owner publishing tools."""
from pathlib import Path
import re

from .rich_text import CLEANER
from django import forms
from django.contrib import messages
from django.db.models import F
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.html import strip_tags
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods
from html import unescape

from .catalogue import public_context
from .models import WebsiteOperator, WebsitePolicy
from .portal import access

PARTNER_GUIDE = 'exness-partner'
TITLES = {'about': 'About TradeHum', 'terms': 'Terms & conditions', 'privacy': 'Privacy policy', 'refunds': 'Refund policy',
          PARTNER_GUIDE: 'Link your Exness account to TradeHum'}
NAV_LABELS = {'about': 'About us', 'terms': 'Terms', 'privacy': 'Privacy', 'refunds': 'Refunds', PARTNER_GUIDE: 'Exness setup'}
SUMMARIES = {
    PARTNER_GUIDE: 'Open a new Exness account through TradeHum or request a partner change for an existing account.',
    'about': 'We build TradeHum for traders who want to know what happened between a signal and a fill.',
    'terms': 'Your subscription, connected accounts and responsibilities when using automated trading.',
    'privacy': 'What we collect when you use TradeHum, why we need it and how to exercise your privacy rights.',
    'refunds': 'Which payments qualify, how much you can receive and how to request a refund.',
}
DEFAULTS = Path(__file__).with_name('policy_defaults')


class OperatorForm(forms.ModelForm):
    class Meta:
        model = WebsiteOperator
        fields = ('name', 'country', 'email')
        labels = {'name': 'Name of the person or business running TradeHum',
                  'country': 'Country where the operator is based', 'email': 'Public contact email'}


def partner_summary():
    body = WebsitePolicy.objects.filter(pk=PARTNER_GUIDE).values_list('body', flat=True).first() or ''
    for paragraph in re.findall(r'<p(?: [^>]*)?>(.*?)</p>', body, re.S):
        text = unescape(strip_tags(paragraph)).strip()
        if text:
            return text
    return 'Your real MT5 account must be linked to TradeHum at Exness before it can trade.'


def links():
    return [{'slug': key, 'title': value, 'label': NAV_LABELS[key], 'summary': SUMMARIES[key],
             'url': reverse(f'website-{key}')} for key, value in TITLES.items()]


@never_cache
@require_http_methods(['GET', 'HEAD'])
def public(request, slug):
    policy = get_object_or_404(WebsitePolicy, pk=slug)
    return render(request, 'billing/policy_public.html', {
        **public_context(request), 'policy': policy, 'title': TITLES[slug],
        'page_title': TITLES[slug] if slug == 'about' else TITLES[slug] + ' · TradeHum',
        'page_description': SUMMARIES[slug],
        'summary': SUMMARIES[slug], 'body': CLEANER.clean(policy.body),
        'public_page': slug, 'links': [item for item in links() if item['slug'] != PARTNER_GUIDE], 'operator': WebsiteOperator.objects.filter(pk=1).first(),
    })


@never_cache
@require_http_methods(['GET', 'POST'])
def manage(request):
    denied = access(request, root=True)
    if denied:
        return denied
    operator = WebsiteOperator.objects.filter(pk=1).first()
    form = OperatorForm(request.POST if request.method == 'POST' else None,
                        instance=operator or WebsiteOperator(pk=1, name='TradeHum'))
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, 'Contact details published on the website pages.')
        return redirect('manage-policies')
    rows = links()
    policies = WebsitePolicy.objects.in_bulk()
    for row in rows:
        row['policy'] = policies.get(row['slug'])
    return render(request, 'billing/policy_manage.html', {
        'title': 'Website pages', 'rows': rows, 'form': form, 'operator': operator,
    })


@never_cache
@require_http_methods(['GET', 'POST'])
def edit(request, slug):
    denied = access(request, root=True)
    if denied:
        return denied
    if slug not in TITLES:
        raise Http404
    policy = get_object_or_404(WebsitePolicy, pk=slug)
    body = policy.body
    revision = str(policy.revision)
    error = ''
    status = 200
    if request.method == 'POST':
        raw = request.POST.get('body', '')
        revision = request.POST.get('revision', '')
        if len(raw) > 150000:
            error = 'This document exceeds the 150,000-character editor limit.'
        else:
            body = CLEANER.clean(raw)
            if not unescape(strip_tags(body)).strip():
                error = 'Enter some policy text before publishing.'
        if error:
            status = 400
        elif (revision != str(policy.revision) or
              not WebsitePolicy.objects.filter(pk=slug, revision=policy.revision).update(
                  body=body, revision=F('revision') + 1, updated_at=timezone.now())):
            error = 'Another editor published a newer version. Copy your edits and reload before publishing.'
            status = 409
        else:
            messages.success(request, f'{TITLES[slug]} published.')
            return redirect('manage-policies')
    return render(request, 'billing/policy_edit.html', {
        'title': TITLES[slug], 'body': body, 'revision': revision, 'error': error,
        'public_url': reverse(f'website-{slug}'), 'partner_guide': slug == PARTNER_GUIDE,
    }, status=status)
