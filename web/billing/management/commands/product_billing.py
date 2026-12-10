"""Operator equivalents for audited billing screens, never broker actions."""
from datetime import date
from decimal import Decimal
from pathlib import Path
import json
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.utils.dateparse import parse_datetime
from billing.commercial import configure_policy, record_payment, calculate_day, publish_package, set_customer_rate, cancel_subscription, request_paid_access, void_partial_payment
from billing.services import root_required
from billing.models import PackageVersion


class Command(BaseCommand):
    help='Owner billing settings, manual receipts and daily calculations; no trading actions'

    def add_arguments(self,parser):
        parser.add_argument('--owner',required=True,help='Owner username')
        actions=parser.add_subparsers(dest='action',required=True)
        copy = actions.add_parser('card-copy', help='Publish formatted card copy without changing package terms')
        copy.add_argument('--target', required=True, help='Package UUID, trial or enterprise')
        copy.add_argument('--html-file', required=True, type=Path)
        promo = actions.add_parser('package-discount')
        promo.add_argument('--package', required=True)
        promo.add_argument('--percent', type=Decimal)
        promo.add_argument('--occasion', choices=[key for key, _ in PackageVersion.EVENTS])
        promo.add_argument('--through', type=date.fromisoformat)
        promo.add_argument('--clear', action='store_true')
        manage=actions.add_parser('manage-package')
        manage.add_argument('--package',required=True)
        manage.add_argument('operation',choices=['activate','deactivate','delete'])
        allowance = actions.add_parser('edit-allowance')
        allowance.add_argument('--subscription', required=True)
        allowance.add_argument('--previous-slots', type=int, required=True)
        allowance.add_argument('--slots', type=int, required=True)
        allowance.add_argument('--reason', required=True)
        revise = actions.add_parser('revise-package')
        revise.add_argument('--package', required=True)
        revise.add_argument('--name')
        revise.add_argument('--price', type=Decimal)
        revise.add_argument('--currency', choices=['USD'])
        revise.add_argument('--bundle-size', type=int)
        revise.add_argument('--mode', choices=['bundle','per_account','fixed'])
        revise.add_argument('--share-percent', type=Decimal)
        revise.add_argument('--minimum-profit', type=Decimal)
        policy=actions.add_parser('policy')
        policy.add_argument('--trial-days',type=int,required=True)
        policy.add_argument('--trial-enabled',choices=['yes','no'],required=True)
        policy.add_argument('--grace-days',type=int,required=True)
        policy.add_argument('--max-extension-days',type=int,required=True)
        trial=actions.add_parser('trial-settings')
        trial.add_argument('--trial-days',type=int,required=True)
        trial.add_argument('--trial-enabled',choices=['yes','no'],required=True)
        trial.add_argument('--account-limit', type=int, help='Maximum trading accounts per trial (1–1000)')
        monthly=actions.add_parser('monthly-grace')
        monthly.add_argument('--grace-days',type=int,required=True)
        monthly.add_argument('--max-extension-days',type=int,required=True)
        payment=actions.add_parser('payment')
        for key in ['invoice','amount','currency','paid-at','method','reference']:payment.add_argument('--'+key,required=True)
        payment.add_argument('--note',default='')
        payment.add_argument('--confirmed',action='store_true')
        daily=actions.add_parser('calculate-day')
        daily.add_argument('--subscription',required=True)
        daily.add_argument('--day',required=True,help='YYYY-MM-DD UTC')
        rate=actions.add_parser('customer-rate')
        rate.add_argument('--subscription',required=True)
        rate.add_argument('--rate',required=True,help='Percentage or default')
        cancel=actions.add_parser('cancel')
        cancel.add_argument('--subscription',required=True)
        invoice=actions.add_parser('prepare-invoice')
        invoice.add_argument('--subscription',required=True)
        invoice.add_argument('--slots',type=int,default=1)
        renewal=actions.add_parser('prepare-renewal')
        renewal.add_argument('--subscription',required=True)
        correction=actions.add_parser('void-partial-receipt')
        correction.add_argument('--receipt',type=int,required=True)
        correction.add_argument('--reason',required=True)
        package=actions.add_parser('publish-package')
        package.add_argument('--name',required=True)
        package.add_argument('--version', type=int, default=1, choices=[1])
        package.add_argument('--billing-type',choices=['monthly','profit_share'],required=True)
        package.add_argument('--mode',choices=['fixed','bundle','per_account'],required=True)
        package.add_argument('--price',type=Decimal,required=True)
        package.add_argument('--currency', choices=['USD'], default='USD')
        package.add_argument('--bundle-size',type=int,required=True)
        package.add_argument('--share-percent',type=Decimal,default=Decimal(20))
        package.add_argument('--minimum-profit',type=Decimal,default=Decimal(10))

    def handle(self,*args,**options):
        try:
            actor=get_user_model().objects.get(username=options['owner']);root_required(actor)
            if options['action'] in ('policy','trial-settings','monthly-grace'):
                changes = {}
                if options['action'] in ('policy','trial-settings'):
                    changes.update(trial_days=options['trial_days'], trial_enabled=options['trial_enabled']=='yes')
                    if options.get('account_limit') is not None:
                        changes['trial_account_limit'] = options['account_limit']
                if options['action'] in ('policy','monthly-grace'):
                    changes.update(automatic_grace_days=options['grace_days'], max_extension_days=options['max_extension_days'])
                configure_policy(actor, **changes)
                result={'status':'saved'}
            elif options['action']=='card-copy':
                from billing.commercial import revise_package
                from billing.models import PackageVersion
                target = options['target']
                try:
                    html = options['html_file'].read_text(encoding='utf-8')
                except OSError as exc:
                    raise CommandError(f'Cannot read the card copy file: {exc}') from exc
                if target in ('trial', 'enterprise'):
                    configure_policy(actor, **{target + '_description':html})
                else:
                    try:
                        revise_package(actor, target, {'description':html})
                    except PackageVersion.DoesNotExist as exc:
                        raise CommandError('Package not found.') from exc
                result = {'status':'saved', 'card':target}
            elif options['action']=='package-discount':
                from billing.commercial import revise_package
                supplied = [options['percent'] is not None, bool(options['occasion']), bool(options['through'])]
                if (options['clear'] and any(supplied)) or (not options['clear'] and not all(supplied)):
                    raise CommandError('Supply --percent, --occasion and --through together, or use --clear.')
                plan = revise_package(actor, options['package'], {'discount_percent':options['percent'],
                    'discount_reason':options['occasion'] or '', 'discount_end':options['through']})
                result = {'package':str(plan.pk), 'discount':plan.discount()}
            elif options['action']=='edit-allowance':
                from billing.commercial import edit_paid_allowance
                edit_paid_allowance(actor, options['subscription'], options['slots'],
                                    options['previous_slots'], options['reason'])
                result = {'status':'saved','slots':options['slots']}
            elif options['action']=='revise-package':
                from billing.commercial import revise_package
                from billing.models import PackageVersion
                plan = PackageVersion.objects.get(pk=options['package'])
                fields = ['name','price','currency','bundle_size']
                fields += ['mode'] if plan.billing_type == 'monthly' else ['share_percent','minimum_profit']
                if not any(options[k] is not None for k in fields):
                    raise CommandError('Supply at least one revised term for this package type.')
                terms = {k:options[k] for k in fields if options[k] is not None}
                revised = revise_package(actor, plan.pk, terms)
                result = {'status':'saved','package':str(revised.pk),'version':revised.version}
            elif options['action']=='payment':
                if not options['confirmed']:raise ValidationError('Independently verify receipt, then use --confirmed.')
                paid=parse_datetime(options['paid_at'])
                if paid is None:raise ValidationError('Use an ISO payment timestamp with timezone.')
                item=record_payment(actor,options['invoice'],amount=Decimal(options['amount']),currency=options['currency'],
                    paid_at=paid,method=options['method'],reference=options['reference'],note=options['note'])
                result={'status':'recorded','payment':item.pk}
            elif options['action']=='customer-rate':
                set_customer_rate(actor,options['subscription'],None if options['rate']=='default' else Decimal(options['rate']))
                result={'status':'rate_saved_or_scheduled'}
            elif options['action']=='cancel':
                cancel_subscription(actor,options['subscription']);result={'status':'cancelled'}
            elif options['action']=='prepare-invoice':
                item=request_paid_access(actor,options['subscription'],options['slots']);result={'status':'prepared','invoice':str(item.pk)}
            elif options['action']=='prepare-renewal':
                from billing.commercial import request_renewal_invoice
                item=request_renewal_invoice(actor,options['subscription']);result={'status':'prepared','invoice':str(item.pk)}
            elif options['action']=='void-partial-receipt':
                item=void_partial_payment(actor,options['receipt'],options['reason']);result={'status':'voided','receipt':item.pk}
            elif options['action']=='manage-package':
                from billing.commercial import manage_package
                result={'message':manage_package(actor,options['package'],options['operation'])}
            elif options['action']=='publish-package':
                item=publish_package(actor,**{k:options[k] for k in ['name','version','billing_type','mode','price','currency','bundle_size','share_percent','minimum_profit']})
                result={'status':'published','package':str(item.pk)}
            else:
                item=calculate_day(options['subscription'],date.fromisoformat(options['day']))
                result={'status':item.status,'explanation':item.explanation,'net':str(item.net),'invoice':str(item.invoice_id) if item.invoice_id else None}
        except (ValueError,ValidationError,get_user_model().DoesNotExist) as exc:
            raise CommandError('; '.join(exc.messages) if isinstance(exc,ValidationError) else str(exc)) from None
        self.stdout.write(json.dumps({**result,'orders_sent':0}))
