from django.test import TestCase,override_settings
from .test_payments import PaymentFixtures
from .models import PaymentQuote,PaymentClaim


@override_settings(REQUIRE_ROOT_MFA=False,REQUIRE_VERIFIED_EMAIL=False)
class PaymentPagingTests(PaymentFixtures,TestCase):
    def setUp(self):
        super().setUp()
        PaymentQuote.objects.bulk_create([PaymentQuote(invoice=self.invoice,route=self.route,amount_usdt=25,
            expires_at=self.quote.expires_at,active=False,created_by=self.root) for _ in range(60)])
        PaymentClaim.objects.bulk_create([PaymentClaim(quote=self.quote,reference=f'receipt-{i:03}',status='rejected') for i in range(65)])

    def test_sections_keep_separate_pages_and_scope(self):
        self.client.force_login(self.owner)
        response=self.client.get('/api/v1/payments/',{'quotes_page':2,'claims_page':3,'quotes_page_size':25,'claims_page_size':25})
        self.assertEqual(response.status_code,200)
        data=response.json()
        self.assertEqual(len(data['quotes']),25);self.assertEqual(len(data['claims']),15)
        self.assertEqual(data['quote_pages']['count'],61)
        self.assertIn('claims_page=3',data['quote_pages']['next'])
        self.assertIn('quotes_page=2',data['claim_pages']['previous'])
        self.client.force_login(self.other)
        hidden=self.client.get('/api/v1/payments/').json()
        self.assertEqual(hidden['claims'],[]);self.assertEqual(hidden['quotes'],[])

    def test_invalid_sort_and_filter_before_page(self):
        self.client.force_login(self.root)
        self.assertEqual(self.client.get('/api/v1/payments/',{'claims_sort':'password'}).status_code,400)
        data=self.client.get('/api/v1/payments/',{'payment_search':'receipt-00'}).json()
        self.assertEqual(data['claim_pages']['count'],10)
