from django.test import SimpleTestCase
from .templatetags.presentation import money, precise_number, utcstamp


class ReportPresentationTests(SimpleTestCase):
    def test_money_and_prices_have_different_precision_rules(self):
        self.assertEqual(money('0E-8'),'0.00')
        self.assertEqual(money('1010.00000000'),'1,010.00')
        self.assertEqual(money('-12.345'),'-12.34')
        for raw, expected in [('4026.34100000','4026.341'),('0.02000000','0.02'),
                              ('0E-8','0'),('1E-8','0.00000001'),('100','100')]:
            self.assertEqual(precise_number(raw),expected)

    def test_report_dates_show_explicit_utc_without_internal_microseconds(self):
        self.assertEqual(utcstamp('2026-11-05T07:05:25.533692+06:00'),'05 Nov 2026 · 01:05:25')
