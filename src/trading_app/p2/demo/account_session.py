"""Exclusive local lifecycle for an injected account controller.

This is a component, not an activation command. Factories must connect the
approved terminal without logging into or switching a different account.
"""
from contextlib import ExitStack
import hashlib
from pathlib import Path
import threading

from trading_app.p2.demo.account_adapter import AccountBinding
from trading_app.p2.demo.account_controller import AccountController
from trading_app.p2.storage.journal import WriterLock


def terminal_session_lock(workspaces, terminal_path):
    canonical=str(Path(terminal_path).resolve()).casefold()
    key=hashlib.sha256(canonical.encode()).hexdigest()
    directory=Path(workspaces)/'.terminal-locks'
    for path in (directory,*directory.parents):
        if path.is_symlink() or getattr(path,'is_junction',lambda:False)():
            raise ValueError('PRODUCT_WORKSPACE_REDIRECTED')
    return WriterLock(directory/f'{key}.lock')


class AccountSession:
    def __init__(self,binding,workspace_root,factory):
        if not isinstance(binding,AccountBinding) or not callable(factory):
            raise ValueError('PRODUCT_SESSION_CONFIG_INVALID')
        self.binding=binding;self.root=Path(workspace_root);self.factory=factory
        self.controller=None;self.active=False;self.stack=None
        self.delivery_lock=threading.Lock()

    def __enter__(self):
        if self.stack is not None:raise ValueError('PRODUCT_SESSION_ALREADY_ENTERED')
        if not self.root.is_absolute():raise ValueError('PRODUCT_WORKSPACE_INVALID')
        folder=self.root/self.binding.account_id
        for path in (folder,self.root/'.terminal-locks',*folder.parents):
            if path.is_symlink() or getattr(path,'is_junction',lambda:False)():
                raise ValueError('PRODUCT_WORKSPACE_REDIRECTED')
        # Lock before construction/MT5 initialization. Different account UUIDs
        # cannot run concurrently against the same terminal installation.
        stack=ExitStack()
        try:
            stack.enter_context(terminal_session_lock(self.root,self.binding.terminal_path))
            stack.enter_context(WriterLock(folder/'session.lock'))
            controller=self.factory(folder)
            if (not isinstance(controller,AccountController) or controller.broker.product_binding!=self.binding
                or controller.broker.workspace.resolve()!=folder.resolve()):
                raise ValueError('PRODUCT_SESSION_CONTROLLER_MISMATCH')
            self.controller=controller;self.stack=stack;self.active=True
            controller.session_active=lambda:self.active
            controller.broker.authorization_guard=self.native_guard
            controller.broker.management_authorization_guard=self.management_native_guard
            return self
        except BaseException:
            stack.close()
            raise

    def native_guard(self):
        if not self.active:raise ValueError('PRODUCT_SESSION_NOT_ACTIVE')
        self.controller.native_guard()

    def management_native_guard(self):
        if not self.active:raise ValueError('PRODUCT_SESSION_NOT_ACTIVE')
        self.controller.management_native_guard()

    def deliver(self,events,cursors=None,*,fallback_proposal=None):
        if not self.active:raise ValueError('PRODUCT_SESSION_NOT_ACTIVE')
        # persist commits receipts before execution. A repeated receipt after
        # restart cannot recreate an order, including an unknown acknowledgement.
        if not self.delivery_lock.acquire(blocking=False):raise ValueError('PRODUCT_DELIVERY_BUSY')
        try:
            if not self.active:raise ValueError('PRODUCT_SESSION_NOT_ACTIVE')
            if fallback_proposal and len(events) == 1:
                from datetime import timedelta
                from trading_app.p2.signals.fallback import agreed_intent
                event = events[0]
                if (event.kind == "NEW" and event.capture_mode == "LIVE_CAPTURE" and event.published_at
                        and event.reply_to_chat_id in (None, event.chat_id)):
                    intent = agreed_intent(event.text or "", fallback_proposal)
                    if intent:
                        self.controller.reviewed_fallback = (
                            self.controller.journal.revision(event)[1], event.published_at + timedelta(seconds=10), intent)
            self.controller.persist(events,cursors)
        finally:
            self.controller.reviewed_fallback = None
            self.delivery_lock.release()

    def __exit__(self,*args):
        self.active=False
        if self.controller is not None:self.controller.broker.permit=None
        if self.stack is not None:
            self.stack.close();self.stack=None
        # Closing this lifecycle neither closes trades nor clears a saved halt.
