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


@register.simple_tag
def row_number(paging, index):
    """Display position in the filtered/sorted table, never a record identity."""
    start=paging.get('start',1) if isinstance(paging,dict) else 1
    return max(1,int(start or 1))+int(index)


@register.simple_tag
def admin_row_number(changelist,index):
    return (changelist.page_num-1)*changelist.list_per_page+int(index)+1
