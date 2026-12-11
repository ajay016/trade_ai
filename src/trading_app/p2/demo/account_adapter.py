"""Account-bound native broker adapter for future product worker integration.

No service starts this adapter. A trusted product authorization callback must
recheck consent, lease and (for entries) subscription before every native send.
Existing deterministic broker risk/protection checks remain in NativeBroker.
"""
from contextlib import contextmanager
from dataclasses import dataclass,field,asdict
import hashlib
import hmac
import json
from pathlib import Path, PureWindowsPath
import threading
import uuid
from trading_app.p2.demo.engine import Settings,validate_settings
from trading_app.p2.demo.native_broker import NativeBroker,DemoPermit
from trading_app.p2.shadow.inputs import fingerprint,timestamp
from trading_app.p2.storage.journal import atomic_json,WriterLock,utcnow


def execution_profile(broker_name):
    """Keep the registered identity spelling; select only a known API profile."""
    return {'IC Markets':'ICMarkets'}.get(broker_name,broker_name)


@dataclass(frozen=True)
class AccountFeatures:
    """Execution capabilities belong to the approved digest, never to a message."""
    management_enabled: bool = False
    pending_enabled: bool = False
    stop_cap_enabled: bool = False
    replacement_enabled: bool = False
    linked_entries_enabled: bool = False
    max_active_groups: int = 1
    multiple_linked_children: bool = False

    def __post_init__(self):
        if (any(type(v) is not bool for k,v in asdict(self).items() if k!='max_active_groups')
            or type(self.max_active_groups) is not int or self.max_active_groups<1
            or self.linked_entries_enabled and (self.max_active_groups<2 or not self.management_enabled)
            or self.multiple_linked_children and not self.linked_entries_enabled
            or self.replacement_enabled and not self.management_enabled):
            raise ValueError('PRODUCT_FEATURE_POLICY_INVALID')


@dataclass(frozen=True)
class AccountSettings(Settings):
    broker_name: str = 'Exness'
    features: AccountFeatures = field(default_factory=AccountFeatures)

    def __post_init__(self):
        validate_settings(self,execution_profile(self.broker_name),reviewed_product=True)
        if not isinstance(self.features,AccountFeatures):raise ValueError('PRODUCT_FEATURE_POLICY_INVALID')


@dataclass(frozen=True)
class AccountBinding:
    account_id: str
    identity_fingerprint: str
    terminal_path: str
    environment: str = 'demo'

    def __post_init__(self):
        if self.environment not in ('demo', 'live'):
            raise ValueError('PRODUCT_ACCOUNT_MODE_INVALID')
        if str(uuid.UUID(self.account_id))!=self.account_id:
            raise ValueError('PRODUCT_ACCOUNT_ID_INVALID')
        if len(self.identity_fingerprint)!=64 or any(c not in '0123456789abcdef' for c in self.identity_fingerprint):
            raise ValueError('PRODUCT_ACCOUNT_FINGERPRINT_INVALID')
        if not (Path(self.terminal_path).is_absolute() or PureWindowsPath(self.terminal_path).is_absolute()):raise ValueError('PRODUCT_TERMINAL_PATH_INVALID')


@dataclass(frozen=True)
class SendGrant:
    account_id: str
    account_key: str
    settings_digest: str
    operation: str
    request_digest: str
    expires_at: str


def identity_fingerprint(settings,login,secret):
    canonical=json.dumps([settings.broker_name.strip().casefold(),settings.expected_server.strip().casefold(),str(int(login))])
    return hmac.new(secret,canonical.encode(),hashlib.sha256).hexdigest()


