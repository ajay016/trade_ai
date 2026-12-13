"""Screen new Exness submissions before capacity or credential storage."""
from datetime import timedelta
from django.core.exceptions import ValidationError
from django.db import connection
from django.utils import timezone
from . import exness_report
from .models import ExnessClientClaim, PartnerAdmission


class NeedsReport(Exception):
    def __init__(self, broker, server, fingerprint):
        self.identity = (broker, server, fingerprint)


def screen(broker, server, fingerprint):
    try:
        uid = exness_report.lookup_fingerprint(broker, server, fingerprint)
    except exness_report.ReportUnavailable:
        raise ValidationError(
            'We could not verify your Exness partner eligibility. Please try again in a few minutes.',
            code='partner_unavailable') from None
    if uid is None:
        raise ValidationError(
            'This MT5 account does not appear in TradeHum’s Exness partner report. '
            'Check the login or follow the instructions to link your Exness account.',
            code='partner_missing')
    return fingerprint, uid


def lock_client(uid):
    # The permanent claim may not exist yet. Serialize with the post-login check.
    with connection.cursor() as cursor:
        cursor.execute('SELECT pg_advisory_xact_lock(%s)', [int.from_bytes(uid.bytes[:8], 'big', signed=True)])


def check_owner(uid, owner_id):
    lock_client(uid)
    claim = ExnessClientClaim.objects.filter(pk=uid).first()
    if claim:
        if claim.owner_id != owner_id:
            raise ValidationError(
                'This Exness profile is already linked to another TradeHum account. '
                'Sign in to your original TradeHum account to add another MT5 login.',
                code='partner_conflict')
        return
    # An unproven submission can never hold another customer indefinitely.
    if PartnerAdmission.objects.filter(client_uid=uid, checked_at__gt=timezone.now()-timedelta(minutes=15)
            ).exclude(account__owner_id=owner_id).exists():
        raise ValidationError('Another registration for this Exness profile is being checked. '
                              'Wait up to 15 minutes before trying again.', code='partner_busy')
