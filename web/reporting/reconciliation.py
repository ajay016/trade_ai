"""Bounded coverage and accounting audit, separate from signal acceptance."""
from decimal import Decimal
from datetime import timedelta
from django.core.exceptions import ValidationError
from django.db.models import Sum
from django.utils import timezone
from .models import BrokerSnapshot
from .deal_clock import effective_deals


def audit_history(account, start, end):
    if timezone.is_naive(start) or timezone.is_naive(end) or not timedelta(0)<end-start<=timedelta(days=366):
        raise ValidationError('Choose an aware time range of at most 366 days')
    captures=list(BrokerSnapshot.objects.filter(account=account,window_start__lt=end,
                  window_end__gt=start).order_by('window_start','window_end')[:10001])
    if len(captures)>10000:
        raise ValidationError('Narrow audit window: capture bound exceeded')
    latest_clock=max(captures,key=lambda c:c.occurred_at).source_clock if captures else 'utc'
    superseded=sum(c.source_clock!=latest_clock for c in captures)
    captures=[c for c in captures if c.source_clock==latest_clock]
    cursor=start;gaps=[]
    for capture in captures:
        left=max(start,capture.window_start);right=min(end,capture.window_end)
        if left>cursor:gaps.append([cursor.isoformat(),left.isoformat()])
        cursor=max(cursor,right)
    if cursor<end:gaps.append([cursor.isoformat(),end.isoformat()])
    # Pick a covering chain greedily, so a month-long snapshot can reconcile the
    # month without thousands of repeated minute windows. Also check the latest
    # capture. Compare whole windows; never sum overlapping snapshot totals.
    latest=max(captures,key=lambda c:c.occurred_at) if captures else None
    selected={latest.pk:latest} if latest else {}
    point=start
    while point<end:
        candidates=[c for c in captures if c.window_start<=point<c.window_end]
        if not candidates:
            later=[c.window_start for c in captures if c.window_start>point]
            if not later:break
            point=min(later);continue
        chosen=max(candidates,key=lambda c:c.window_end)
        selected[chosen.pk]=chosen;point=chosen.window_end
    matched=bool(selected)
    latest_match=False
    for capture in selected.values():
        rows=effective_deals().filter(account=account,source_id__startswith='mt5:',
                                 report_at__gte=capture.window_start,report_at__lt=capture.window_end)
        totals=rows.aggregate(**{k:Sum(k) for k in ('profit','commission','swap','fee','cashflow')})
        net=sum((totals[k] or Decimal(0) for k in ('profit','commission','swap','fee')),Decimal(0))
        same=(rows.count()==capture.deal_count and net==capture.trading_net and
              (totals['cashflow'] or Decimal(0))==capture.cashflow and
              not rows.exclude(currency=capture.currency).exists())
        matched=matched and same
        if capture.pk==latest.pk:latest_match=same
    trades=effective_deals().filter(account=account,kind='trade',report_at__gte=start,report_at__lt=end)
    return {'status':'COVERED_ACCOUNTING_MATCHED' if matched and not gaps else 'INCOMPLETE_OR_MISMATCH',
            'coverage_gaps':gaps,'source_clock':latest_clock,'superseded_clock_captures':superseded,'capture_count':len(captures),'latest_capture_accounting_matches':latest_match,
            'checked_capture_windows':len(selected),'covering_capture_accounting_matches':matched,
            'trade_accounting_rows':trades.count(),'verified_bot_rows':trades.filter(attribution__isnull=False).count(),
            'unknown_rows':trades.filter(attribution__isnull=True,origin='unknown').count(),
            'signal_coverage_verified':False,'orders_sent':0}
