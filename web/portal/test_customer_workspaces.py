from django.test import TestCase, override_settings
from django.contrib.auth import get_user_model
from django.utils import timezone
from trading.models import TradingAccount
from reporting.models import Deal


@override_settings(REQUIRE_ROOT_MFA=False, REQUIRE_VERIFIED_EMAIL=False)
class CustomerWorkspaceTests(TestCase):
    def setUp(self):
        User=get_user_model()
        self.owner=User.objects.create_superuser('owner','owner@example.test')
        self.partner=User.objects.create_superuser('partner','partner@example.test')
        self.customers=[User.objects.create_user(f'client{i}',f'client{i}@example.test') for i in range(3)]
        self.accounts=[]
        for i,user in enumerate([self.owner,self.partner,*self.customers]):
            account=TradingAccount.objects.create(owner=user,label=f'Private account {i}',broker='Fixture')
            self.accounts.append(account)
            Deal.objects.create(account=account,source_id=f'deal-{i}',digest=str(i)*64,occurred_at=timezone.now(),
                kind='trade',origin='manual',currency='USD',symbol=f'SYMBOL{i}',side='BUY',profit=i+1)
        self.client.force_login(self.owner)

    def test_usage_counts_all_customer_accounts_and_only_active_capacity(self):
        from datetime import timedelta
        from billing.models import PackageVersion, Subscription
        customer = self.customers[0]
        plan = PackageVersion.objects.create(name='Studio', mode='fixed', price=100, bundle_size=4)
        sub = Subscription.objects.create(owner=customer, package=plan, slots=4,
                                          paid_through=timezone.now()+timedelta(days=12))
        for viewer, path in ((self.owner, f'/users/{customer.public_id}/accounts/'), (customer, '/accounts/')):
            self.client.force_login(viewer)
            page = self.client.get(path, {'q':'no matching account'})
            self.assertEqual(page.context['account_usage'], {'added':1, 'remaining':3, 'limit':4})
            self.assertContains(page, 'Slots left')
        sub.paid_through = timezone.now()-timedelta(days=1)
        sub.save(update_fields=['paid_through'])
        self.assertEqual(self.client.get('/accounts/').context['account_usage'], {'added':1,'remaining':0,'limit':0})

    def test_personal_pages_do_not_mix_other_admin_or_customer_accounts(self):
        for user,index in [(self.owner,0),(self.partner,1),(self.customers[0],2)]:
            self.client.force_login(user)
            for path in ('/accounts/','/overview/','/trades/'):
                response=self.client.get(path)
                self.assertEqual(response.status_code,200,path)
                for other in range(5):
                    if other!=index:self.assertNotContains(response,f'Private account {other}')
                if path!='/overview/':self.assertContains(response,f'Private account {index}')

    def test_customer_navigation_and_scoped_reports(self):
        user=self.customers[0]
        response=self.client.get('/users/')
        self.assertContains(response,f'/users/{user.public_id}/accounts/')
        response=self.client.get(f'/users/{user.public_id}/accounts/')
        self.assertContains(response,user.email)
        self.assertContains(response,'Private account 2')
        self.assertNotContains(response,'Private account 3')
        self.assertNotContains(response,'class="account-add"')
        response=self.client.get('/trades/',{'customer':str(user.public_id)})
        self.assertContains(response,'SYMBOL2');self.assertNotContains(response,'SYMBOL3')

    def test_scope_survives_api_totals_export_search_and_pagination(self):
        params={'customer':str(self.customers[0].public_id),'page':1,'page_size':10}
        report=self.client.get('/api/v1/reports/',params).json()
        self.assertEqual(len(report['rows']),1)
        self.assertEqual(report['rows'][0]['symbol'],'SYMBOL2')
        self.assertEqual(float(report['totals'][0]['trading_net']),3)
        csv=self.client.get('/api/v1/reports/export/',params).content.decode()
        self.assertIn('Private account 2',csv);self.assertNotIn('Private account 3',csv)
        choices=self.client.get('/workspace/options/accounts/',params).json()['results']
        self.assertEqual([x['id'] for x in choices],[str(self.accounts[2].pk)])
        personal=self.client.get('/api/v1/reports/export/',{'scope':'personal'}).content.decode()
        self.assertIn('Private account 0',personal);self.assertNotIn('Private account 2',personal)

    def test_wrong_customer_account_combination_is_rejected(self):
        params={'customer':str(self.customers[0].public_id),'account':str(self.accounts[3].pk)}
        for path in ('/trades/','/api/v1/reports/','/api/v1/reports/export/'):
            self.assertEqual(self.client.get(path,params).status_code,404)
        self.assertEqual(self.client.get(f'/accounts/{self.accounts[3].pk}/',params).status_code,404)

    def test_customer_cannot_request_admin_scope_even_with_own_public_id(self):
        self.client.force_login(self.customers[0])
        for path in (f'/users/{self.customers[1].public_id}/accounts/','/trades/','/api/v1/reports/','/workspace/options/accounts/'):
            self.assertEqual(self.client.get(path,{'customer':str(self.customers[0].public_id)}).status_code,403)
        self.assertEqual(self.client.get('/trades/',{'scope':'fleet'}).status_code,403)

    def test_explicit_admin_customer_account_link_identifies_owner(self):
        response=self.client.get(f'/accounts/{self.accounts[2].pk}/')
        self.assertEqual(response.status_code,200)
        self.assertContains(response,self.customers[0].email)
        self.assertNotContains(response,'Private account 3')

    def test_admin_fleet_report_is_explicit(self):
        response=self.client.get('/trades/',{'scope':'fleet'})
        self.assertContains(response,'Platform trade history')
        for i in range(5):self.assertContains(response,f'SYMBOL{i}')
