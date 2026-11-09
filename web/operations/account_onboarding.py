"""Connect a registered account using existing protected enrollment; never activate trading."""
from django.core.exceptions import ValidationError
from django.views.decorators.debug import sensitive_variables
from . import enrollment, provisioning
from .account_mode import verified_code
from .automation import connection_template
from .models import TerminalPreparation


@sensitive_variables()
def connect_registered(actor, account_id, login, password):
    account = enrollment.account_access(actor, account_id)
    state = enrollment.status(actor, account_id)
    # Retrying a successful registration must not replace credentials or reset a live worker.
    if state['code'] == verified_code(account) or state['checking']:
        return {'status': state['code'], 'orders_sent': 0}
    template = connection_template(account)
    if not TerminalPreparation.objects.filter(pk=account_id, code__in=enrollment.READY_PREPARATIONS).exists():
        result = provisioning.prepare(template.actor, account_id, template.pk, source='web')
        if result['status'] not in enrollment.READY_PREPARATIONS:
            raise ValidationError(result.get('detail') or result['status'])
    enrollment.enroll(actor, account_id, login, password)
    # The trusted template owner authorizes the read-only check for customer accounts.
    return enrollment.connect_once(template.actor, account_id)
