"""Cross-check native read-only recovery proof against server-side send grants."""
from uuid import UUID
from django.core.exceptions import ValidationError
from .models import CloseAllGrant,ExecutionCommand


def validate_closes(account_id,result):
    try:
        if type(result['close_unresolved']) is not int or result['close_unresolved']!=0:raise ValueError
        evidence=result['close_evidence']
        if not isinstance(evidence,list):raise ValueError
        observed={};commands=set()
        for command in evidence:
            cid=UUID(command['command_id'])
            if cid in commands:raise ValueError
            commands.add(cid)
            if not ExecutionCommand.objects.filter(pk=cid,account_id=account_id,batch__simulated=False,batch__action='close_all').exists():
                raise ValueError
            for effect in command['effects']:
                key=(cid,UUID(effect['id']))
                if key in observed or effect['state'] not in ('PROVEN','UNSENT','REJECTED'):raise ValueError
                observed[key]=effect['request_digest']
        grants=CloseAllGrant.objects.filter(command__account_id=account_id,
            command__state__in=['queued','dispatching','uncertain'])
        # A flat snapshot with a missing journal cannot erase a previously
        # authorized effect. Every outstanding server grant must be accounted for.
        for grant in grants:
            if observed.get((grant.command_id,grant.effect_id))!=grant.request_digest:raise ValueError
    except (KeyError,TypeError,ValueError,AttributeError):
        raise ValidationError('ACCOUNT_CLOSE_RECOVERY_EVIDENCE_REQUIRED') from None
