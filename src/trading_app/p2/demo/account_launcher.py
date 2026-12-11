"""Explicit account-specific launch configuration; never reads owner demo policy."""
from dataclasses import dataclass,fields
from pathlib import Path, PureWindowsPath
from contextlib import ExitStack
from datetime import datetime
import json
import hashlib

from .account_adapter import AccountBinding,AccountSettings,AccountFeatures,AccountNativeBroker,execution_profile
from .account_controller import AccountController
from .account_session import AccountSession
from .account_runtime import RuntimeClient,AccountRuntime,validate_lease
from trading_app.p2.config import validate_providers
from trading_app.p2.storage.journal import Journal,utcnow


@dataclass(frozen=True)
class LaunchConfig:
    binding: AccountBinding
    settings: AccountSettings
    workspace: Path
    providers: dict
    retention_days: int
    expires_at: str
    origin: str
    key_id: str
    source_clock: str
    manifest_digest: str


def load_config(path):
    try:
        def unique(pairs):
            result={}
            for key,value in pairs:
                if key in result:raise ValueError
                result[key]=value
            return result
        path=Path(path)
        if path.stat().st_size>32768:raise ValueError
        value=json.loads(path.read_text(encoding='utf-8'),object_pairs_hook=unique)
        if set(value)!={'version','binding','settings','settings_digest','workspace','providers',
                       'retention_days','expires_at','origin','key_id','source_clock'} or value['version']!=1:raise ValueError
        policy=value['settings']
        # No missing risk values or feature flags can silently receive defaults.
        if set(policy)!={f.name for f in fields(AccountSettings)}:raise ValueError
        if set(policy['features'])!={f.name for f in fields(AccountFeatures)}:raise ValueError
        settings=AccountSettings(**dict(policy,features=AccountFeatures(**policy['features'])))
        if value['settings_digest']!=settings.digest:raise ValueError
        binding=AccountBinding(**value['binding'])
        workspace=Path(value['workspace'])
        if not (workspace.is_absolute() or PureWindowsPath(value['workspace']).is_absolute()):raise ValueError
        providers={int(k):v for k,v in value['providers'].items()}
        if len(providers)!=len(value['providers']):raise ValueError
        validate_providers(providers)
        expiry=datetime.fromisoformat(value['expires_at'])
        if expiry.tzinfo is None:raise ValueError
        if type(value['retention_days']) is not int or not 1<=value['retention_days']<=365:raise ValueError
        if value['source_clock'] not in ('utc','icmarkets-server'):raise ValueError
        if settings.broker_name=='Exness' and value['source_clock']!='utc':raise ValueError
        # Validate connection identifiers without loading any private credential.
        RuntimeClient(value['origin'],value['key_id'],'0'*64,1)
        return LaunchConfig(binding,settings,workspace,providers,value['retention_days'],
                            value['expires_at'],value['origin'],value['key_id'],value['source_clock'],
                            hashlib.sha256(json.dumps(value,sort_keys=True,separators=(',', ':'),allow_nan=False).encode()).hexdigest())
    except (KeyError,ValueError,TypeError,AttributeError,OSError):
        raise ValueError('PRODUCT_LAUNCH_CONFIG_INVALID') from None


def native_source(config):
    from trading_app.config import Settings,AppMode,HistoryOffsetMode
    from .product_source import ProductMT5Source
    values=Settings(mode=AppMode.DEMO,broker_name=execution_profile(config.settings.broker_name),
        broker_server=config.settings.expected_server,broker_symbol=config.settings.broker_symbol,
        allow_real_mt5=True,mt5_terminal_path=Path(config.binding.terminal_path),
        mt5_history_offset_mode=HistoryOffsetMode.ICMARKETS_US_DST if config.source_clock=='icmarkets-server' else HistoryOffsetMode.FIXED)
    return ProductMT5Source(values,source_clock=config.source_clock,environment=config.binding.environment)


