from django.contrib import messages
from django.core.exceptions import ValidationError
from django.shortcuts import redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods

from operations.telegram_channel import preview, repost
from .views import allowed


@never_cache
@require_http_methods(['GET', 'POST'])
def channel(request):
    if not allowed(request):
        return redirect('/login/')
    if request.method == 'POST':
        try:
            repost(request.user, revision=request.POST.get('revision'),
                   confirmed=request.POST.get('confirm') == 'publish')
        except ValidationError as error:
            messages.error(request, error.messages[0])
        else:
            messages.success(request, 'Welcome message published. The original pin is unchanged.')
        return redirect('telegram-channel')
    return render(request, 'portal/telegram_channel.html',
                  dict(title='Telegram channel', **preview(request.user)))
