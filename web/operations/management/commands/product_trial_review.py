from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.core.exceptions import ObjectDoesNotExist, PermissionDenied, ValidationError
from billing.trials import decide, pending, trial_options


class Command(BaseCommand):
    help = 'Approve or decline a free trial using the owner queue rules.'

    def add_arguments(self, parser):
        parser.add_argument('action', choices=['approve', 'decline', 'review-placement'])
        parser.add_argument('--approval')
        parser.add_argument('--owner', required=True)
        parser.add_argument('--request', required=True, type=int)
        parser.add_argument('--server', help='Optional server UUID. Default is automatic placement.')

    def handle(self, *args, **options):
        try:
            actor = get_user_model().objects.get(username=options['owner'])
            if options['action'] == 'review-placement':
                from billing.services import root_required
                import json
                root_required(actor)
                trial = pending().get(pk=options['request'])
                choices, split = trial_options(trial.slots, request=trial)
                self.stdout.write(json.dumps({'single':choices[0][0].name if choices else None, 'split':split}))
                return
            item = decide(actor, options['request'], options['action'], options['server'],
                          split_token=options['approval'])
        except (ObjectDoesNotExist, PermissionDenied, ValidationError) as exc:
            raise CommandError(str(exc)) from exc
        self.stdout.write(f'Request #{item.pk} {item.state} {item.host_label}'.strip())
