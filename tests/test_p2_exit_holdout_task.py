"""Windows task definition and ownership tests; no real OS task registration."""
from datetime import datetime,UTC
import json
from pathlib import Path
from unittest import TestCase,main
from unittest.mock import Mock,patch
import xml.etree.ElementTree as ET

import test_p2_exit_holdout as fixtures
from trading_app.services import p2_exit_holdout_task as task,p2_exit_holdout_auto as auto,p2_exit_holdout as collector
from trading_app.p2 import exit_holdout as h


class TaskTests(TestCase):
    setUp=fixtures.HoldoutTests.setUp
    terminal=r'C:\Program Files\MetaTrader 5\terminal64.exe'

    def owned(self):return dict(exists=True,action_count=1,**task.action(self.root,self.terminal))

    def test_xml_runs_project_python_without_admin_password_or_waking(self):
        xml=ET.fromstring(task.task_xml(self.root,self.terminal,'S-1-5-test',now=datetime(2026,10,24,tzinfo=UTC)))
        def text(path):return xml.find(path,{'t':task.NS}).text
        self.assertEqual(text('t:Triggers/t:TimeTrigger/t:Repetition/t:Interval'),'PT15M')
        self.assertEqual(text('t:Principals/t:Principal/t:LogonType'),'InteractiveToken')
        self.assertEqual(text('t:Principals/t:Principal/t:RunLevel'),'LeastPrivilege')
        self.assertEqual(text('t:Settings/t:WakeToRun'),'false')
        self.assertEqual(text('t:Settings/t:MultipleInstancesPolicy'),'IgnoreNew')
        self.assertEqual(text('t:Settings/t:ExecutionTimeLimit'),'PT35M')
        self.assertEqual(text('t:Actions/t:Exec/t:WorkingDirectory'),str(self.root.resolve()))
        self.assertIn('p2_exit_holdout_task work',text('t:Actions/t:Exec/t:Arguments'))
        self.assertNotIn('p2_demo_run',ET.tostring(xml,encoding='unicode'))

    def test_xml_escapes_paths_and_keeps_spaces(self):
        root=self.root/'space & folder'
        xml=ET.fromstring(task.task_xml(root,self.terminal,'S-1'))
        node=xml.find('t:Actions/t:Exec/t:WorkingDirectory',{'t':task.NS})
        self.assertEqual(node.text,str(root.resolve()))
        self.assertIn('"C:\\Program Files',task.action(root,self.terminal)['arguments'])

    def test_task_name_is_project_specific(self):
        self.assertEqual(task.task_name(self.root),task.task_name(self.root))
        self.assertNotEqual(task.task_name(self.root),task.task_name(self.root/'other'))

    def test_foreign_task_is_never_modified(self):
        state=self.owned();state['arguments']='another application'
        for command in ('install','enable','disable','run','remove'):
            with patch.object(task,'inspect_task',return_value=state),patch.object(task,'powershell') as ps:
                with self.assertRaisesRegex(ValueError,'ACTION_MISMATCH'):task.control(self.root,self.terminal,command)
                ps.assert_not_called()

    def test_multiple_actions_are_rejected(self):
        state=self.owned();state['action_count']=2
        with self.assertRaisesRegex(ValueError,'ACTION_MISMATCH'):task.verify_owned(self.root,self.terminal,state)

    def test_failed_install_does_not_enable_collection(self):
        python=Path(task.action(self.root,self.terminal)['executable']);python.parent.mkdir(parents=True);python.touch()
        with patch.object(task,'inspect_task',return_value={'exists':False}),patch.object(task,'powershell',side_effect=['S-1',ValueError('install failed')]):
            with self.assertRaisesRegex(ValueError,'install failed'):task.control(self.root,self.terminal,'install')
        self.assertFalse(auto.config(self.root)['enabled'])

    def test_successful_install_replaces_codex_metadata(self):
        auto.configure(self.root,True,'old-codex')
        python=Path(task.action(self.root,self.terminal)['executable']);python.parent.mkdir(parents=True);python.touch()
        with patch.object(task,'inspect_task',side_effect=[{'exists':False},self.owned(),self.owned()]),patch.object(task,'powershell',side_effect=['S-1','']):
            result=task.control(self.root,self.terminal,'install')
        c=result['collector']['config'];self.assertIsNone(c['automation_id'])
        self.assertEqual(c['scheduler'],'WINDOWS_TASK_SCHEDULER');self.assertTrue(c['enabled'])

    def test_disable_and_enable_change_only_research_configuration(self):
        runtime=self.root/'runtime.json';runtime.write_text('risk')
        with patch.object(task,'inspect_task',return_value=self.owned()),patch.object(task,'powershell'):
            task.control(self.root,self.terminal,'disable');self.assertFalse(auto.config(self.root)['enabled'])
            task.control(self.root,self.terminal,'enable');self.assertTrue(auto.config(self.root)['enabled'])
        self.assertEqual(runtime.read_text(),'risk')

    def test_remove_clears_task_metadata(self):
        with patch.object(task,'inspect_task',side_effect=[self.owned(),{'exists':False}]),patch.object(task,'powershell'):
            result=task.control(self.root,self.terminal,'remove')
        self.assertFalse(result['windows']['exists']);self.assertEqual(auto.config(self.root)['windows_task'],'')

    def test_work_writes_log_and_disables_finished_task(self):
        with patch.object(auto,'tick',return_value={'state':'FINISHED','orders_sent':0}),patch.object(task,'control') as control:
            self.assertEqual(task.work(self.root,self.terminal),0)
        control.assert_called_once_with(self.root,self.terminal,'disable')
        self.assertIn('FINISHED',(h.workspace(self.root)/'windows_task.log').read_text())

    def test_work_blocks_without_touching_task_or_trading(self):
        with patch.object(auto,'tick',return_value={'state':'BLOCKED','error':'P2_EXIT_EXTENSION_DEMO_NOT_HEALTHY'}),patch.object(task,'control') as control:
            self.assertEqual(task.work(self.root,self.terminal),2)
        control.assert_not_called()

    def test_log_rotation_is_bounded(self):
        with patch.object(auto,'tick',return_value={'state':'WAITING_FOR_MT5'}):
            for _ in range(3):task.work(self.root,self.terminal)
        self.assertTrue((h.workspace(self.root)/'windows_task.previous.log').exists())
        self.assertEqual(len(list(h.workspace(self.root).glob('windows_task*.log'))),2)

    def test_task_reports_windows_without_codex_requirement(self):
        auto.configure(self.root,True,windows_task=task.task_name(self.root))
        with patch.object(collector,'demo_health'):r=collector.publish_status(self.root)
        html=(self.root/h.REPORT/'index.html').read_text(encoding='utf-8')
        self.assertEqual(r['operations']['scheduler_kind'],'WINDOWS_TASK_SCHEDULER')
        self.assertIn('Codex is not required',html);self.assertNotIn('Keep the PC awake and Codex running',html)

    def test_shell_values_are_environment_data(self):
        with patch.object(task.subprocess,'run',return_value=Mock(returncode=0,stdout='ok')) as run:
            task.powershell('fixed script',name="name'; dangerous")
        self.assertNotIn('dangerous',str(run.call_args.args[0]))
        self.assertEqual(run.call_args.kwargs['env']['P2_TASK_NAME'],"name'; dangerous")


if __name__=='__main__':main()
