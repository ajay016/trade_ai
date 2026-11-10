from unittest import TestCase
from demo_network_outage import OfflineProof

class NetworkProofTests(TestCase):
    def test_requires_three_minutes_of_continuous_observed_disconnect(self):
        p=OfflineProof()
        for t in range(0,181,5):p.observe(t,False)
        self.assertEqual(p.longest,180)
    def test_connected_unknown_and_long_observation_gaps_restart_proof(self):
        for value in (True,None):
            p=OfflineProof()
            for t in range(0,91,5):p.observe(t,False)
            p.observe(95,value)
            for t in range(100,191,5):p.observe(t,False)
            self.assertEqual(p.longest,90)
        p=OfflineProof();p.observe(0,False);p.observe(181,False)
        self.assertEqual(p.longest,0)
from copy import deepcopy
from demo_network_existing import unchanged_exposure
from unittest import TestCase

class ExistingExposureTests(TestCase):
    def test_identical_positions_ignore_list_order(self):
        before={'position_details':[{'identifier':2,'volume':.02,'sl':4000,'tp':4100},{'identifier':1,'volume':.01,'sl':4000,'tp':4100}], 'pending_tickets':[8,7]}
        after=deepcopy(before);after['position_details'].reverse();after['pending_tickets'].reverse()
        self.assertTrue(unchanged_exposure(before,after))
    def test_new_position_reduction_protection_or_pending_change_does_not_pass(self):
        before={'position_details':[{'identifier':1,'volume':.02,'sl':4000,'tp':4100}], 'pending_tickets':[]}
        for field,value in [('identifier',2),('volume',.01),('sl',4010),('tp',4110)]:
            after=deepcopy(before);after['position_details'][0][field]=value
            self.assertFalse(unchanged_exposure(before,after))
        after=deepcopy(before);after['pending_tickets']=[1];self.assertFalse(unchanged_exposure(before,after))

from datetime import datetime,timezone,timedelta
from unittest.mock import Mock,patch
from demo_network_existing import recovered_sample,wait_recovered

class RecoveryQuoteTests(TestCase):
    def test_recent_listening_without_fresh_broker_quote_is_not_ready(self):
        now=datetime.now(timezone.utc);s={'state':'Listening for signals','heartbeat':now.isoformat()}
        self.assertFalse(recovered_sample(s,{'status':'TERMINAL_UNAVAILABLE'},now))
        self.assertFalse(recovered_sample(s,{'status':'STALE_QUOTE'},now))
        self.assertTrue(recovered_sample(s,{'quote_status':'FRESH_DEMO_QUOTE'},now))
        self.assertFalse(recovered_sample(s,{'quote_status':'FRESH_DEMO_QUOTE'},now+timedelta(seconds=1)))
    def test_transient_probe_failure_waits_for_two_fresh_observations(self):
        now=datetime.now(timezone.utc);s={'state':'Listening for signals','heartbeat':now.isoformat()}
        probe=Mock(side_effect=[{'status':'TERMINAL_UNAVAILABLE'},{'quote_status':'FRESH_DEMO_QUOTE'},{'status':'STALE_QUOTE'},{'quote_status':'FRESH_DEMO_QUOTE'},{'quote_status':'FRESH_DEMO_QUOTE'}])
        with patch('demo_network_existing.time.sleep'):
            self.assertEqual(wait_recovered(lambda:s,probe,now,lambda:None)[0],s)
        self.assertEqual(probe.call_count,5)
