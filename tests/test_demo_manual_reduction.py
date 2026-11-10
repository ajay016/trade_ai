from decimal import Decimal
from unittest import TestCase
from demo_manual_reduction import reduction_volume


class ReductionSizeTests(TestCase):
    def test_only_broker_sized_positive_remainders(self):
        self.assertEqual(reduction_volume('.03','.01','.01','.01'),Decimal('.02'))
        self.assertEqual(reduction_volume('.02','.01','.01','.01'),Decimal('.01'))

    def test_minimum_position_cannot_be_partially_closed(self):
        for amount in ('.01','.005','0','-.01','NaN','Infinity','100'):
            with self.subTest(amount=amount),self.assertRaises(ValueError):
                reduction_volume('.01',amount,'.01','.01')

    def test_invalid_spec_or_fraction_is_rejected(self):
        for args in [('.03','.01','0','.01'),('.03','.01','.01','0'),('.025','.01','.01','.01')]:
            with self.assertRaises(ValueError):reduction_volume(*args)
