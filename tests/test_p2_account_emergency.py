from datetime import timedelta
import json
from unittest import TestCase
from unittest.mock import Mock,patch
from uuid import uuid4
from trading_app.p2.demo.account_emergency import CloseOnlyRuntime
from trading_app.p2.demo.account_launcher import load_config,run
from trading_app.p2.storage.journal import atomic_json
import test_p2_account_runtime as fixtures


class EmergencyTests(TestCase):
    def setUp(self):
        self.f=fixtures.RuntimeTests();self.f.setUp();self.addCleanup(self.f.doCleanups)
        self.s=self.f.s;self.c=self.f.c;self.client=self.f.client;self.command=str(uuid4())
        self.client.close_lease.side_effect=self.client.lease.side_effect
        self.client.close_claim.return_value=dict(status='OWNER_CLOSE_ALL',command_id=self.command)
        self.runtime=CloseOnlyRuntime(self.s,self.client,self.command,sleep=lambda _:None)
        self.snapshot=dict(status='FLAT',positions=0,pending=0,unresolved=0,observed_at=self.c.clock().isoformat())

    def test_stopped_halted_worker_can_close_without_signal_or_monitor_calls(self):
        self.c.stop_path.touch();state=self.c.engine.read();state['halted']=True;atomic_json(self.c.engine.path,state)
        with patch('trading_app.p2.demo.account_emergency.CloseAllExecutor') as executor,patch.object(self.c,'status') as monitor:
            executor.return_value.step.side_effect=[dict(self.snapshot,status='PENDING',positions=1),self.snapshot]
            self.assertEqual(self.runtime.run(max_steps=4),'FLAT')
        self.assertEqual(executor.return_value.step.call_count,2)
        self.client.claim.assert_not_called();self.client.lease.assert_not_called();monitor.assert_not_called()
        self.assertTrue(self.c.stop_path.exists());self.assertTrue(self.c.engine.read()['halted'])

    def test_wrong_command_epoch_and_stop_are_not_broker_permissions(self):
        with patch('trading_app.p2.demo.account_emergency.CloseAllExecutor') as executor:
            self.client.close_claim.return_value['command_id']=str(uuid4())
            with self.assertRaisesRegex(ValueError,'COMMAND_CHANGED'):self.runtime.run(max_steps=1)
            self.client.close_lease.side_effect=lambda *a:dict(status='RUNTIME_STOP_REQUESTED',account_id=self.s.binding.account_id)
            self.assertEqual(self.runtime.run(max_steps=1),'STOPPED');executor.assert_not_called()

    def test_gateway_loss_after_close_reuses_executor_journal_and_is_bounded(self):
        with patch('trading_app.p2.demo.account_emergency.CloseAllExecutor') as executor:
            executor.return_value.step.return_value=self.snapshot
            self.client.close_ack.side_effect=[ValueError('PRODUCT_GRANT_UNAVAILABLE'),{'status':'FLAT'}]
            self.assertEqual(self.runtime.run(max_steps=3),'FLAT')
            self.assertEqual(executor.return_value.step.call_count,2)
        self.client.close_lease.side_effect=ValueError('PRODUCT_GRANT_UNAVAILABLE')
        with self.assertRaises(ValueError):self.runtime.run(max_steps=9)
        self.assertEqual(json.loads((self.c.broker.workspace/'close_runtime.json').read_text())['state'],'FAILED')

    def test_launcher_branch_preserves_stop_and_halt_and_never_runs_normal_worker(self):
        path=self.s.root/'config.json';path.write_text(json.dumps(self.f.config()));config=load_config(path)
        self.c.stop_path.touch();state=self.c.engine.read();state['halted']=True;atomic_json(self.c.engine.path,state)
        self.s.__exit__(None,None,None)
        source=self.f.f.f.f.source;source.initialize=Mock();source.close=Mock()
        with patch('trading_app.p2.demo.account_emergency.CloseOnlyRuntime.run',return_value='FLAT') as emergency, \
             patch('trading_app.p2.demo.account_launcher.AccountRuntime.run') as ordinary:
            result=run(config,self.f.f.f.f.secret,'a'*64,source_factory=lambda c:source,
                client_factory=lambda *a:self.client,clock=self.c.clock,close_command=self.command,max_steps=1)
        self.assertFalse(result['ordinary_trading_started']);emergency.assert_called_once();ordinary.assert_not_called()
        self.assertTrue(self.c.stop_path.exists());self.assertTrue(self.c.engine.read()['halted'])
        self.assertFalse(self.f.f.f.n.sends)
