"""Calendar arithmetic is separate from billing persistence and payment transport."""
import calendar
from datetime import datetime, timezone
from zoneinfo import ZoneInfo


def next_month(value: datetime, anchor_day: int, zone_name: str = "UTC", anchor_time=None) -> datetime:
    if value.tzinfo is None or not 1 <= anchor_day <= 31:
        raise ValueError("Aware timestamp and anchor day1–31 required")
    zone = ZoneInfo(zone_name)
    local = value.astimezone(zone)
    year, month = (local.year + 1, 1) if local.month == 12 else (local.year, local.month + 1)
    wall = local.replace(year=year, month=month, day=min(anchor_day, calendar.monthrange(year, month)[1]), fold=0)
    if anchor_time is not None:
        wall = wall.replace(hour=anchor_time.hour,minute=anchor_time.minute,
                            second=anchor_time.second,microsecond=anchor_time.microsecond)
    # Round-trip resolves nonexistent wall time forward by the DST gap. fold0
    # selects the first occurrence of an ambiguous local time, per the plan.
    return wall.astimezone(timezone.utc)


def resumed_expiry(start, end, access_end, paid_at):
    if not start < end or any(d.tzinfo is None for d in [start,end,access_end,paid_at]):
        raise ValueError("Valid aware billing interval required")
    if paid_at < start:
        return end
    if paid_at < access_end:
        return end
    # Grace is consumed service, not a free extension of the renewed period.
    consumed_until = min(end, max(start, access_end))
    return paid_at + (end - consumed_until)
