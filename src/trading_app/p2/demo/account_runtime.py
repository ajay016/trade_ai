"""Serial account-worker pump. Transport recovery never replays a broker send."""
import re
import time
from dataclasses import replace
from uuid import UUID

from .account_messages import MessageClient, process_once
from trading_app.p2.storage.journal import status_json


class RuntimeClient(MessageClient):
    def with_rollover(self, lease, binding, now):
        value = lease.get('credential_rollover')
        if value is None:return self
        from trading_app.p2.shadow.inputs import timestamp
        try:
            if (set(value) != {'account_id','previous_key_id','key_id','secret','expires_at'}
                    or value['account_id'] != binding.account_id or value['previous_key_id'] != self.key_id
                    or value['key_id'] == self.key_id or timestamp(value['expires_at']) <= now):
                raise ValueError
            return replace(self,key_id=value['key_id'],secret=value['secret'])
        except (KeyError,TypeError,ValueError):
            raise ValueError('PRODUCT_KEY_ROLLOVER_INVALID') from None

    def close_lease(self,binding,settings_digest,account_key,epoch,command):
        return self.post(f'/v1/accounts/{binding.account_id}/close-lease/',dict(epoch=epoch,
            settings_digest=settings_digest,account_key=account_key,identity=binding.identity_fingerprint,
            terminal_path=binding.terminal_path,close_command=command))

    def close_claim(self,binding):
        return self.post(f'/v1/accounts/{binding.account_id}/close-claim/',{'epoch':self.epoch})

    def close_grant(self,binding,account_key,settings_digest,command_id,effect_id,request_digest,request):
        return self.post(f'/v1/accounts/{binding.account_id}/close-grant/',dict(epoch=self.epoch,
            account_key=account_key,settings_digest=settings_digest,identity=binding.identity_fingerprint,
            terminal_path=binding.terminal_path,command_id=command_id,effect_id=effect_id,request_digest=request_digest,request=request))

    def close_ack(self,binding,command_id,snapshot):
        return self.post(f'/v1/accounts/{binding.account_id}/close-ack/',dict(epoch=self.epoch,
            command_id=command_id,snapshot=snapshot))

    def lease(self, binding, settings_digest, account_key, epoch):
        return self.post(f'/v1/accounts/{binding.account_id}/runtime-lease/', dict(
            epoch=epoch, settings_digest=settings_digest, account_key=account_key,
            identity=binding.identity_fingerprint, terminal_path=binding.terminal_path))


def safe_error(error):
    value=str(error)
    return value if re.fullmatch(r'[A-Z][A-Z0-9_]{1,79}',value) else 'PRODUCT_WORKER_FAILED'


