from django import template
from django.template.defaultfilters import linebreaks_filter

from accounts.notice_text import render_delta

register = template.Library()


@register.simple_tag
def notice_text(body, rich_body):
    if rich_body is None:
        return linebreaks_filter(body, autoescape=True)
    return render_delta(rich_body)[1]
