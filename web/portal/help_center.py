"""Customer-facing guides and owner-published video links."""
import re
from urllib.parse import parse_qs, urlsplit

from django import forms
from django.contrib import messages
from django.core.exceptions import ValidationError
from django.db import transaction
from django.http import Http404
from django.shortcuts import redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods

from billing.catalogue import public_context
from billing.models import BillingAudit, HelpPublication, WebsiteOperator
from billing.portal import access
from billing.services import root_required
from .guides import GUIDES, BY_SLUG


def publication():
    return HelpPublication.objects.filter(pk=1).first() or HelpPublication(pk=1)


def youtube_id(value):
    """Store the ID only. Never inject pasted URLs, parameters or embed markup."""
    value = value.strip()
    if not value:
        return ''
    try:
        parsed = urlsplit(value)
        if parsed.scheme == 'https' and parsed.netloc in ('www.youtube.com', 'youtube.com', 'm.youtube.com'):
            if parsed.path == '/watch':
                ids = parse_qs(parsed.query).get('v', [])
                value = ids[0] if len(ids) == 1 else ''
            elif parsed.path.startswith(('/shorts/', '/embed/')):
                value = parsed.path.split('/', 2)[2]
        elif parsed.scheme == 'https' and parsed.netloc == 'youtu.be':
            value = parsed.path[1:]
    except ValueError:
        pass
    if not re.fullmatch(r'[A-Za-z0-9_-]{11}', value):
        raise ValidationError('Paste a YouTube video URL or its 11-character video ID.')
    return value


class PublicationForm(forms.Form):
    revision = forms.IntegerField(widget=forms.HiddenInput, min_value=0)
    telegram = forms.CharField(max_length=100, required=False, label='Public Telegram channel',
                               widget=forms.TextInput(attrs={'placeholder':'@channel or https://t.me/channel'}))

    def __init__(self, *args, current, **kwargs):
        super().__init__(*args, **kwargs)
        self.initial.update(revision=current.revision, telegram=current.telegram)
        for guide in GUIDES:
            self.fields[guide.slug] = forms.CharField(
                required=False, label=guide.title, max_length=512,
                widget=forms.TextInput(attrs={'placeholder':'Paste a YouTube link', 'spellcheck':'false'}))
            if guide.slug in current.video_ids:
                self.initial[guide.slug] = 'https://youtu.be/' + current.video_ids[guide.slug]

    def clean_telegram(self):
        handle = self.cleaned_data['telegram'].removeprefix('https://t.me/').removeprefix('@').rstrip('/')
        if handle and not re.fullmatch(r'[a-zA-Z][a-zA-Z0-9_]{4,31}', handle):
            raise ValidationError('Enter a public channel username or its https://t.me/ link.')
        return handle

    def clean(self):
        data = super().clean()
        for slug in BY_SLUG:
            if slug not in self.data:
                self.add_error(slug, 'Missing field. Reload the editor and try again.')
            elif slug in data:
                try:
                    data[slug] = youtube_id(data[slug])
                except ValidationError as error:
                    self.add_error(slug, error)
        if 'telegram' not in self.data:
            self.add_error('telegram', 'Reload the editor and try again.')
        return data


@transaction.atomic
def publish(actor, data):
    root_required(actor)
    row, _ = HelpPublication.objects.select_for_update().get_or_create(pk=1)
    if row.revision != data['revision']:
        raise ValidationError('The links changed in another window. Reload this page before saving.')
    before = {'videos':row.video_ids, 'telegram':row.telegram}
    row.video_ids = {key:data[key] for key in BY_SLUG if data[key]}
    row.telegram = data['telegram']
    row.revision += 1
    row.save()
    BillingAudit.objects.create(actor=actor, action='publish_help_links', reason='Updated public help links',
                                before=before, after={'videos':row.video_ids, 'telegram':row.telegram})


@never_cache
@require_http_methods(['GET', 'POST'])
def editor(request):
    denied = access(request, root=True)
    if denied:
        return denied
    form = PublicationForm(request.POST if request.method == 'POST' else None, current=publication())
    if form.is_valid():
        try:
            publish(request.user, form.cleaned_data)
        except ValidationError as error:
            form.add_error(None, error)
        else:
            messages.success(request, 'Help Center links published.')
            return redirect('help-editor')
    return render(request, 'portal/help_editor.html', {'form':form, 'title':'Help Center videos'},
                  status=400 if form.is_bound else 200)


@never_cache
@require_http_methods(['GET', 'HEAD'])
def library(request, slug=None):
    guide = BY_SLUG.get(slug)
    if slug and not guide:
        raise Http404
    links = publication()
    context = public_context(request)
    context.update(
        public_page='help', page_title=(guide.title if guide else 'Help Center') + ' · TradeHum',
        page_description=guide.summary if guide else 'Learn how to connect MT5, manage your account and review trading activity and invoices.',
        guides=GUIDES, guide=guide, categories=list(dict.fromkeys(g.category for g in GUIDES)),
        videos=links.video_ids, telegram=links.telegram,
        contact=WebsiteOperator.objects.filter(pk=1).values_list('email', flat=True).first())
    if guide:
        index = GUIDES.index(guide)
        context.update(number=index+1, video_id=links.video_ids.get(slug),
                       next_guide=GUIDES[index+1] if index+1 < len(GUIDES) else None)
    return render(request, 'portal/help_library.html', context)