class AccountRuntime:
    """One process/session per terminal; no subprocess respawn or halt clearing.

    Every iteration renews the *same* lease epoch before touching the controller.
    A lost lease requires a new explicit session, not an automatic takeover.
    """
    def __init__(self, session, client, *, sleep=time.sleep):
        if not session.active:raise ValueError('PRODUCT_SESSION_NOT_ACTIVE')
        self.session=session;self.client=client;self.sleep=sleep
        self.status_path=session.controller.broker.workspace/'runtime.json'
        self.failures=0

    def report(self,state,**details):
        status_json(self.status_path,dict(account_id=self.session.binding.account_id,
            state=state,heartbeat_at=self.session.controller.clock().isoformat(),
            epoch=self.client.epoch,**details))

    def step(self):
        controller=self.session.controller
        if controller.stopping() or controller.expired():
            self.report('STOPPED',orders_enabled=False)
            return 'STOPPED'
        lease=self.client.lease(self.session.binding,controller.settings.digest,
                                controller.broker.account_key(),self.client.epoch)
        if lease.get('status')=='RUNTIME_STOP_REQUESTED' and lease.get('account_id')==self.session.binding.account_id:
            self.report('STOPPED',orders_enabled=False)
            return 'STOPPED'
        validate_lease(lease,self.session.binding.account_id,self.client.epoch,controller.clock())
        if lease.get('credential_rollover'):
            self.client=self.client.with_rollover(lease,self.session.binding,controller.clock())
            controller.broker.authorize_product=self.client
        if 'policy_expires_at' in lease:
            from trading_app.p2.shadow.inputs import timestamp
            expiry=timestamp(lease['policy_expires_at'])
            if expiry<=controller.clock():
                raise ValueError('PRODUCT_POLICY_EXPIRED')
            controller.expires_at=expiry.isoformat()
        controller.broker.lot_overrides = lease.get('lot_overrides', [])
        controller.broker.channel_lot_increases = lease.get('channel_lot_increases', False) is True
        job=self.client.close_claim(self.session.binding)
        if job.get('status')!='EMPTY':
            if job.get('status')!='OWNER_CLOSE_ALL':raise ValueError('OWNER_CLOSE_CLAIM_INVALID')
            from .account_close_all import CloseAllExecutor
            if not self.session.delivery_lock.acquire(blocking=False):raise ValueError('PRODUCT_OPERATION_BUSY')
            try:
                snapshot=CloseAllExecutor(controller.broker,self.client).step(job)
                self.client.close_ack(self.session.binding,job['command_id'],snapshot)
                self.report('OWNER_CLOSE_ALL_'+snapshot['status'],close_snapshot=snapshot,orders_enabled=False)
            except (ValueError,OSError) as error:
                self.report('OWNER_CLOSE_ALL_BLOCKED',last_error=safe_error(error),orders_enabled=False)
            finally:self.session.delivery_lock.release()
            return 'OWNER_CLOSE_ALL'
        # The status monitor handles TP1 runner protection and conditional exits
        # even on quiet channels. Its existing per-send grants remain mandatory.
        controller.last_roundtrip=controller.clock().isoformat()
        result=process_once(self.session,self.client)
        controller.status('CONNECTED_IDLE')
        if controller.broker_error and not controller.execution_error and controller.broker_unavailable_since:
            from trading_app.p2.shadow.inputs import timestamp
            if (controller.clock()-timestamp(controller.broker_unavailable_since)).total_seconds()>=30:
                # Release the exact terminal/session locks before the host tries
                # its credential-bound, read-only reconnect. Never resend here.
                raise ValueError('PRODUCT_BROKER_UNAVAILABLE')
        self.report('EXECUTION_PAUSED' if controller.execution_error else 'RUNNING',
                    last_delivery=result['status'],last_error=controller.execution_error,
                    orders_enabled=False,interpretation='READ_CONTROLLER_REPORT_FOR_EXECUTION_READINESS')
        return result['status']

    def run(self,*,max_steps=None):
        if max_steps is not None and (type(max_steps) is not int or max_steps<1):
            raise ValueError('PRODUCT_WORKER_STEPS_INVALID')
        steps=0
        try:
            while max_steps is None or steps<max_steps:
                steps+=1
                outcome=None
                try:
                    outcome=self.step()
                    if outcome=='STOPPED':return
                    self.failures=0
                except (OSError,ValueError) as error:
                    # Only transport unavailability is retryable here. No broker
                    # operation is called while the control plane is unavailable.
                    if str(error)!='PRODUCT_GRANT_UNAVAILABLE':raise
                    self.failures+=1
                    self.report('WAITING_FOR_GATEWAY',orders_enabled=False,last_error=safe_error(error))
                    if self.failures>=5:raise
                # Drain bursts without adding two seconds per channel message;
                # idle polling stays below the gateway's existing rate limit.
                self.sleep(0 if outcome=='PROCESSING_RECORDED' else min(2**max(1,self.failures),15))
        except BaseException as error:
            self.report('STOPPED' if isinstance(error,KeyboardInterrupt) else 'FAILED',
                        orders_enabled=False,last_error=safe_error(error))
            raise
        finally:
            # A bounded run ending is not a claim that the broker is flat.
            self.session.controller.broker.permit=None
        self.report('STOPPED',orders_enabled=False)


def validate_lease(value,account_id,epoch,now):
    from trading_app.p2.shadow.inputs import timestamp
    try:
        if (value['status']!='RUNTIME_LEASE_GRANTED' or value['account_id']!=str(UUID(account_id))
            or type(value['epoch']) is not int or value['epoch']<1
            or epoch and value['epoch']!=epoch
            or not 0<(timestamp(value['expires_at'])-now).total_seconds()<=30):raise ValueError
    except (KeyError,TypeError,ValueError):raise ValueError('PRODUCT_RUNTIME_LEASE_INVALID') from None
    return value['epoch']
