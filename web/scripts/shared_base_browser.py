"""Chromium onboarding against the isolated acceptance DB. Never record credentials."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from socketserver import ThreadingMixIn
from threading import Thread
from wsgiref.simple_server import make_server, WSGIRequestHandler, WSGIServer

from django.contrib.staticfiles.handlers import StaticFilesHandler
from django.core.wsgi import get_wsgi_application
from django.test import override_settings
from playwright.sync_api import sync_playwright


class BrowserServer(ThreadingMixIn,WSGIServer):
    daemon_threads=True


class QuietRequests(WSGIRequestHandler):
    def log_message(self,*args):
        pass


@contextmanager
def website():
    # Disposable fixture identities only. Production policy is never modified.
    with override_settings(DEBUG=True,ALLOWED_HOSTS=['127.0.0.1'],REQUIRE_ROOT_MFA=False,REQUIRE_VERIFIED_EMAIL=False):
        server=make_server('127.0.0.1',0,StaticFilesHandler(get_wsgi_application()),server_class=BrowserServer,handler_class=QuietRequests)
        thread=Thread(target=server.serve_forever,daemon=True)
        thread.start()
        try:yield 'http://127.0.0.1:'+str(server.server_port)
        finally:
            server.shutdown();thread.join();server.server_close()


def secret_input(container,label,value):
    try:container.get_by_label(label,exact=True).fill(value)
    except Exception:raise RuntimeError('Could not populate the protected broker input.') from None


def virgin_profile(actor,broker,server,base):
    from django.db import connections
    from pathlib import Path
    from trading.models import TradingAccount
    from operations import provisioning
    try:
        account=TradingAccount.objects.get(owner=actor,broker=broker,server=server)
        prep=account.terminalpreparation
        exe=Path(prep.slot.terminal_path)
        if (exe!=provisioning.account_path(prep.slot.host_id,account.pk) or exe==base
                or prep.template.broker!=provisioning.SHARED_BASE or (exe.parent/'Config'/'accounts.dat').exists()
                or provisioning.digest(exe)!=provisioning.digest(base)):
            raise RuntimeError('Registration inherited a login or prepared an unexpected terminal.')
        return dict(fresh_profile=True,executable_matched_base=True)
    finally:connections.close_all()


def register(url,actor,web_password,item,credentials,base):
    # A separate browser context per role; Django ORM calls stay outside Playwright's event loop.
    def journey():
        with sync_playwright() as pw:
            browser=pw.chromium.launch()
            try:
                page=browser.new_page()
                page.goto(url+'/login/')
                page.get_by_label('Email',exact=True).fill(actor.email)
                page.get_by_label('Password',exact=True).fill(web_password)
                page.get_by_role('button',name='Sign in',exact=True).click()
                page.get_by_role('heading',name='Overview',exact=True).wait_for()
                page.goto(url+'/accounts/')
                page.get_by_role('link',name='Add account',exact=True).click()
                modal=page.get_by_role('dialog',name='Add an MT5 account')
                custom=modal.get_by_text('Enter my server',exact=True)
                if custom.count():custom.click()
                modal.locator('[name=broker]').fill(item['broker'])
                modal.locator('[name=server]').fill(item['server'])
                modal.get_by_label('Account label',exact=True).fill(item['broker'])
                secret_input(modal,'MT5 login',credentials['login'])
                modal.get_by_role('button',name='Register account details').click()
                modal.get_by_role('link',name='Continue to account connection').click()
                secret_input(page,'MT5 login',credentials['login'])
                secret_input(page,'MT5 password',credentials['password'])
                page.get_by_role('button',name='Save protected credentials').click()
                verify=page.get_by_role('button',name='Connect and verify demo account')
                verify.wait_for()
                with ThreadPoolExecutor(max_workers=1) as db:
                    proof=db.submit(virgin_profile,actor,item['broker'],item['server'],base).result()
                with page.expect_response(lambda r:r.request.method=='POST' and '/connection/' in r.url,timeout=140000):
                    verify.click()
                verified=page.get_by_role('heading',name='Demo login verified')
                verified.wait_for(timeout=3000)
                page.goto(url+'/accounts/')
                card=page.locator('.broker-card').filter(has_text=item['broker'])
                button=card.get_by_role('button',name='Activate trading')
                with page.expect_response(lambda r:r.request.method=='POST' and 'automation' in r.url) as activation:
                    button.click()
                response=activation.value
                if response.status!=409 or 'execution is disabled' not in response.json().get('error',''):
                    raise RuntimeError('Execution-disabled host did not reject the activation request.')
                card.get_by_role('link',name='Signal history').click()
                page.get_by_role('heading',name='Signal history').wait_for()
                return proof
            finally:browser.close()
    with ThreadPoolExecutor(max_workers=1) as pool:return pool.submit(journey).result()
