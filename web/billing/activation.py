"""Explicit owner action after payment; settlement itself never starts workers."""
from uuid import UUID
from django.core.exceptions import ValidationError
from .models import Invoice
from .services import root_required


def activate_selected(actor,invoice_id,account_ids):
    root_required(actor)
    invoice=Invoice.objects.select_related('subscription').get(pk=invoice_id)
    if not invoice.paid_at or invoice.review_required:raise ValidationError('The invoice must be paid and clear of billing review first.')
    try:ids={UUID(str(value)) for value in account_ids}
    except (ValueError,TypeError):raise ValidationError('Choose accounts from this customer.') from None
    if not ids or len(ids)>1000:raise ValidationError('Choose at least one customer account.')
    from trading.models import TradingAccount
    accounts=list(TradingAccount.objects.filter(owner_id=invoice.subscription.owner_id,team_included=False,pk__in=ids))
    if len(accounts)!=len(ids):raise ValidationError('Every selected account must belong to this invoice’s customer.')
    from operations.automation import set_automation
    from operations.models import AccountRuntimeControl
    from operations.entry_access import subscription_access
    results=[]
    for account in accounts:
        if AccountRuntimeControl.objects.filter(account=account,desired='running').exists() and subscription_access(account)['eligible']:
            results.append((account.label,'Already activated; billing eligibility is checked automatically.'));continue
        try:
            set_automation(actor,account.pk,True)
            results.append((account.label,'Activation requested. Check the account status for worker readiness.'))
        except ValidationError:
            results.append((account.label,'Payment is recorded, but activation needs attention. Open this account’s trading controls for the current reason.'))
    return results
