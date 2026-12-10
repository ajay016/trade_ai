"""TLS/HMAC grant client; contains no MT5 import, order send or automatic retry."""
from dataclasses import dataclass,field
import hashlib
import hmac
import http.client
import json
import os
import ssl
import time
from urllib.parse import urlsplit
from uuid import UUID,uuid4
from .account_adapter import SendGrant
from .quote_guard import OwnerEntriesStopped
from trading_app.p2.shadow.inputs import fingerprint


@dataclass(frozen=True)
class GrantClient:
    origin: str
    key_id: str
    secret: str = field(repr=False)
    epoch: int

    def __post_init__(self):
        url=urlsplit(self.origin)
        if (url.scheme!='https' or not url.hostname or url.username or url.password or url.query or url.fragment
            or url.path not in ('','/') or type(self.epoch) is not int or self.epoch<1
            or str(UUID(self.key_id))!=self.key_id or len(self.secret)!=64
            or any(c not in '0123456789abcdef' for c in self.secret)):
            raise ValueError('PRODUCT_GRANT_CLIENT_CONFIG_INVALID')

    def __call__(self,binding,account_key,settings_digest,operation,request):
        target=f'/v1/accounts/{binding.account_id}/native-grant/'
        payload=dict(epoch=self.epoch,operation=operation,request_digest=fingerprint(request),
            account_key=account_key,settings_digest=settings_digest,identity=binding.identity_fingerprint,
            terminal_path=binding.terminal_path)
        data=self.post(target,payload)
        try:
            if not all(isinstance(value,str) for value in data.values()):raise ValueError
            return SendGrant(**data)
        except (ValueError,TypeError):raise ValueError('PRODUCT_GRANT_UNAVAILABLE') from None

    def entry_group(self, binding, account_key, settings_digest, requests):
        digests = [fingerprint(r) for r in requests]
        data = self.post(f'/v1/accounts/{binding.account_id}/native-grant/', dict(
            epoch=self.epoch, operation='entry', request_digests=digests, account_key=account_key,
            settings_digest=settings_digest, identity=binding.identity_fingerprint, terminal_path=binding.terminal_path))
        try:
            grants = [SendGrant(**row) for row in data['grants']]
            if [g.request_digest for g in grants] != digests:
                raise ValueError
            return dict(zip(digests, grants))
        except (KeyError, TypeError, ValueError):
            raise ValueError('PRODUCT_GRANT_UNAVAILABLE') from None

    def post(self,target,payload,*,limit=4096):
        body=json.dumps(payload,sort_keys=True,separators=(',',':')).encode()
        stamp=str(int(time.time()));nonce=uuid4().hex
        canonical='\n'.join(['signaldesk-worker-v1',self.key_id,'POST',target,stamp,nonce,hashlib.sha256(body).hexdigest()]).encode()
        headers={'Content-Type':'application/json','X-Worker-Key':self.key_id,'X-Worker-Timestamp':stamp,
            'X-Worker-Nonce':nonce,'X-Worker-Signature':hmac.new(self.secret.encode(),canonical,hashlib.sha256).hexdigest()}
        url=urlsplit(self.origin)
        # A private node may trust its own CA without changing machine-wide trust.
        # Certificate/hostname checks remain mandatory, including on localhost.
        try:
            context=ssl.create_default_context(cafile=os.environ.get('PRODUCT_WORKER_CA_FILE') or None)
        except (OSError,ValueError):
            raise ValueError('PRODUCT_TLS_CA_UNAVAILABLE') from None
        connection=http.client.HTTPSConnection(url.hostname,url.port or 443,timeout=2,context=context)
        if url.hostname=='localhost':
            # Our local gateway listens on IPv4. Dial it directly while leaving
            # the HTTPS Host header, SNI and certificate validation on localhost.
            dial=connection._create_connection
            connection._create_connection=lambda address,*args,**kwargs: dial(('127.0.0.1',address[1]),*args,**kwargs)
        try:
            connection.request('POST',target,body=body,headers=headers)
            response=connection.getresponse();raw=response.read(limit+1)
            if (response.status==409 and len(raw)<=limit and target.endswith('/native-grant/')
                    and payload.get('operation')=='entry' and json.loads(raw)=={'error':'OWNER_ENTRIES_STOPPED'}):
                raise OwnerEntriesStopped()
            if response.status!=200 or len(raw)>limit:raise ValueError
            def unique(pairs):
                result={}
                for key,value in pairs:
                    if key in result:raise ValueError
                    result[key]=value
                return result
            data=json.loads(raw,object_pairs_hook=unique)
            if not isinstance(data,dict):raise ValueError
            return data
        except OwnerEntriesStopped:
            raise
        except (OSError,ValueError,TypeError,http.client.HTTPException):
            raise ValueError('PRODUCT_GRANT_UNAVAILABLE') from None
        finally:connection.close()
