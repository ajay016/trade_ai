from pathlib import Path
from tempfile import TemporaryDirectory
import ssl
import threading
import http.client
from http.server import HTTPServer,BaseHTTPRequestHandler
from django.test import SimpleTestCase,override_settings
from django.core.exceptions import ValidationError
from cryptography.hazmat.primitives import serialization
from .gateway_tls import initialize,status


@override_settings(WORKER_ENCRYPTION_KEY='MDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDA=')
class GatewayTLSTests(SimpleTestCase):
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
