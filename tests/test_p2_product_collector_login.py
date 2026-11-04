import asyncio
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import Mock,AsyncMock,patch
from trading_app.services.p2_product_collector import main,login_only


class ProductCollectorLoginTests(TestCase):
    def test_login_uses_only_separate_session_and_never_collects(self):
        with TemporaryDirectory() as tmp:
            folder=Path(tmp)/'product'
            source=Mock(login=AsyncMock(),close=AsyncMock())
            with patch('trading_app.services.p2_product_collector.load_recorder_settings'),patch(
                    'trading_app.services.p2_product_collector.local_path',return_value=folder),patch(
                    'trading_app.p2.telegram_gateway.telethon_source.TelethonSource',return_value=source) as factory,patch(
                    'trading_app.services.p2_product_collector.collect') as collect,redirect_stdout(StringIO()) as output:
                self.assertEqual(main(['login']),0)
            self.assertEqual(factory.call_args.args[1],folder/'telegram')
            source.login.assert_awaited_once();source.close.assert_awaited_once();collect.assert_not_called()
            self.assertEqual(output.getvalue().strip(),'PRODUCT_COLLECTOR_LOGIN_READY_NOT_STARTED')
            self.assertFalse((folder/'outbox.json').exists())

    def test_login_failure_still_disconnects(self):
        source=Mock(login=AsyncMock(side_effect=ValueError('LOGIN_FAILED')),close=AsyncMock())
        with self.assertRaises(ValueError):asyncio.run(login_only(source))
        source.close.assert_awaited_once()

    def test_run_requires_routes_and_transport_before_any_connection(self):
        with patch('trading_app.services.p2_product_collector.load_recorder_settings'),redirect_stdout(StringIO()) as output:
            self.assertEqual(main(['run']),1)
        self.assertEqual(output.getvalue().strip(),'PRODUCT_COLLECTOR_ROUTES_OR_TRANSPORT_REQUIRED')
