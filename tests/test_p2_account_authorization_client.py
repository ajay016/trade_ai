from dataclasses import asdict
from datetime import datetime,UTC,timedelta
import hashlib
import hmac
import json
import ssl
from pathlib import Path
from unittest import TestCase
from unittest.mock import Mock,patch
from uuid import uuid4
from trading_app.p2.demo.account_adapter import AccountBinding,SendGrant
from trading_app.p2.demo.account_authorization_client import GrantClient


class GrantClientTests(TestCase):
    def setUp(self):
        self.client=GrantClient('https://worker.example.test',str(uuid4()),'a'*64,3)
        self.binding=AccountBinding(str(uuid4()),'b'*64,str(Path('C:/synthetic/terminal64.exe').resolve()))
        self.response=Mock(status=200)
        self.response.read.return_value=json.dumps(asdict(SendGrant(self.binding.account_id,'c'*64,'d'*64,
            'entry','e'*64,(datetime.now(UTC)+timedelta(seconds=3)).isoformat()))).encode()
        self.connection=Mock();self.connection.getresponse.return_value=self.response

    def call(self):
        with patch('trading_app.p2.demo.account_authorization_client.http.client.HTTPSConnection',return_value=self.connection) as factory:
            result=self.client(self.binding,'c'*64,'d'*64,'entry',{'allocation':1})
            self.assertEqual(factory.call_args.args,('worker.example.test',443))
            self.assertEqual(factory.call_args.kwargs['timeout'],2)
            context=factory.call_args.kwargs['context']
            self.assertTrue(context.check_hostname)
            self.assertEqual(context.verify_mode,ssl.CERT_REQUIRED)
            return result

    def test_explicit_entry_denial_is_distinct_from_gateway_failure(self):
        from trading_app.p2.demo.quote_guard import OwnerEntriesStopped
        self.response.status=409
        self.response.read.return_value=b'{"error":"OWNER_ENTRIES_STOPPED"}'
        with self.assertRaises(OwnerEntriesStopped):self.call()
        self.response.read.return_value=b'{"error":"COMMAND_NOT_READY"}'
        with self.assertRaisesRegex(ValueError,'PRODUCT_GRANT_UNAVAILABLE'):self.call()

    def test_only_exact_runtime_refusals_identify_mt5_and_expiry(self):
        from trading_app.p2.demo.account_authorization_client import LeaseUnavailable
        self.response.status = 409
        with patch('trading_app.p2.demo.account_authorization_client.connect_gateway',return_value=self.connection):
            for code, error in [('BROKER_OBSERVATION_STALE','PRODUCT_OBSERVATION_UNAVAILABLE'),
                                ('RUNTIME_LEASE_EXPIRED','PRODUCT_LEASE_EXPIRED')]:
                self.response.read.return_value = json.dumps({'error':code}).encode()
                with self.assertRaisesRegex(LeaseUnavailable, error):
                    self.client.post('/fixture/runtime-lease/', {'epoch':3})
                with self.assertRaisesRegex(ValueError, 'PRODUCT_GRANT_UNAVAILABLE'):
                    self.client.post('/fixture/native-grant/', {'epoch':3})
            self.response.read.return_value = b'{"error":"OTHER","error":"RUNTIME_LEASE_EXPIRED"}'
            with self.assertRaisesRegex(ValueError, 'PRODUCT_GRANT_UNAVAILABLE'):
                self.client.post('/fixture/runtime-lease/', {'epoch':3})

    def test_exact_signed_request_no_secret_or_clock_in_payload(self):
        self.assertIsInstance(self.call(),SendGrant)
        args=self.connection.request.call_args
        self.assertEqual(args.args,('POST',f'/v1/accounts/{self.binding.account_id}/native-grant/'))
        body=args.kwargs['body'];headers=args.kwargs['headers']
        canonical='\n'.join(['signaldesk-worker-v1',self.client.key_id,'POST',args.args[1],
            headers['X-Worker-Timestamp'],headers['X-Worker-Nonce'],hashlib.sha256(body).hexdigest()]).encode()
        self.assertEqual(headers['X-Worker-Signature'],hmac.new(self.client.secret.encode(),canonical,hashlib.sha256).hexdigest())
        self.assertEqual(json.loads(body)['epoch'],3)
        self.assertNotIn(self.client.secret,repr(self.client))
        self.assertNotIn('worker',json.loads(body));self.assertNotIn('at',json.loads(body))
        self.connection.close.assert_called_once()

    def test_local_gateway_dials_ipv4_but_verifies_configured_hostname(self):
        client=GrantClient('https://localhost:8443',self.client.key_id,self.client.secret,3)
        dial=self.connection._create_connection
        with patch('trading_app.p2.demo.account_authorization_client.http.client.HTTPSConnection',return_value=self.connection) as factory:
            client.post('/example',{})
            self.connection._create_connection(('localhost',8443),2)
        dial.assert_called_once_with(('127.0.0.1',8443),2)
        self.assertEqual(factory.call_args.args,('localhost',8443))
        self.assertTrue(factory.call_args.kwargs['context'].check_hostname)

    def test_handshake_rollover_reloads_changed_loopback_trust_before_post(self):
        module = 'trading_app.p2.gateway_connection.'
        for origin, replacement, recovered in (('localhost','changed',True),
                ('localhost','initial',False), ('worker.example.test','changed',False)):
            with self.subTest(origin=origin,replacement=replacement):
                first, second = Mock(), Mock()
                first.connect.side_effect = ssl.SSLCertVerificationError('issuer changed')
                second.getresponse.return_value = self.response
                client = GrantClient('https://'+origin,self.client.key_id,self.client.secret,3)
                with patch.dict('os.environ',{'PRODUCT_WORKER_CA_FILE':'private.pem'}), patch(
                        module+'Path.read_text',side_effect=['initial',replacement]), patch(
                        module+'ssl.create_default_context'), patch(
                        module+'http.client.HTTPSConnection',side_effect=[first,second]):
                    if recovered:
                        client.post('/example',{})
                        second.request.assert_called_once()
                    else:
                        with self.assertRaisesRegex(ValueError,'PRODUCT_GRANT_UNAVAILABLE'):
                            client.post('/example',{})
                        second.request.assert_not_called()
                    first.close.assert_called_once()
                    first.request.assert_not_called()

    def test_refuses_http_userinfo_query_and_invalid_keys(self):
        for origin in ('http://localhost','https://user:pass@host','https://host/?key=secret','https://host/extra','https://host/#x'):
            with self.subTest(origin=origin),self.assertRaises(ValueError):GrantClient(origin,self.client.key_id,self.client.secret,3)
        with self.assertRaises(ValueError):GrantClient(self.client.origin,self.client.key_id,'short',3)

    def test_failure_redirect_oversize_and_bad_schema_are_not_retried(self):
        for status,body in ((302,b'{}'),(503,b'{}'),(200,b'x'*4097),(200,b'{"extra":"field"}'),
                            (200,b'{"account_id":"x","account_id":"y"}'),(200,b'[]')):
            with self.subTest(status=status):
                self.connection.reset_mock();self.response.status=status;self.response.read.return_value=body
                with self.assertRaisesRegex(ValueError,'PRODUCT_GRANT_UNAVAILABLE'):self.call()
                self.assertEqual(self.connection.request.call_count,1)
                self.connection.close.assert_called_once()

    def test_connection_failure_is_sanitized_and_closed(self):
        self.connection.request.side_effect=TimeoutError('secret-endpoint-detail')
        with self.assertRaisesRegex(ValueError,'^PRODUCT_GRANT_UNAVAILABLE$'):self.call()
        self.assertEqual(self.connection.request.call_count,1)
        self.connection.close.assert_called_once()

    def test_invalid_private_ca_fails_before_network_without_default_fallback(self):
        with patch.dict('os.environ',{'PRODUCT_WORKER_CA_FILE':'missing-private-ca.pem'}),patch(
                'trading_app.p2.demo.account_authorization_client.http.client.HTTPSConnection') as factory:
            with self.assertRaisesRegex(ValueError,'^PRODUCT_TLS_CA_UNAVAILABLE$'):self.call()
            factory.assert_not_called()
