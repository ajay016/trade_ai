"""Operator equivalents for payment, correction and scheduler panel controls."""
import json
from decimal import Decimal
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError,ObjectDoesNotExist
from django.core.management.base import BaseCommand,CommandError
from django.utils.dateparse import parse_datetime
from billing.services import root_required


class Command(BaseCommand):
    help='Audited owner billing operations; activate requires explicit confirmation'

    def add_arguments(self,parser):
        parser.add_argument('--owner',required=True)
        actions=parser.add_subparsers(dest='action',required=True)
        actions.add_parser('run-now')
        trial = actions.add_parser('trial-schedule')
        trial.add_argument('operation', choices=['show', 'extend', 'shorten', 'end'])
        trial.add_argument('--customer', required=True, help='Exact customer email')
        trial.add_argument('--revision')
        trial.add_argument('--end-at', help='UTC YYYY-MM-DDTHH:MM')
        trial.add_argument('--reason')
        trial.add_argument('--confirmed', action='store_true')
        actions.add_parser('nowpayments-status', help='Check merchant settings and USD minimums without creating an invoice')
        from billing.job_groups import GROUPS
        delivery = actions.add_parser('retry-delivery')
        delivery.add_argument('--kind', choices=['capacity', 'trial', 'setup'], required=True)
        delivery.add_argument('--record', required=True)
        jobs = actions.add_parser('jobs')
        jobs.add_argument('operation', choices=['status', 'celery', 'legacy', 'retry'])
        jobs.add_argument('--group', choices=['all', *GROUPS], default='all')
        schedule=actions.add_parser('schedule');schedule.add_argument('--operation',choices=['Install','Status','Disable'],required=True)
        create=actions.add_parser('crypto-checkout');create.add_argument('--invoice',required=True)
        create.add_argument('--network', default='', help='Configured USDT network code or btc for enabled USD invoices')
        check=actions.add_parser('crypto-check');check.add_argument('--checkout',required=True);check.add_argument('--payment-id',required=True)
        simulate = actions.add_parser('simulate-sandbox')
        simulate.add_argument('--invoice', required=True)
        simulate.add_argument('--confirmed', action='store_true')
        retain=actions.add_parser('retain-accounts');retain.add_argument('--subscription',required=True);retain.add_argument('--change',type=int,required=True);retain.add_argument('--account',action='append',required=True)
        change=actions.add_parser('change-package');change.add_argument('--subscription',required=True);change.add_argument('--package',required=True);change.add_argument('--slots',type=int,default=1)
        prepare=actions.add_parser('prepare-change');prepare.add_argument('--change',type=int,required=True)
        keep=actions.add_parser('keep-and-renew')
        keep.add_argument('--subscription',required=True)
        keep.add_argument('--change',type=int,required=True)
        review=actions.add_parser('accept-correction');review.add_argument('--review',type=int,required=True);review.add_argument('--reason',required=True)
        release=actions.add_parser('release-hold');release.add_argument('--subscription',required=True);release.add_argument('--reason',required=True)
        resend=actions.add_parser('email-retry');resend.add_argument('--notice',type=int,required=True)
        refund=actions.add_parser('refund')
        for key in ('invoice','amount','reference','reason','refunded-at'):refund.add_argument('--'+key,required=True)
        refund.add_argument('--hold-new-entries',action='store_true');refund.add_argument('--confirmed',action='store_true')
        activate=actions.add_parser('activate-paid-accounts');activate.add_argument('--invoice',required=True)
        activate.add_argument('--account',action='append',required=True);activate.add_argument('--confirmed',action='store_true')

    def handle(self,**options):
        try:
            actor=get_user_model().objects.get(username=options['owner']);root_required(actor)
            action=options['action']
            if action == 'trial-schedule':
                from billing.models import Subscription
                from billing.trial_schedule import adjust, controls
                from django.utils import timezone
                sub = Subscription.objects.select_related('owner').get(owner__email__iexact=options['customer'])
                if options['operation'] == 'show':
                    result = controls(sub, timezone.now())
                    if not result:
                        raise CommandError('No adjustable trial for this customer.')
                else:
                    sub, audit = adjust(actor, sub.pk, action=options['operation'],
                                        expected_revision=options['revision'], reason=options['reason'],
                                        end_at=options['end_at'], confirmed=options['confirmed'])
                    result = {'action':audit.action, 'deadline':sub.trial_end.isoformat(), 'email':'queued'}
            elif action == 'run-now':
                from billing.background import run_now
                result = run_now(actor)
            elif action == 'nowpayments-status':
                from billing.nowpayments_status import merchant_status
                result = merchant_status(actor)
            elif action == 'retry-delivery':
                from operations.delivery import retry_delivery
                retry_delivery(actor, options['kind'], options['record'])
                result = {'delivery': options['record'], 'status': 'queued'}
            elif action == 'jobs':
                from billing.background import status, control
                if options['operation'] == 'status':
                    result = [{key: getattr(row, key) for key in ('name', 'backend', 'due_at', 'requested_at',
                              'polled_at', 'started_at', 'succeeded_at', 'failures', 'issue', 'summary')} for row in status()]
                else:
                    result = control(actor, options['operation'], options['group'])
            elif action=='keep-and-renew':
                from billing.transitions import keep_current_and_renew
                invoice=keep_current_and_renew(actor,options['subscription'],options['change'])
                result={'invoice':str(invoice.pk),'amount':str(invoice.amount),'currency':invoice.currency}
            elif action=='schedule':
                from billing.scheduler import configure
                result=configure(actor,options['operation'])
            elif action=='crypto-checkout':
                from billing.crypto import checkout
                item=checkout(actor,options['invoice'],network=options['network']);result={'checkout':str(item.pk),'status':item.state,'message':item.explanation}
            elif action == 'simulate-sandbox':
                from billing.customer_access import settle_test_checkout
                from billing.models import CryptoCheckout
                if not options['confirmed']:
                    raise ValidationError('Simulation grants test access and may start eligible accounts. Use --confirmed.')
                checkout_id = CryptoCheckout.objects.values_list('pk', flat=True).get(invoice_id=options['invoice'])
                item = settle_test_checkout(checkout_id, actor=actor)
                result = {'invoice': str(item.invoice_id), 'status': item.state, 'cash_received': '0'}
            elif action=='crypto-check':
                from billing.crypto import verify_payment
                item=verify_payment(options['checkout'],options['payment_id']);result={'status':item.state,'message':item.explanation}
            elif action=='retain-accounts':
                from billing.downgrade import save_selection
                save_selection(actor,options['subscription'],options['change'],options['account'])
                result={'change':options['change'],'saved':True}
            elif action=='change-package':
                from billing.transitions import request_change
                item=request_change(actor,options['subscription'],options['package'],options['slots']);result={'change':item.pk,'status':item.state,'message':item.explanation}
            elif action=='prepare-change':
                from billing.transitions import prepare_change
                item=prepare_change(options['change']);result={'status':item.state,'message':item.explanation}
            elif action=='accept-correction':
                from billing.adjustments import accept_review
                item=accept_review(actor,options['review'],options['reason']);result={'review':item.pk,'resolved':item.resolved_at is not None}
            elif action=='release-hold':
                from billing.adjustments import release_hold
                release_hold(actor,options['subscription'],options['reason']);result={'status':'hold_released'}
            elif action=='email-retry':
                from billing.notifications import resend
                resend(actor,options['notice']);result={'status':'queued'}
            elif action=='refund':
                if not options['confirmed']:raise ValidationError('Independently verify the external refund, then use --confirmed.')
                paid=parse_datetime(options['refunded_at'])
                if paid is None:raise ValidationError('Use a refund timestamp including timezone.')
                from billing.adjustments import record_refund
                item=record_refund(actor,options['invoice'],amount=Decimal(options['amount']),reference=options['reference'],reason=options['reason'],
                    refunded_at=paid,revoke_access=options['hold_new_entries']);result={'refund':item.pk,'money_transferred':False}
            else:
                if not options['confirmed']:raise ValidationError('Activation may trade new signals. Use --confirmed only for the intended accounts.')
                from billing.activation import activate_selected
                result={'accounts':activate_selected(actor,options['invoice'],options['account'])}
        except (ValidationError,ValueError,ObjectDoesNotExist) as exc:
            raise CommandError('; '.join(exc.messages) if isinstance(exc,ValidationError) else str(exc)) from None
        self.stdout.write(json.dumps(result,default=str))
