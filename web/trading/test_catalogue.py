from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied,ValidationError
from django.test import TestCase,override_settings
from portal.forms import account_form,decode
from .models import BrokerServer,BrokerCatalogueEvent
from .catalogue import save_entry


@override_settings(REQUIRE_ROOT_MFA=False,REQUIRE_VERIFIED_EMAIL=False)
class CatalogueTests(TestCase):
    def setUp(self):
        self.root=get_user_model().objects.create_superuser('catalogue-root','root@example.test')
        self.user=get_user_model().objects.create_user('catalogue-user','customer@example.test')

    def test_case_insensitive_idempotence_exact_broker_spelling_preserved(self):
        a=save_entry(self.root,'Exness','Exness-MT5Trial','demo')
        b=save_entry(self.root,'EXNESS','EXNESS-MT5TRIAL','demo',False)
        self.assertEqual(a.pk,b.pk);self.assertEqual(b.server,'Exness-MT5Trial')
        self.assertFalse(b.active);self.assertEqual(BrokerServer.objects.count(),1)
        self.assertEqual(BrokerCatalogueEvent.objects.count(),2)
        with self.assertRaises(PermissionDenied):save_entry(self.user,'x','y','demo')
        with self.assertRaises(ValidationError):save_entry(self.root,'x','y','real')

    def test_database_dropdown_and_tampered_profile(self):
        row=save_entry(self.root,'Fixture','Demo-Server','demo')
        self.assertEqual(account_form()['fields'][1]['options_url'],'/workspace/options/broker-servers/')
        self.client.force_login(self.user)
        self.assertIn('Demo-Server',self.client.get('/workspace/options/broker-servers/').json()['results'][0]['text'])
        real=save_entry(self.root,'Fixture','Real-Server','live')
        for mode, expected in [('live',real),('demo',row)]:
            options=self.client.get('/workspace/options/broker-servers/',{'environment':mode}).json()
            self.assertEqual([option['id'] for option in options['results']], [str(expected.pk)])
        mismatch=self.client.post('/accounts/new/',{'broker_profile':str(row.pk),'environment':'live'},HTTP_X_REQUESTED_WITH='XMLHttpRequest')
        self.assertEqual(mismatch.status_code,400)
        self.assertIn('selected account type',mismatch.json()['error'])
        _,_,payload,_=decode('account',{'broker_profile':str(row.pk),'broker':'injected','environment':'live'})
        self.assertEqual(payload['server'],'Demo-Server');self.assertEqual(payload['environment'],'demo')
        save_entry(self.root,'Fixture','Demo-Server','demo',False)
        with self.assertRaises(ValidationError):decode('account',{'broker_profile':str(row.pk)})
        response=self.client.post('/actions/account/',{'broker_profile':str(row.pk)},follow=True)
        self.assertEqual(response.status_code,200)
        self.assertContains(response,'Check the form fields')

    def test_custom_server_overrides_a_previous_dropdown_selection(self):
        listed=save_entry(self.root,'Fixture','OldServer','demo')
        _,_,value,_=decode('account',{'broker_profile':str(listed.pk),'server_entry':'custom',
                                      'broker':'Exness','server':'Exness-New98','environment':'demo'})
        self.assertEqual((value['broker'],value['server']),('Exness','Exness-New98'))

    def test_owner_page_customer_denied_real_metadata_choice(self):
        self.client.force_login(self.user)
        self.assertEqual(self.client.get('/controllers/brokers/').status_code,403)
        self.client.force_login(self.root)
        response=self.client.post('/controllers/brokers/',{'broker':'Fixture','server':'Real-Server','environment':'live','active':'on'})
        self.assertEqual(response.status_code,302)
        self.assertContains(self.client.get('/controllers/brokers/'),'Real-Server')
        self.assertContains(self.client.get('/controllers/brokers/'),'Workspace')
