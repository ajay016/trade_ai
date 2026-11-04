from decimal import Decimal,InvalidOperation
from datetime import timezone
from django import template
from django.utils.dateparse import parse_datetime

register=template.Library()


@register.filter
def money(value):
    try:return f'{Decimal(str(value)):,.2f}'
    except (InvalidOperation,ValueError,TypeError):return value


@register.filter
def utcstamp(value):
    try:
        dt=parse_datetime(value) if isinstance(value,str) else value
        return dt.astimezone(timezone.utc).strftime('%d %b %Y · %H:%M:%S') if dt else '—'
    except (ValueError,TypeError,AttributeError):return value
