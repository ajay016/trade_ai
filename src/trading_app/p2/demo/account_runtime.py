"""Serial account-worker pump. Transport recovery never replays a broker send."""
import re
import time
from dataclasses import replace
from uuid import UUID

from .account_messages import MessageClient, process_once
from .account_authorization_client import LeaseUnavailable
from trading_app.p2.storage.journal import status_json


class RuntimeClient(MessageClient):
    def claim(self, account_id):
        target = f'/v1/accounts/{UUID(account_id)}/message-claim/'
        result = self.post(target, {'epoch':self.epoch, 'wait':True}, limit=131072)
        if result.get('status') == 'WAKE':
            # A notification carries no delivery or authority. Claim again with
            # a new nonce and the normal route/lease checks.
            return super().claim(account_id)
        return result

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

    def close_grant(self,binding,account_key,settings_digest,command_id,effect_id,request_digest,request,*,limit_type=None):
        return self.post(f'/v1/accounts/{binding.account_id}/close-grant/',dict(epoch=self.epoch,
            account_key=account_key,settings_digest=settings_digest,identity=binding.identity_fingerprint,
            terminal_path=binding.terminal_path,command_id=command_id,effect_id=effect_id,request_digest=request_digest,request=request,
            **({'limit_type':limit_type} if limit_type is not None else {})))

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
    def __init__(self, session, client, *, sleep=time.sleep, monotonic=time.monotonic):
        if not session.active:raise ValueError('PRODUCT_SESSION_NOT_ACTIVE')
        self.session=session;self.client=client;self.sleep=sleep
        self.status_path=session.controller.broker.workspace/'runtime.json'
        self.failures=0
        self.waiting_for_observation = False
        self.monotonic = monotonic
        self.last_maintenance_ms = self.last_sleep_ms = None
        self.last_slow_phase = None

    def measured(self, phase, started):
        # Retain only a stage and duration, never a request or broker response.
        end = self.monotonic()
        elapsed = round(1000 * (end - started))
        if elapsed >= 2000:
            self.last_slow_phase = dict(phase=phase, duration_ms=elapsed,
                                        at=self.session.controller.clock().isoformat())
        return end

    def report(self,state,**details):
        if self.last_slow_phase:
            details['last_slow_phase'] = self.last_slow_phase
        started = self.monotonic()
        status_json(self.status_path,dict(account_id=self.session.binding.account_id,
            state=state,heartbeat_at=self.session.controller.clock().isoformat(),
            epoch=self.client.epoch,**details))
        self.measured('status_write', started)

    def step(self):
        controller=self.session.controller
        if controller.stopping() or controller.expired():
            self.report('STOPPED',orders_enabled=False)
            return 'STOPPED'
        started = self.monotonic()
        account_key = controller.broker.account_key()
        request_at = self.measured('account_check', started)
        try:
            lease=self.client.lease(self.session.binding,controller.settings.digest,
                                    account_key,self.client.epoch)
        except LeaseUnavailable as exc:
            if str(exc) == 'PRODUCT_OBSERVATION_UNAVAILABLE':
                # Retry the same epoch only. The gateway keeps the original
                # expiry and rechecks all conditions. Never claim a message here.
                self.waiting_for_observation = True
                self.report('WAITING_FOR_MT5', orders_enabled=False, last_error=str(exc))
                return 'WAITING_FOR_MT5'
            if self.waiting_for_observation and str(exc) == 'PRODUCT_LEASE_EXPIRED':
                raise LeaseUnavailable('PRODUCT_OBSERVATION_EXPIRED') from None
            raise
        finally:
            self.measured('lease_request', request_at)
        if lease.get('status')=='RUNTIME_STOP_REQUESTED' and lease.get('account_id')==self.session.binding.account_id:
            self.report('STOPPED',orders_enabled=False)
            return 'STOPPED'
        validate_lease(lease,self.session.binding.account_id,self.client.epoch,controller.clock())
        self.waiting_for_observation = False
        if lease.get('credential_rollover'):
            self.client=self.client.with_rollover(lease,self.session.binding,controller.clock())
            controller.broker.authorize_product=self.client
        if 'policy_expires_at' in lease:
            from trading_app.p2.shadow.inputs import timestamp
            expiry=timestamp(lease['policy_expires_at'])
            if expiry<=controller.clock():
                raise ValueError('PRODUCT_POLICY_EXPIRED')
            controller.expires_at=expiry.isoformat()
        controller.broker.trades_per_group = lease.get('trades_per_group', 2)
        controller.broker.lot_overrides = lease.get('lot_overrides', [])
        controller.broker.channel_lot_increases = lease.get('channel_lot_increases', False) is True
        lease_done = self.monotonic()
        job = ({'status':'EMPTY'} if lease.get('close_pending') is False
               else self.client.close_claim(self.session.binding))
        if job.get('status')!='EMPTY':
            if job.get('status') not in ('OWNER_CLOSE_ALL','OWNER_CLOSE_SCOPED'):raise ValueError('OWNER_CLOSE_CLAIM_INVALID')
            from .account_close_all import CloseAllExecutor
            if not self.session.delivery_lock.acquire(blocking=False):raise ValueError('PRODUCT_OPERATION_BUSY')
            try:
                snapshot=CloseAllExecutor(controller.broker,self.client).step(job)
                self.client.close_ack(self.session.binding,job['command_id'],snapshot)
                self.report('OWNER_CLOSE_ALL_'+snapshot['status'],close_snapshot=snapshot,orders_enabled=False)
            except (ValueError,OSError) as error:
                self.report('OWNER_CLOSE_ALL_BLOCKED',last_error=safe_error(error),orders_enabled=False)
            finally:self.session.delivery_lock.release()
            if job.get('status')=='OWNER_CLOSE_ALL':return 'OWNER_CLOSE_ALL'
            # Scoped actions take one bounded step per poll while ordinary
            # signal and protection processing continues on the account.
        # The status monitor handles TP1 runner protection and conditional exits
        # even on quiet channels. Its existing per-send grants remain mandatory.
        controller.last_roundtrip=controller.clock().isoformat()
        controller.poll_timings = dict(lease_ms=round(1000*(lease_done-started)),
            close_check_ms=round(1000*(self.monotonic()-lease_done)),
            previous_maintenance_ms=self.last_maintenance_ms, previous_sleep_ms=self.last_sleep_ms)
        claimed_at = self.measured('close_check', lease_done)
        result=process_once(self.session,self.client)
        maintenance = self.measured('signal_check', claimed_at)
        controller.status('CONNECTED_IDLE')
        self.measured('account_maintenance', maintenance)
        if controller.broker_error and not controller.execution_error and controller.broker_unavailable_since:
            from trading_app.p2.shadow.inputs import timestamp
            if (controller.clock()-timestamp(controller.broker_unavailable_since)).total_seconds()>=30:
                # Release the exact terminal/session locks before the host tries
                # its credential-bound, read-only reconnect. Never resend here.
                raise ValueError('PRODUCT_BROKER_UNAVAILABLE')
        self.report('EXECUTION_PAUSED' if controller.execution_error else 'RUNNING',
                    last_delivery=result['status'],last_error=controller.execution_error,
                    orders_enabled=False,interpretation='READ_CONTROLLER_REPORT_FOR_EXECUTION_READINESS')
        self.last_maintenance_ms = round(1000*(self.monotonic()-maintenance))
        return result['status']

    def run(self,*,max_steps=None):
        if max_steps is not None and (type(max_steps) is not int or max_steps<1):
            raise ValueError('PRODUCT_WORKER_STEPS_INVALID')
        steps=0
        try:
            while max_steps is None or steps<max_steps:
                steps+=1
                outcome=None
                started = self.monotonic()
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
                # Pace the whole idle cycle. Expensive protection checks already
                # consumed the interval. A 0.8s idle cycle stays within the per-scope request budget.
                delay = max(0, 0.8 - (self.monotonic()-started))
                if self.failures:
                    # The previous 2+4+8+15s sleeps used 29 of the 30s lease
                    # before counting any network time. Keep the same five
                    # attempts and require fresh authorization on every retry.
                    delay = min(2**self.failures, 4)
                elif outcome == 'WAITING_FOR_MT5':
                    delay = 1
                elif outcome == 'PROCESSING_RECORDED':
                    delay = 0
                sleep_started = self.monotonic()
                self.sleep(delay)
                self.last_sleep_ms = round(1000*(self.monotonic()-sleep_started))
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