class AccountNativeBroker(NativeBroker):
    requires_100_start_balance = False
    def __init__(self,source,settings,binding,workspace_root,identity_secret,authorize,*,clock=utcnow,identity_proof=None,ledger_secret=None):
        if not isinstance(settings,AccountSettings) or not callable(authorize) or len(identity_secret)<32:
            raise ValueError('PRODUCT_ACCOUNT_ADAPTER_CONFIG_INVALID')
        self.identity_proof=identity_proof
        self.product_binding=binding;self.product_settings=settings;self.identity_secret=identity_secret
        self.paired_entries = True
        self.authorize_product=authorize;self.operation_context=threading.local()
        self.protection_preflight_at_send=True
        self.operation_lock=threading.Lock()
        self._scope='product_demo:'+binding.account_id
        self._verify_identity(source)
        root=Path(workspace_root)
        if not root.is_absolute():raise ValueError('PRODUCT_WORKSPACE_INVALID')
        folder=root/binding.account_id
        # Refuse redirected storage rather than sharing another account ledger.
        for path in (folder,*folder.parents):
            if path.is_symlink() or getattr(path,'is_junction',lambda:False)():
                raise ValueError('PRODUCT_WORKSPACE_REDIRECTED')
        folder.mkdir(parents=True,exist_ok=True)
        manifest={'version':1,'account_id':binding.account_id,'identity_fingerprint':binding.identity_fingerprint,
                  'terminal_path':str(Path(binding.terminal_path).resolve()),'settings_digest':settings.digest}
        # Keep existing demo ledgers byte-compatible; real workspaces bind mode explicitly.
        if binding.environment != 'demo':
            manifest['environment'] = binding.environment
        with WriterLock(folder/'binding.lock'):
            path=folder/'binding.json'
            if path.exists():
                if json.loads(path.read_text(encoding='utf-8'))!=manifest:raise ValueError('PRODUCT_WORKSPACE_BINDING_CHANGED')
            else:
                if (folder/'native.json').exists() or (folder/'engine.json').exists():
                    raise ValueError('PRODUCT_UNBOUND_EXISTING_LEDGER')
                atomic_json(path,manifest)
        # Distinct product accounts cannot share an engine/native binding even
        # when a caller accidentally supplies the same broker account credentials.
        # A migrated local installation keeps its account-specific ledger signing key.
        if ledger_secret is not None and (not identity_proof or type(ledger_secret) is not bytes or len(ledger_secret)!=32):
            raise ValueError('PRODUCT_LEDGER_SECRET_INVALID')
        secret=ledger_secret or hmac.new(identity_secret,binding.account_id.encode(),hashlib.sha256).digest()
        super().__init__(source,settings,folder/'native.json',folder/'engine.json',secret,
                         clock=clock,pending_enabled=settings.features.pending_enabled,ledger_scope=self._scope)
        self.workspace=folder
        for name,value in asdict(settings.features).items():setattr(self,name,value)
        # Preserve the owner's bounded multi-child policy explicitly. An absent
        # capacity override retains the original one-child reservation behavior;
        # setting it to None would accidentally mean unlimited capacity.
        if settings.features.multiple_linked_children:
            self.group_capacity_limit=settings.features.max_active_groups
        self.concurrency_guard=self.management_guard=self.stop_cap_guard=self.pending_guard=self.replacement_guard=self.verify_policy
        self.authorization_guard=self._fresh_authorization

    def verify_policy(self):
        # Runtime switches cannot silently outgrow the policy approved by the
        # owner/service. Legacy controllers do not use this product-only policy.
        if (self.settings!=self.product_settings or
            any(getattr(self,k,None)!=v for k,v in asdict(self.product_settings.features).items()) or
            getattr(self,'group_count_unlimited',False) or
            (hasattr(self,'group_capacity_limit') and not self.settings.features.multiple_linked_children) or
            getattr(self,'group_capacity_limit',None)!=(self.settings.features.max_active_groups if self.settings.features.multiple_linked_children else None) or
            getattr(self,'replacement_shadow',False) or hasattr(self,'group_reservation_path')):
            raise ValueError('PRODUCT_FEATURE_POLICY_CHANGED')

    def _verify_identity(self,source=None):
        source=source or self.source
        actual=source.check_identity();settings=self.product_settings
        if actual.trade_mode != (2 if self.product_binding.environment == 'live' else 0):
            raise ValueError('PRODUCT_ACCOUNT_MODE_CHANGED')
        if (source.settings.broker_name!=execution_profile(settings.broker_name) or source.settings.broker_server!=settings.expected_server
            or source.settings.broker_symbol!=settings.broker_symbol):raise ValueError('PRODUCT_BROKER_BINDING_CHANGED')
        expected=Path(self.product_binding.terminal_path).resolve()
        terminal=source.module.terminal_info()
        configured=source.settings.mt5_terminal_path
        if (not configured or Path(configured).resolve()!=expected or terminal is None
            or Path(getattr(terminal,'path','')).resolve()!=expected.parent):
            raise ValueError('PRODUCT_TERMINAL_BINDING_CHANGED')
        observed=identity_fingerprint(settings,actual.login,self.identity_secret)
        if not hmac.compare_digest(observed,self.identity_proof or self.product_binding.identity_fingerprint):
            raise ValueError('PRODUCT_ACCOUNT_IDENTITY_CHANGED')

    def _decode_ledger(self, raw):
        state=super()._decode_ledger(raw)
        if state.get('scope')!=self._scope:raise ValueError('PRODUCT_LEDGER_SCOPE_CHANGED')
        return state

    def snapshot(self, *, require_fresh_quote=True, closed_proofs=None):
        self._verify_identity()
        result=super().snapshot(require_fresh_quote=require_fresh_quote, closed_proofs=closed_proofs)
        self._verify_identity()
        if result['broker']!=execution_profile(self.settings.broker_name):
            raise ValueError('PRODUCT_BROKER_BINDING_CHANGED')
        enabled = getattr(self, 'channel_lot_increases', False) is True
        evidence = {}
        if enabled:
            from .channel_sizing import observe
            try:
                evidence = observe(self)
            except (ValueError, TypeError, AttributeError, ArithmeticError):
                evidence = {'status':'UNAVAILABLE'}
            self._verify_identity()
        return dict(result,broker=self.settings.broker_name,execution_environment=self.product_binding.environment,
                    trades_per_group=getattr(self, 'trades_per_group', 2),
                    lot_overrides=getattr(self, 'lot_overrides', ()), channel_lot_increases=enabled,
                    channel_loss_evidence=evidence)

    def _pair_deadlines(self, prepared):
        from .account_authorization_client import GrantClient
        from .quote_guard import NoSendQuoteMove
        if not isinstance(self.authorize_product, GrantClient):
            return super()._pair_deadlines(prepared)
        requests = [req for req, _, _, _ in prepared]
        try:
            self.operation_context.entry_grants = self.authorize_product.entry_group(
                self.product_binding, self.account_key(), self.settings.digest, requests)
            return super()._pair_deadlines(prepared)
        except ValueError as error:
            if str(error) == 'PRODUCT_GRANT_UNAVAILABLE':
                raise NoSendQuoteMove({'reason':str(error)}) from error
            raise
        finally:
            self.operation_context.entry_grants = None

    def _fresh_authorization(self):
        self.permit=None
        self.verify_policy()
        self._verify_identity()
        context=getattr(self.operation_context,'value',None)
        if context is None:raise ValueError('PRODUCT_OPERATION_CONTEXT_REQUIRED')
        operation,request=context
        grants = getattr(self.operation_context, 'entry_grants', None)
        grant = (grants.get(fingerprint(request)) if grants is not None else
                 self.authorize_product(self.product_binding,self.account_key(),self.settings.digest,operation,request))
        now=self.clock()
        if (not isinstance(grant,SendGrant) or grant.account_id!=self.product_binding.account_id
            or grant.account_key!=self.account_key() or grant.settings_digest!=self.settings.digest
            or grant.operation!=operation or grant.request_digest!=fingerprint(request)
            or not 0<(timestamp(grant.expires_at)-now).total_seconds()<=5):
            raise ValueError('PRODUCT_FRESH_SEND_GRANT_REQUIRED')
        self.permit=DemoPermit(grant.account_key,grant.settings_digest,grant.expires_at,True,True)

    @contextmanager
    def _operation(self,name,request):
        if not self.operation_lock.acquire(blocking=False):
            raise ValueError('PRODUCT_OPERATION_BUSY')
        self.permit=None
        self.operation_context.value=(name,request)
        try:yield
        finally:
            self.operation_context.value=None
            self.permit=None
            self.operation_lock.release()

    def submit(self,request):
        with self._operation('entry',request):return super().submit(request)

    def check_replacement_entry(self,signal):
        # Replacing an entry can retire broker exposure before the new order is built.
        with self._operation('entry',{'replacement_signal':signal['key']}):
            self._fresh_authorization()

    def manage(self,request,operation,key,deadline):
        with self._operation('management',{'request':request,'operation':operation,'key':key,'deadline':deadline}):
            return super().manage(request,operation,key,deadline)

    def cancel(self,request):
        with self._operation('cancel',request):return super().cancel(request)

    def close_for_replacement(self,request,incoming_key):
        with self._operation('replacement_close',{'request':request,'incoming_key':incoming_key}):
            return super().close_for_replacement(request,incoming_key)
