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

    def test_remainder_proof_preserves_both_tickets_and_all_protection(self):
        from copy import deepcopy
        from demo_partial_acceptance import remainder_matches
        before=dict(positions=2,pending=0,position_details=[dict(identifier=i,ticket=i,symbol='GOLD',type=1,
            volume=.02,price_open=4000,sl=4020,tp=3990) for i in (1,2)])
        after=deepcopy(before);after['position_details'][0]['volume']=.01
        self.assertTrue(remainder_matches(before,after,1,'.01'))
        for index,key,value in [(0,'volume',.02),(1,'volume',.01),(0,'sl',4019),(0,'ticket',99),
                                (1,'tp',3980),(0,'identifier',2),(0,'price_open',4001)]:
            bad=deepcopy(after);bad['position_details'][index][key]=value
            self.assertFalse(remainder_matches(before,bad,1,'.01'))
        bad=deepcopy(after);bad['position_details'].append(deepcopy(bad['position_details'][0]))
        self.assertFalse(remainder_matches(before,bad,1,'.01'))