def run(config,identity_secret,transport_secret,*,source_factory=native_source,client_factory=RuntimeClient,
        clock=utcnow,max_steps=None,prepare_only=False,reconcile_only=False,close_command=None,identity_proof=None,ledger_secret=None):
    if sum((bool(prepare_only),bool(reconcile_only),bool(close_command)))>1:raise ValueError('PRODUCT_ACTION_INVALID')
    if len(identity_secret)<32:raise ValueError('PRODUCT_IDENTITY_SECRET_REQUIRED')
    if datetime.fromisoformat(config.expires_at)<=clock():raise ValueError('PRODUCT_LAUNCH_EXPIRED')
    client=client_factory(config.origin,config.key_id,transport_secret,1)
    with ExitStack() as resources:
        def factory(folder):
            # AccountSession obtains account AND terminal locks first. The MT5
            # binding initializes only this installation and never calls login.
            source=source_factory(config)
            resources.callback(source.close)
            try:
                source.initialize()
                if source_factory is native_source:
                    # A new portable terminal initially has no quote subscription.
                    # Wait for its first actual tick, without relaxing approved trade freshness.
                    import time
                    source.specification()
                    for retry in range(40):
                        tick=source.module.symbol_info_tick(config.settings.broker_symbol)
                        if tick and getattr(tick,'time_msc',0)>0 and tick.bid>0 and tick.ask>=tick.bid:
                            break
                        time.sleep(.2)
                    else:
                        raise ValueError('PRODUCT_WAITING_FOR_FIRST_BROKER_QUOTE')
                if prepare_only or reconcile_only:
                    from .recovery_inspection import ReadOnlyModule
                    source.module=ReadOnlyModule(source.module)
                elif (folder / 'no-orders.acceptance').is_file():
                    from .recovery_inspection import AcceptanceModule
                    source.module = AcceptanceModule(source.module, folder / 'no-orders.acceptance')
                broker=AccountNativeBroker(source,config.settings,config.binding,config.workspace,
                                           identity_secret,client,clock=clock,**({'identity_proof':identity_proof} if identity_proof is not None else {}),
                                           **({'ledger_secret':ledger_secret} if ledger_secret is not None else {}))
                return AccountController(None,Journal(folder/'messages.jsonl',config.providers),
                    folder/'recorder.json',config.retention_days,broker=broker,settings=config.settings,
                    report_path=folder/'controller.json',proof_path=folder/'proof.json',
                    stop_path=folder/'worker.stop',expires_at=config.expires_at,clock=clock)
            except BaseException:
                # Failed initialization still disconnects before session locks
                # release, preventing a second process from racing the old IPC.
                resources.close()
                raise
        # Resource order keeps terminal exclusion until MT5.shutdown completes.
        session=AccountSession(config.binding,config.workspace,factory)
        session.__enter__()
        try:
            broker=session.controller.broker
            if reconcile_only:
                # Session locks exclude all product writers for this account and
                # terminal. The wrapped module refuses order_send/order_check.
                session.controller.bind_approval()
                from .account_close_all import CloseAllExecutor
                close_check=CloseAllExecutor(broker,None).reconcile_saved()
                if close_check['close_unresolved']:
                    raise ValueError('ACCOUNT_OWNER_CLOSE_UNRESOLVED')
                from .run_control import recover_verified_broker
                checked=recover_verified_broker(broker,config.settings,broker.workspace/'recovery.json',clock)
                # A worker stop marker is preserved. Resume is read-only recovery,
                # not an instruction to start or to replay expired messages.
                return dict(status='ACCOUNT_RECONCILED_START_SEPARATELY',account_id=config.binding.account_id,
                    settings_digest=config.settings.digest,account_key=broker.account_key(),orders_sent=0,
                    open_position_count=checked['open_position_count'],pending_order_count=checked['pending_order_count'],
                    checked_at=checked['checked_at'],**close_check)
            if prepare_only:
                broker.snapshot(require_fresh_quote=False)
                return dict(status='ACCOUNT_PREPARED_NO_ORDERS',account_id=config.binding.account_id,
                            account_key=broker.account_key(),settings_digest=config.settings.digest,orders_sent=0)
            if close_command:
                from uuid import UUID
                from .account_emergency import CloseOnlyRuntime
                close_command=str(UUID(close_command))
                lease=client.close_lease(config.binding,config.settings.digest,broker.account_key(),0,close_command)
                epoch=validate_lease(lease,config.binding.account_id,0,clock())
                client=client_factory(config.origin,config.key_id,transport_secret,epoch)
                if lease.get('credential_rollover'):client=client.with_rollover(lease,config.binding,clock())
                state=CloseOnlyRuntime(session,client,close_command).run(max_steps=max_steps)
                return dict(status='ACCOUNT_CLOSE_ONLY_ENDED',account_id=config.binding.account_id,
                            close_status=state,ordinary_trading_started=False)
            if session.controller.stopping():raise ValueError('PRODUCT_WORKER_STOP_REQUESTED')
            if session.controller.engine.read()['halted']:raise ValueError('PRODUCT_WORKER_RECONCILIATION_REQUIRED')
            lease=client.lease(config.binding,config.settings.digest,broker.account_key(),0)
            if lease.get('status')=='RUNTIME_STOP_REQUESTED':raise ValueError('PRODUCT_WORKER_STOP_REQUESTED')
            epoch=validate_lease(lease,config.binding.account_id,0,clock())
            client=client_factory(config.origin,config.key_id,transport_secret,epoch)
            if lease.get('credential_rollover'):client=client.with_rollover(lease,config.binding,clock())
            broker.authorize_product=client
            AccountRuntime(session,client).run(max_steps=max_steps)
            return dict(status='ACCOUNT_WORKER_ENDED',account_id=config.binding.account_id,broker_flat_claimed=False)
        finally:
            session.active=False
            try:resources.close()
            finally:session.__exit__(None,None,None)
