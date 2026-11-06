from copy import deepcopy
from io import StringIO
from uuid import uuid4
from unittest.mock import Mock,patch
from django.test import TestCase
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError,PermissionDenied
from django.core.management import call_command
from .terminal_resources import checked,measure,collect,baselines
from .models import TerminalResourceSample


def fixture():
    return dict(cores=4,total=16000,available=8000,processes=[dict(pid=10,started='fixed',
        path='C:/Test/terminal64.exe',cpu=3,rss=2000,private=3000,handles=100)])


class TerminalResourcesTests(TestCase):
    def setUp(self):
        self.owner=get_user_model().objects.create_user(username='resourceowner',email='owner@example.test',is_superuser=True)
        self.user=get_user_model().objects.create_user(username='resourcecustomer',email='customer@example.test')
    def sample(self,after=None):
        before=fixture();after=after or deepcopy(before);after['processes'][0]['cpu']=5
        return measure(probe=Mock(side_effect=[before,after]),sleep=lambda _:None,clock=Mock(side_effect=[0,2]))
    def test_cpu_normalized_by_machine_processors_and_paths_not_saved(self):
        result=self.sample();self.assertEqual(result['terminals'][0]['machine_cpu_percent'],25)
        self.assertEqual(result['terminal_count'],1);self.assertFalse(result['capacity_accepted'])
        self.assertNotIn('path',result['terminals'][0]);self.assertEqual(result['orders_sent'],0)
    def test_pid_reuse_or_counter_reset_not_reported_as_zero_load(self):
        after=fixture();after['processes'][0]['started']='different'
        self.assertIsNone(self.sample(after)['terminals'][0]['machine_cpu_percent'])
        before=fixture();after=deepcopy(before);after['processes'][0]['cpu']=1
        result=measure(probe=Mock(side_effect=[before,after]),sleep=lambda _:None,clock=Mock(side_effect=[0,2]))
        self.assertIsNone(result['terminals'][0]['machine_cpu_percent'])
    def test_malformed_duplicate_and_nonfinite_process_data_rejected(self):
        for field,value in [('cpu',float('nan')),('rss',-1),('pid',True),('path','relative')]:
            data=fixture();data['processes'][0][field]=value
            with self.assertRaises(ValidationError):checked(data)
        data=fixture();data['processes']*=2
        with self.assertRaises(ValidationError):checked(data)
    def test_owner_only_idempotent_and_cli_same_service(self):
        sampler=Mock(return_value=self.sample());request=uuid4()
        with self.assertRaises(PermissionDenied):collect(self.user,request,sampler=sampler)
        collect(self.owner,request,sampler=sampler);collect(self.owner,request,sampler=sampler)
        sampler.assert_called_once()
        with patch('operations.terminal_resources.measure',return_value=sampler.return_value):
            call_command('product_terminal_resources','sample',owner=self.owner.username,request_id=str(uuid4()),stdout=StringIO())
        self.assertEqual(TerminalResourceSample.objects.count(),2)
    def test_baseline_keeps_different_process_sets_separate(self):
        a=collect(self.owner,uuid4(),sampler=self.sample)
        b=collect(self.owner,uuid4(),sampler=self.sample)
        third=self.sample()
        third['terminals'][0]['pid']+=1
        c=collect(self.owner,uuid4(),sampler=lambda:third)
        bands=baselines([a,b,c])
        self.assertEqual([r['samples'] for r in bands],[1,2])
        self.assertEqual(bands[1]['min_rss'],bands[1]['max_rss'])

    def test_probe_failure_does_not_save_acceptance_and_allows_later_sample(self):
        with self.assertRaises(ValidationError):collect(self.owner,uuid4(),sampler=Mock(side_effect=ValidationError('TEST_FAILED')))
        self.assertEqual(TerminalResourceSample.objects.count(),0)
        collect(self.owner,uuid4(),sampler=self.sample);self.assertEqual(TerminalResourceSample.objects.count(),1)
    def test_no_mt5_is_valid_empty_observation(self):
        data=fixture();data['processes']=[]
        result=measure(probe=lambda:data,sleep=lambda _:None,clock=Mock(side_effect=[0,2]))
        self.assertEqual(result['terminal_count'],0);self.assertFalse(result['broker_connected'])
