"""Report-only conversion for the clock already approved in account configuration."""
from calendar import monthcalendar
from datetime import datetime, timedelta, timezone

CLOCKS = ('utc', 'icmarkets-server')


def offset(at):
    at = at.astimezone(timezone.utc)
    def sunday(month, occurrence):
        return [week[-1] for week in monthcalendar(at.year, month) if week[-1]][occurrence-1]
    start = datetime(at.year, 3, sunday(3, 2), 7, tzinfo=timezone.utc)
    end = datetime(at.year, 11, sunday(11, 1), 6, tzinfo=timezone.utc)
    return timedelta(hours=3 if start <= at < end else 2)


def utc_stamp(milliseconds, clock):
    if clock not in CLOCKS or type(milliseconds) is not int or milliseconds < 0:
        raise ValueError('INVALID_HISTORY_CLOCK')
    stamp = datetime.fromtimestamp(milliseconds/1000, timezone.utc)
    if clock == 'utc':
        return stamp
    candidates = [stamp-timedelta(hours=n) for n in (2, 3)]
    valid = [at for at in candidates if at+offset(at) == stamp]
    if len(valid) != 1:
        raise ValueError('ACCOUNT_HISTORY_CLOCK_AMBIGUOUS')
    return valid[0]


def query_window(start, end, clock):
    if clock not in CLOCKS:
        raise ValueError('INVALID_HISTORY_CLOCK')
    # Read the superset across either DST boundary, then filter normalized UTC.
    return (start+timedelta(hours=2), end+timedelta(hours=3)) if clock != 'utc' else (start, end)
