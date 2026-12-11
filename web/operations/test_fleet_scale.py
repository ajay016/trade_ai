"""Exercise the placement planner with real Postgres and synthetic paid customers."""
from datetime import timedelta
from time import perf_counter

from django.contrib.auth import get_user_model
from django.db import connection
from django.test import TestCase, TransactionTestCase
from django.test.utils import CaptureQueriesContext
from django.utils import timezone
from billing.models import PackageVersion, Subscription
from trading.models import TradingAccount
from worker_gateway.models import HostConnection, Worker
from .capacity import booking_plan, reconcile
from .fleet import register_host
from .models import BrokerTerminalTemplate, PendingAccountSetup


class FleetQueueScaleTests(TestCase):
    def test_fifty_five_hundred_and_one_thousand_customers_compete_for_ten_places(self):
        now = timezone.now()
        user = get_user_model()
        owner = user.objects.create_superuser('owner','owner@example.test')
        package = PackageVersion.objects.create(name='One', mode='fixed', bundle_size=1, price=10)
        host = register_host('scale-worker', 'mt5_readonly', 10, 1)
        BrokerTerminalTemplate.objects.create(host=host, broker='*', actor=owner, size=100)
        HostConnection.objects.create(host=host, worker=Worker.objects.create(label='scale-worker'))
        host.heartbeat_at = now
        host.save(update_fields=['heartbeat_at'])
        first_accounts = []
        previous = 0
        for count in (50, 500, 1000):
            users = user.objects.bulk_create([user(username=f'u{i}',email=f'u{i}@example.test')
                                              for i in range(previous, count)])
            Subscription.objects.bulk_create([Subscription(owner=u, package=package, slots=1,
                                              paid_through=now+timedelta(days=30)) for u in users])
            accounts = TradingAccount.objects.bulk_create([TradingAccount(owner=u,label=u.username,
                                              environment='live',broker='Exness',masked_login='***') for u in users])
            first_accounts = first_accounts or [a.pk for a in accounts[:10]]
            PendingAccountSetup.objects.bulk_create([PendingAccountSetup(account=a, protected_details=b'',
                                              expires_at=now+timedelta(days=7),retry_at=now) for a in accounts])
            started = perf_counter()
            with CaptureQueriesContext(connection) as queries:
                plan = booking_plan([host], now)
            elapsed = perf_counter()-started
            self.assertEqual([seat.account_id for seat in plan.additions], first_accounts)
            self.assertEqual(plan.free[host.pk], 0)
            self.assertEqual(len(plan.targets), count)
            self.assertLess(len(queries), 15)
            print(f'Fleet planner: {count} waiting, 10 places, {len(queries)} SQL queries, {elapsed:.3f}s')
            previous = count
        from .models import CapacityDelivery, CapacityNotice, WindowsSeat
        started = perf_counter()
        with CaptureQueriesContext(connection) as queries:
            reconcile(now)
        elapsed = perf_counter() - started
        self.assertLess(len(queries), 65)
        self.assertEqual(WindowsSeat.objects.count(), 10)
        self.assertEqual(CapacityNotice.objects.filter(stage='payment', resolved_at=None).count(), 990)
        self.assertEqual(CapacityDelivery.objects.filter(channel='email').count(), 990)
        print(f'Fleet reconciliation: 1,000 waiting, 10 placed, 990 notices, {len(queries)} SQL queries, {elapsed:.3f}s')
        reconcile(now)
        self.assertEqual(WindowsSeat.objects.count(), 10)
        self.assertEqual(CapacityDelivery.objects.filter(channel='email').count(), 990)


class FleetContentionTests(TransactionTestCase):
    def test_four_allocators_share_ten_places_under_growing_backlog(self):
        from concurrent.futures import ThreadPoolExecutor
        from threading import Barrier
        from django.db import close_old_connections, connections, transaction
        from .capacity import lock_pool
        from .models import CapacityNotice, WindowsSeat

        users=get_user_model()
        actor=users.objects.create_superuser('load-owner','load-owner@example.test')
        package=PackageVersion.objects.create(name='One',mode='fixed',bundle_size=1,price=10)
        host=register_host('load-test','mt5_readonly',10,1)
        BrokerTerminalTemplate.objects.create(host=host,broker='*',actor=actor,size=100)
        HostConnection.objects.create(host=host,worker=Worker.objects.create(label=host.name))
        start=timezone.now()
        previous=0
        for count in (50,500,1000):
            batch=users.objects.bulk_create([users(username=f'load-{n}',email=f'load-{n}@example.test') for n in range(previous,count)])
            Subscription.objects.bulk_create([Subscription(owner=u,package=package,slots=1,
                paid_through=start+timedelta(days=30)) for u in batch])
            accounts=TradingAccount.objects.bulk_create([TradingAccount(owner=u,label=u.username,
                environment='live',broker='Exness',masked_login='***') for u in batch])
            PendingAccountSetup.objects.bulk_create([PendingAccountSetup(account=a,protected_details=b'',
                expires_at=start+timedelta(days=7),retry_at=start) for a in accounts])
            now=timezone.now()
            host.heartbeat_at=now
            host.save(update_fields=['heartbeat_at'])
            barrier=Barrier(4,timeout=15)
            def allocator():
                close_old_connections()
                try:
                    barrier.wait()
                    before=perf_counter()
                    with transaction.atomic():
                        lock_pool()
                        acquired=perf_counter()
                        reconcile(now)
                    return acquired-before,perf_counter()-before
                finally:
                    connections.close_all()
            with ThreadPoolExecutor(max_workers=4) as pool:
                durations=list(pool.map(lambda _:allocator(),range(4)))
            self.assertEqual(WindowsSeat.objects.filter(host=host).count(),10)
            self.assertEqual(WindowsSeat.objects.values('account_id').distinct().count(),10)
            self.assertEqual(CapacityNotice.objects.filter(stage='payment',resolved_at=None).count(),count-10)
            print(f'Concurrent allocation {count} accounts, 4 callers: max lock wait '
                  f'{max(v[0] for v in durations):.3f}s, last commit {max(v[1] for v in durations):.3f}s')
            previous=count
