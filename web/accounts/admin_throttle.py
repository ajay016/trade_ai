import hashlib
from datetime import timedelta
from django.db import transaction
from django.utils import timezone
from .models import LoginAttempt


def keys(request, username, namespace="admin"):
    return [hashlib.sha256(value.encode()).hexdigest() for value in (
        namespace+':user:'+str(username).lower(), namespace+':ip:'+request.META.get('REMOTE_ADDR','unknown'))]


@transaction.atomic
def reserve_attempt(request, username, namespace="admin"):
    now=timezone.now()
    buckets=[]
    for key,limit in zip(keys(request,username,namespace),(5,30)):
        LoginAttempt.objects.get_or_create(key=key,defaults={'window_started_at':now})
        bucket=LoginAttempt.objects.select_for_update().get(key=key)
        if now-bucket.window_started_at>=timedelta(minutes=15):
            bucket.failures,bucket.window_started_at=0,now
        if bucket.failures>=limit:
            return False
        buckets.append(bucket)
    # Count before authentication, in its own transaction: form ValidationError
    # must not roll back the failed-attempt reservation.
    for bucket in buckets:
        bucket.failures+=1
        bucket.save()
    return True


def clear_attempts(request,username,namespace='admin'):
    LoginAttempt.objects.filter(key__in=keys(request,username,namespace)).update(failures=0)
