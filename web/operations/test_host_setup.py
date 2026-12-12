from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError,PermissionDenied
from django.test import TestCase,override_settings
from .models import WorkerHost
from .host_setup import save_host, resize_host


@override_settings(REQUIRE_ROOT_MFA=False,REQUIRE_VERIFIED_EMAIL=False)
class HostSetupTests(TestCase):
    def setUp(self):
        self.root=get_user_model().objects.create_superuser('host-root','root@example.test')
        self.customer=get_user_model().objects.create_user('host-customer')

    def test_new_and_existing_name_preserve_capacity(self):
        row=save_host(self.root,'local-pc','My Windows computer',3,1)
        self.assertEqual(row.label,'My Windows computer')
        save_host(self.root,'local-pc','Trading computer',3,1)
        with self.assertRaises(ValidationError):save_host(self.root,'local-pc','Changed',4,1)
        row.refresh_from_db();self.assertEqual(row.capacity,3);self.assertEqual(row.label,'Trading computer')
        self.assertIsNone(row.heartbeat_at)
        self.assertEqual(WorkerHost.objects.count(),1)

    def test_500_terminals_have_independent_sql_pages_and_search(self):
        from django.db import connection
        from django.test.utils import CaptureQueriesContext
        from .models import TerminalSlot
        hosts = WorkerHost.objects.bulk_create([WorkerHost(name=f'node-{i:02}') for i in range(12)])
        TerminalSlot.objects.bulk_create([TerminalSlot(host=hosts[i % 12], name=f'terminal-{i:03}',
            terminal_path=f'C:/terminals/{i}/terminal64.exe') for i in range(500)])
        self.client.force_login(self.root)
        url = '/controllers/hosts/terminals/'
        with CaptureQueriesContext(connection) as captured:
            result = self.client.get(url, {'slot_page':50})
        self.assertEqual(result.context['slot_paging']['count'],500)
        self.assertEqual(len(result.context['slots']),10)
        self.assertContains(result,'data-label="#">491</td>')
        self.assertTrue(any('LIMIT 10 OFFSET 490' in q['sql'] for q in captured))
        self.assertNotContains(result,'terminal-000')
        result = self.client.get(url, {'slot_search':'terminal-499'})
        self.assertEqual([r['label'] for r in result.context['slots']],['terminal-499'])
        result = self.client.get(url, {'machine':'node-11','slot_page':2})
        self.assertTrue(all(r['machine_key']=='node-11' for r in result.context['slots']))
        self.assertEqual(self.client.get(url, {'slot_page_size':500}).status_code,400)

    def test_host_pages_only_render_the_selected_task(self):
        sections = {'': 'section-machines', 'terminals/': 'terminal-slots',
                    'pairing/': 'remote-workers', 'register/': 'section-register-machine',
                    'gateway/': 'section-worker-connection', 'recovery/': 'reload-services'}
        for path, selected in sections.items():
            url = '/controllers/hosts/' + path
            with self.subTest(url=url):
                self.client.force_login(self.customer)
                self.assertEqual(self.client.get(url).status_code, 403)
                self.client.force_login(self.root)
                response = self.client.get(url)
                self.assertContains(response, f'id="{selected}"')
                for other in set(sections.values()) - {selected}:
                    self.assertNotContains(response, f'id="{other}"')

    def test_host_selector_paging_and_owner_scope(self):
        WorkerHost.objects.bulk_create([WorkerHost(name=f'node-{i:02}', mode='mt5_readonly') for i in range(31)])
        path='/workspace/options/preparation-hosts/'
        self.client.force_login(self.customer)
        self.assertEqual(self.client.get(path).status_code,403)
        self.client.force_login(self.root)
        page=self.client.get(path,{'page':2}).json()
        self.assertEqual(len(page['results']),6)
        self.assertFalse(page['more'])
        self.assertEqual(self.client.get(path,{'q':'node-30'}).json()['results'][0]['text'],'Node 30')

    def test_capacity_totals_survive_paging_one_users_account_labels(self):
        from .models import AccountWorker, BrokerTerminalTemplate, TerminalSlot
        from trading.models import TradingAccount
        host=save_host(self.root,'remote-host','Remote server',20,1)
        BrokerTerminalTemplate.objects.create(host=host,broker='*',actor=self.root,sha256='a'*64,size=5)
        for i in range(15):
            label=f'Account {i:02}'
            account=TradingAccount.objects.create(owner=self.root,label=label,broker='exness',server='test')
            slot=TerminalSlot.objects.create(host=host,name=f'slot-{i:02}',terminal_path=f'C:/test/{i}')
            AccountWorker.objects.create(account=account,slot=slot)
        self.client.force_login(self.root)
        query={f'used_labels_{self.root.pk}_{host.name}_page':2}
        result=self.client.get('/controllers/capacity/',query)
        self.assertEqual(result.context['installed'],15)
        row=result.context['allocations'][0]
        self.assertEqual(row['used'],15)
        self.assertEqual(row['used_labels'],[f'Account {i:02}' for i in range(10,15)])

    def test_owner_controls_and_friendly_default(self):
        self.assertEqual(WorkerHost(name='local-pc').label,'This Windows computer')
        with self.assertRaises(PermissionDenied):save_host(self.customer,'node','Node',1,1)
        self.client.force_login(self.customer)
        self.assertEqual(self.client.get('/controllers/hosts/').status_code,403)
        self.client.force_login(self.root)
        self.assertEqual(self.client.post('/controllers/hosts/',{'name':'node','label':'Windows server','capacity':'2','concurrency':'1'}).status_code,302)
        self.assertContains(self.client.get('/controllers/hosts/'),'Windows server')

    def test_cleanup_refresh_is_owner_only_paged_and_excludes_parked_slots(self):
        from uuid import uuid4
        from django.utils import timezone
        from .models import ParkedTerminal, TerminalCleanup, TerminalSlot, WindowsSeat
        for index in range(11):
            name = f'host-{index:02}'
            host = save_host(self.root, name, name, 3, 1)
        for index in range(3):
            slot = TerminalSlot.objects.create(host=host,name=f'slot-{index}',
                                               terminal_path=f'C:/{index}/terminal64.exe',enabled=index == 0)
            if index:
                TerminalCleanup.objects.create(account_id=uuid4(),slot=slot,owner=self.root,
                    label=f'Removed {index}',retry_at=timezone.now())
            if index == 2:
                ParkedTerminal.objects.create(slot=slot,was_enabled=True)
        WindowsSeat.objects.create(host=host,owner=self.customer)
        def status(query):
            return self.client.get('/controllers/hosts/?'+query, HTTP_X_TRADEHUM_SLOTS='status')
        self.client.force_login(self.customer)
        self.assertEqual(status('page=2').status_code,403)
        self.client.force_login(self.root)
        second = status('page=2').json()['machines']
        self.assertEqual([row['name'] for row in second],['host-10'])
        counts = second[0]['counts']
        self.assertEqual([counts[k] for k in ('in_use','cleaning','reserved','committed','minimum','available')],
                         [1,1,1,3,3,0])
        self.assertFalse(counts['accepts_bookings'])
        self.assertEqual(status('machine=host-10').json()['machines'],second)
        self.assertEqual(status('machine=missing').json()['machines'],[])
        with self.assertRaises(ValidationError):
            resize_host(self.root,host.name,2,3)
        page = self.client.get('/controllers/hosting/servers/'+str(host.pk)+'/')
        self.assertContains(page, 'Removed 1')
        self.assertContains(page, 'Waiting for the worker to start cleanup')

    def test_resize_five_to_three_counts_bookings_but_ignores_parked_accounts(self):
        from .models import TerminalSlot, WindowsSeat, ParkedTerminal
        from .host_setup import machine_counts, machines_with_counts
        host=save_host(self.root,'node','Windows',5,3)
        for i in range(4):
            slot=TerminalSlot.objects.create(host=host,name=f'slot{i}',terminal_path=f'C:/{i}/terminal64.exe')
            if i>=2:
                ParkedTerminal.objects.create(slot=slot,was_enabled=True)
        for _ in range(3):
            WindowsSeat.objects.create(host=host,owner=self.customer)
        counts=machine_counts(machines_with_counts().get(pk=host.pk))
        self.assertEqual((counts['installed'],counts['reserved'],counts['minimum']),(2,3,5))
        with self.assertRaises(ValidationError):
            resize_host(self.root,'node',3,5)
        WindowsSeat.objects.filter(host=host).delete()
        self.assertEqual(machine_counts(machines_with_counts().get(pk=host.pk))['minimum'],3)
        self.assertEqual(resize_host(self.root,'node',3,5).capacity,3)

    def test_resize_rejects_stale_changes_customers_and_reserved_slots(self):
        from .models import TerminalSlot
        host=save_host(self.root,'node','Windows',2,1)
        for name in ('one','two'):
            TerminalSlot.objects.create(host=host,name=name,terminal_path=f'C:/{name}/terminal64.exe')
        with self.assertRaises(PermissionDenied):resize_host(self.customer,'node',3,2)
        with self.assertRaises(ValidationError):resize_host(self.root,'node',1,2)
        with self.assertRaises(ValidationError):resize_host(self.root,'node',3,1)
        self.assertEqual(resize_host(self.root,'node',3,2).capacity,3)

    @override_settings(LOCAL_MT5_NODE='windows-local')
    def test_fleet_summary_checks_freshness_and_remote_identity(self):
        from datetime import timedelta
        from django.utils import timezone
        from worker_gateway.models import Worker, HostConnection
        now=timezone.now()
        local=save_host(self.root,'windows-local','Main PC',2,1)
        remote=save_host(self.root,'remote','Remote PC',2,1)
        never=save_host(self.root,'never','Unused',1,1)
        WorkerHost.objects.filter(pk__in=[local.pk,remote.pk]).update(heartbeat_at=now)
        self.client.force_login(self.root)
        def summary():
            return self.client.get('/controllers/hosting/').context['totals']
        self.assertEqual(summary(),{'registered':3,'online':1})
        HostConnection.objects.create(host=remote,worker=Worker.objects.create(label='remote worker'))
        self.assertEqual(summary()['online'],2)
        WorkerHost.objects.filter(pk=remote.pk).update(heartbeat_at=now-timedelta(seconds=91))
        self.assertEqual(summary()['online'],1)
        result=self.client.get('/controllers/hosts/',{'machine':never.name})
        self.assertEqual([row.pk for row in result.context['hosts']],[never.pk])
