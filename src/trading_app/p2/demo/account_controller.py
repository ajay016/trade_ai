"""Product account message coordinator; no startup service or Telegram login.

Reuse the tested interpreter/targeting/recovery path with private account state.
The host must supply verified live receipts; imported history remains backfill.
"""
from pathlib import Path

from trading_app.p2.demo.account_adapter import AccountNativeBroker
from trading_app.p2.demo.controller import DemoController


class AccountController(DemoController):
    def __init__(self,source,journal,status_path,retention_days,*,broker,settings,
                 report_path,proof_path,stop_path,expires_at,**kwargs):
        if not isinstance(broker,AccountNativeBroker) or settings!=broker.product_settings:
            raise ValueError('PRODUCT_CONTROLLER_BINDING_INVALID')
        if kwargs.get('exit_observer') is not None:
            raise ValueError('PRODUCT_CONTROLLER_RESEARCH_NOT_CONNECTED')
        # All mutable controller evidence must stay inside this account's
        # directory; an owner journal/proof/halt must never be adopted here.
        root=broker.workspace.resolve()
        paths=[Path(p) for p in (journal.path,status_path,report_path,proof_path,stop_path)]
        for path in paths:
            if not path.is_absolute() or root not in path.resolve().parents:
                raise ValueError('PRODUCT_CONTROLLER_PATH_SCOPE')
            for parent in (path,*path.parents):
                if parent.is_symlink() or getattr(parent,'is_junction',lambda:False)():
                    raise ValueError('PRODUCT_CONTROLLER_PATH_SCOPE')
        reserved={broker.path.resolve(),broker.engine_path.resolve(),root/'binding.json'}
        if len({p.resolve() for p in paths})!=len(paths) or reserved.intersection(p.resolve() for p in paths):
            raise ValueError('PRODUCT_CONTROLLER_PATH_COLLISION')
        super().__init__(source,journal,status_path,retention_days,broker=broker,settings=settings,
                         report_path=report_path,proof_path=proof_path,stop_path=stop_path,
                         approval_path=None,secret=broker.secret,expires_at=expires_at,**kwargs)

    def bind_approval(self):
        if hasattr(self,'session_active') and not self.session_active():
            raise ValueError('PRODUCT_SESSION_NOT_ACTIVE')
        self.broker.verify_policy()
        self.broker._verify_identity()
        # The short send grant is the approval, not a generated owner-demo file.
        # Read the binding now to reject changed storage before interpreting data.
        self.broker.read()

    def native_guard(self):
        self.guard()
        self.broker._fresh_authorization()

    def management_native_guard(self):
        self.guard(require_entry_proof=False)
        self.broker._fresh_authorization()

    def arm(self, *, require_entry_proof=True):
        # A controller cannot manufacture a 30-second product send permit.
        # Each native allocation obtains its own request-bound service grant.
        self.guard(require_entry_proof=require_entry_proof)
        self.broker.permit=None

    def preview_management(self,request,operation,key,deadline):
        # Details preview is read-only but still requires the same entitlement
        # and request binding. Its permit is discarded before actual execution.
        payload=dict(request=request,operation=operation,key=key,deadline=deadline)
        with self.broker._operation('management',payload):
            return super().preview_management(request,operation,key,deadline)
