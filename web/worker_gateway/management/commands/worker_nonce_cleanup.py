from django.core.management.base import BaseCommand
from django.utils import timezone
from worker_gateway.models import Nonce


class Command(BaseCommand):
    help='Delete a bounded batch of expired replay nonces, never keys or audit evidence.'
    def handle(self,*args,**options):
        ids=list(Nonce.objects.filter(expires_at__lt=timezone.now()).order_by('expires_at').values_list('pk',flat=True)[:1000])
        count,_=Nonce.objects.filter(pk__in=ids,expires_at__lt=timezone.now()).delete()
        self.stdout.write(f'EXPIRED_NONCES_REMOVED={count}; orders_sent=0')
