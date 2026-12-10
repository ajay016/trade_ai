"""Closure-only pump: never consumes signals or calls ordinary controller status."""
import time
from uuid import UUID
from .account_close_all import CloseAllExecutor
from .account_runtime import validate_lease,safe_error
from trading_app.p2.storage.journal import status_json


class CloseOnlyRuntime:
    def __init__(self,session,client,command,*,sleep=time.sleep):
        if not session.active:raise ValueError('PRODUCT_SESSION_NOT_ACTIVE')
        self.session=session;self.client=client;self.command=str(UUID(command));self.sleep=sleep
        self.b=session.controller.broker

    def report(self,state,**extra):
        status_json(self.b.workspace/'close_runtime.json',dict(state=state,mode='close_only',
            account_id=self.session.binding.account_id,command_id=self.command,epoch=self.client.epoch,
            heartbeat_at=self.b.clock().isoformat(),entries_enabled=False,**extra))

    def step(self):
        c=self.session.controller;binding=self.session.binding
        if c.expired():return 'STOPPED'
        # The ordinary worker.stop marker/engine halt is deliberately not cleared.
        # This distinct lease only authorizes one owner-requested close command.
        lease=self.client.close_lease(binding,c.settings.digest,self.b.account_key(),self.client.epoch,self.command)
        if lease.get('status')=='RUNTIME_STOP_REQUESTED' and lease.get('account_id')==binding.account_id:return 'STOPPED'
        validate_lease(lease,binding.account_id,self.client.epoch,c.clock())
        if lease.get('credential_rollover'):
            self.client=self.client.with_rollover(lease,binding,c.clock())
            self.b.authorize_product=self.client
        job=self.client.close_claim(binding)
        if job.get('status')=='EMPTY':return 'STOPPED'
        if job.get('status') not in ('OWNER_CLOSE_ALL','OWNER_CLOSE_SCOPED') or job.get('command_id')!=self.command:
            raise ValueError('OWNER_CLOSE_COMMAND_CHANGED')
        if not self.session.delivery_lock.acquire(blocking=False):raise ValueError('PRODUCT_OPERATION_BUSY')
        try:
            snapshot=CloseAllExecutor(self.b,self.client).step(job)
            self.client.close_ack(binding,self.command,snapshot)
            self.report('OWNER_CLOSE_ALL_'+snapshot['status'],snapshot=snapshot)
            return snapshot['status']
        finally:self.session.delivery_lock.release()

    def run(self,*,max_steps=None):
        if max_steps is not None and (type(max_steps) is not int or max_steps<1):raise ValueError('PRODUCT_WORKER_STEPS_INVALID')
        failures=steps=0
        try:
            while max_steps is None or steps<max_steps:
                steps+=1
                try:
                    state=self.step();failures=0
                    if state in ('STOPPED','FLAT','COMPLETE','EXPIRED','BLOCKED'):
                        self.report(state);return state
                except (ValueError,OSError) as error:
                    if str(error) not in ('PRODUCT_GRANT_UNAVAILABLE','OWNER_CLOSE_STALE_QUOTE',
                        'OWNER_CLOSE_QUOTE_OR_FILLING_UNAVAILABLE','OWNER_CLOSE_DEMO_CONNECTION_REQUIRED'):raise
                    failures+=1;self.report('WAITING',last_error=safe_error(error))
                    if failures>=5:raise
                self.sleep(min(2**max(1,failures),15))
        except BaseException as error:
            self.report('FAILED',last_error=safe_error(error));raise
        finally:self.b.permit=None
        self.report('BOUNDED_RUN_ENDED');return 'BOUNDED_RUN_ENDED'
