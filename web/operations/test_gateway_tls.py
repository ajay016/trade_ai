from pathlib import Path
from tempfile import TemporaryDirectory
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from datetime import datetime, timedelta, timezone
from unittest.mock import patch
import socket
import sys
from urllib.parse import urlsplit
import ssl
import threading
import time
import http.client
from http.server import HTTPServer,BaseHTTPRequestHandler
from django.test import SimpleTestCase,override_settings
from django.core.exceptions import ValidationError
from cryptography.hazmat.primitives import serialization
from cryptography import x509
from . import gateway_tls
from .gateway_tls import initialize,status


@override_settings(WORKER_ENCRYPTION_KEY='MDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDA=')
class GatewayTLSTests(SimpleTestCase):
    def test_lan_certificate_renews_with_same_strict_client_trust(self):
        from ipaddress import IPv4Address
        from .management.commands import main_worker_gateway as lan
        address = IPv4Address('192.168.1.100')
        now = datetime.now(timezone.utc)
        with TemporaryDirectory() as tmp, patch.object(lan,'datetime') as clock:
            folder = Path(tmp)
            clock.now.return_value = now
            first = lan.certificate(folder,address=address,initialize=True)
            anchor = (folder/'ca.pem').read_bytes()
            clock.now.return_value = now + timedelta(days=85)
            self.assertNotEqual(lan.certificate(folder,address=address),first)
            self.assertEqual((folder/'ca.pem').read_bytes(),anchor)
            ca = x509.load_pem_x509_certificate(anchor)
            leaf = x509.load_pem_x509_certificate((folder/'server.pem').read_bytes())
            leaf.verify_directly_issued_by(ca)
            self.assertEqual(leaf.extensions.get_extension_for_class(x509.AuthorityKeyIdentifier).value.key_identifier,
                             ca.extensions.get_extension_for_class(x509.SubjectKeyIdentifier).value.digest)

    def test_normal_serve_command_uses_renewing_listener(self):
        with patch('worker_gateway.api.configure_private_server'), patch.object(gateway_tls, 'renewing_server') as listener:
            from django.core.management import call_command
            from worker_gateway.api import app
            call_command('product_gateway_tls', 'serve')
        listener.assert_called_once_with(app, gateway_tls.directory())
        listener.return_value.run.assert_called_once_with()

    def clock(self, stamp):
        clock = patch.object(gateway_tls, 'datetime')
        mock = clock.start()
        self.addCleanup(clock.stop)
        mock.now.return_value = stamp
        return mock

    def test_legacy_expiry_and_repeated_concurrent_renewal(self):
        today = datetime.now(timezone.utc)
        clock = self.clock(today - timedelta(days=100))
        with TemporaryDirectory() as tmp:
            folder = Path(tmp)/'tls'
            initialize(folder)
            original_key = (folder/'server-key.pem').read_bytes()
            clock.now.return_value = today
            self.assertTrue(status(folder, allow_expired=True)['expired'])
            with self.assertRaises(ValidationError):
                status(folder)
            with ThreadPoolExecutor(max_workers=3) as pool:
                serials = list(pool.map(gateway_tls.ensure_current, [folder]*3))
            self.assertEqual(len(set(serials)), 1)
            self.assertFalse(status(folder)['expired'])
            for days in (22, 23, 46, 69, 92):
                clock.now.return_value = today + timedelta(days=days)
                serial = gateway_tls.ensure_current(folder)
                if days == 22:
                    self.assertEqual(serial, serials[0])
                else:
                    self.assertNotEqual(serial, serials[-1])
                serials.append(serial)
                self.assertEqual(len(x509.load_pem_x509_certificates((folder/'ca.pem').read_bytes())), 2)
            self.assertEqual(original_key, (folder/'server-key.pem').read_bytes())
            self.assertFalse((folder/'ca-key.pem').exists())

    def test_interrupted_publication_can_resume_but_corrupt_identity_cannot(self):
        now = datetime.now(timezone.utc)
        clock = self.clock(now - timedelta(days=24))
        with TemporaryDirectory() as tmp:
            folder = Path(tmp)/'tls'
            initialize(folder)
            original = (folder/'server.pem').read_bytes()
            clock.now.return_value = now
            replace = gateway_tls._replace
            def interrupt(path, data):
                if path.name == 'server.pem':
                    raise PermissionError('interrupted')
                replace(path, data)
            with patch.object(gateway_tls, '_replace', side_effect=interrupt), self.assertRaises(ValidationError):
                gateway_tls.ensure_current(folder)
            self.assertEqual((folder/'server.pem').read_bytes(), original)
            self.assertFalse(status(folder)['expired'])
            gateway_tls.ensure_current(folder)
            self.assertNotEqual((folder/'server.pem').read_bytes(), original)
            bundle = (folder/'ca.pem').read_bytes()
            with override_settings(WORKER_ENCRYPTION_KEY='wrong'), self.assertRaises(ValidationError):
                gateway_tls.ensure_current(folder)
            self.assertEqual(bundle, (folder/'ca.pem').read_bytes())

    def test_running_https_gateway_renews_without_dropping_connection(self):
        with patch.object(sys, 'path', [str(Path(__file__).resolve().parents[2]/'src'), *sys.path]):
            from trading_app.p2.gateway_connection import connect_gateway
        today = datetime.now(timezone.utc)
        clock = self.clock(today - timedelta(days=24))
        async def app(scope, receive, send):
            await send({'type':'http.response.start','status':200,'headers':[]})
            await send({'type':'http.response.body','body':b'ready'})
        with TemporaryDirectory() as tmp:
            folder = Path(tmp)/'tls'
            initialize(folder)
            cert = x509.load_pem_x509_certificate((folder/'server.pem').read_bytes())
            server = gateway_tls.renewing_server(app, folder, port=0)
            server.config.lifespan = 'off'
            server.config.timeout_notify = 1
            with socket.socket() as listener:
                listener.bind(('127.0.0.1', 0))
                port = listener.getsockname()[1]
                thread = threading.Thread(target=server.run, kwargs={'sockets':[listener]}, daemon=True)
                thread.start()
                try:
                    until = time.monotonic() + 10
                    while not server.started and time.monotonic() < until:
                        time.sleep(0.02)
                    self.assertTrue(server.started)
                    context = ssl.create_default_context(cafile=str(folder/'ca.pem'))
                    existing = http.client.HTTPSConnection('localhost', port, context=context, timeout=3)
                    with closing(existing):
                        existing.connect()
                        sock = existing.sock
                        self.assertEqual(x509.load_der_x509_certificate(sock.getpeercert(True)).serial_number, cert.serial_number)
                        clock.now.return_value = today
                        until = time.monotonic() + 8
                        while time.monotonic() < until:
                            with closing(connect_gateway(urlsplit(f'https://127.0.0.1:{port}'), folder/'ca.pem', timeout=3)) as fresh:
                                served = x509.load_der_x509_certificate(fresh.sock.getpeercert(True))
                            if served.serial_number != cert.serial_number:
                                break
                            time.sleep(0.05)
                        self.assertNotEqual(served.serial_number, cert.serial_number)
                        existing.request('GET', '/')
                        self.assertEqual(existing.getresponse().read(), b'ready')
                        self.assertIs(existing.sock, sock)
                finally:
                    server.should_exit = True
                    thread.join(timeout=10)

    def test_real_tls_requires_explicit_ca_and_hostname(self):
        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                self.send_response(200);self.end_headers();self.wfile.write(b'local-only')
            def log_message(self,*args):pass
        with TemporaryDirectory() as tmp:
            folder=Path(tmp)/'tls';result=initialize(folder)
            self.assertEqual(result['orders_sent'],0)
            self.assertFalse((folder/'ca-key.pem').exists())
            with self.assertRaises(TypeError):serialization.load_pem_private_key((folder/'server-key.pem').read_bytes(),password=None)
            with self.assertRaises(ValidationError):initialize(folder)
            server=HTTPServer(('127.0.0.1',0),Handler)
            context=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
            context.load_cert_chain(str(folder/'server.pem'),str(folder/'server-key.pem'),'MDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDA=')
            server.socket=context.wrap_socket(server.socket,server_side=True)
            thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
            try:
                connection=http.client.HTTPSConnection('localhost',server.server_port,timeout=2)
                try:
                    with self.assertRaises(ssl.SSLCertVerificationError):connection.request('GET','/')
                finally:connection.close()
                trusted=ssl.create_default_context(cafile=result['ca_file'])
                connection=http.client.HTTPSConnection('localhost',server.server_port,timeout=2,context=trusted)
                try:
                    connection.request('GET','/');self.assertEqual(connection.getresponse().read(),b'local-only')
                finally:connection.close()
                import socket
                with socket.create_connection(('127.0.0.1',server.server_port),timeout=2) as raw:
                    with self.assertRaises(ssl.SSLCertVerificationError):trusted.wrap_socket(raw,server_hostname='wrong-host.invalid')
            finally:server.shutdown();server.server_close();thread.join(timeout=3)

    def test_missing_or_wrong_key_has_no_fallback(self):
        with TemporaryDirectory() as tmp:
            folder=Path(tmp)/'tls';initialize(folder)
            with override_settings(WORKER_ENCRYPTION_KEY='wrong'):
                with self.assertRaises(ValidationError):status(folder)
