"""Private FastAPI application. No real broker adapter or order endpoint exists."""
import asyncio
from concurrent.futures import ThreadPoolExecutor
from contextvars import copy_context
import os
os.environ.setdefault('DJANGO_SETTINGS_MODULE','config.settings')
import django
from django.apps import apps
if not apps.ready:django.setup()
import json
import logging
from time import monotonic
from uuid import UUID
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from starlette.concurrency import run_in_threadpool
from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import DatabaseError, close_old_connections, connections
from .security import verify, Rejected

app=FastAPI(docs_url=None,redoc_url=None,openapi_url=None,redirect_slashes=False)
logger = logging.getLogger(__name__)

# Django keeps a connection per thread. The general HTTP pool retires idle
# threads, so their connections can outlive them until cyclic GC. Keep a
# stable set for database work only, capped at 24 sessions across the three
# production processes. Long polling waits outside this pool.
DATABASE_WORKERS = 8
_database_threads = ThreadPoolExecutor(max_workers=DATABASE_WORKERS, thread_name_prefix='gateway-db')


def private_app():
    """Uvicorn factory for the dedicated gateway, never the Django web process."""
    configure_private_server()
    return app


def remaining_poll_wait(started):
    # Only the empty-queue notification hint can wait. Leave time for the
    # response on the worker's two-second socket even after a slow DB call.
    return max(0.0, min(0.55, 1.25 - (monotonic() - started)))


@app.middleware('http')
async def private_response_headers(request,call_next):
    response=await call_next(request)
    response.headers['Cache-Control']='no-store'
    response.headers['X-Content-Type-Options']='nosniff'
    return response


def database_call(fn,*args):
    # Each worker thread owns its DB connection; no ORM operations in the async loop.
    close_old_connections()
    try:
        return fn(*args)
    except DatabaseError:
        connections.close_all()
        raise
    finally:
        close_old_connections()


async def run_database_call(fn, *args):
    return await asyncio.get_running_loop().run_in_executor(
        _database_threads, copy_context().run, database_call, fn, *args)


def configure_private_server():
    """Called only on startup of a dedicated gateway process, before request threads exist."""
    config = connections.settings['default']
    options = dict(config['OPTIONS'])
    # Age checks only run when a thread takes work. Have PostgreSQL reclaim
    # inactive gateway sessions independently, including after thread exit.
    options.update(application_name='tradehum_gateway', options='-c idle_session_timeout=60000')
    config.update(CONN_MAX_AGE=30, CONN_HEALTH_CHECKS=True, OPTIONS=options)


def commands(account_id,worker_id,body):
    from operations.models import ExecutionCommand
    return {'simulated_only':True,'commands':[{'id':str(c.id),'state':c.state,'action':c.batch.action,'code':c.result_code}
        for c in ExecutionCommand.objects.filter(account_id=account_id,batch__simulated=True).select_related('batch')[:100]]}


def simulate(account_id,worker_id,body):
    from trading.models import TradingAccount
    from operations.models import ExecutionCommand
    from operations.services import acquire_lease
    from operations.fake import run_fake, FakeBroker
    try:
        data=json.loads(body)
        if not isinstance(data,dict) or set(data)!={'command_id','mode'} or data['mode'] not in ('ok','reject','lost_ack','late_fill','crash'):raise ValueError
        command=ExecutionCommand.objects.get(pk=UUID(data['command_id']),account_id=account_id,batch__simulated=True)
    except (ValueError,TypeError,KeyError,ExecutionCommand.DoesNotExist):raise Rejected('INVALID_SIMULATION',400) from None
    account=TradingAccount.objects.get(pk=account_id)
    lease=acquire_lease(account,worker_id)
    result=run_fake(command.id,worker_id,lease.epoch,FakeBroker(str(account_id),positions={'fixture':{}},pending={'fixture':{}},mode=data['mode']))
    return {'id':str(result.id),'state':result.state,'code':result.result_code,'simulated':True,'orders_sent':0}


def json_object(body):
    def unique(pairs):
        result={}
        for key,value in pairs:
            if key in result:raise ValueError('Duplicate JSON field')
            result[key]=value
        return result
    try:
        data=json.loads(body,object_pairs_hook=unique)
        if not isinstance(data,dict):raise ValueError
        return data
    except (ValueError,TypeError):raise Rejected('INVALID_JSON_REQUEST',400) from None


def native_grant(account_id,worker_id,body):
    from operations.native_authorization import authorize
    if not settings.NATIVE_GRANTS_ENABLED:raise Rejected('NATIVE_AUTHORIZATION_DISABLED',503)
    data=json_object(body)
    grouped = 'request_digests' in data
    digest_key = 'request_digests' if grouped else 'request_digest'
    if set(data)!={'epoch','operation',digest_key,'account_key','settings_digest','identity','terminal_path'}:
        raise Rejected('INVALID_GRANT_REQUEST',400)
    # Worker and account scope come from authenticated credentials and URL, never
    # from caller-selected JSON fields. No caller-controlled clock is accepted.
    try:
        if grouped:
            from operations.native_authorization import authorize_entry_group
            return authorize_entry_group(account_id,worker_id,**data)
        return authorize(account_id,worker_id,**data)
    except ValidationError as error:
        if data['operation']=='entry' and 'OWNER_ENTRIES_STOPPED' in error.messages:
            raise Rejected('OWNER_ENTRIES_STOPPED',409) from None
        raise


def publish_signal(stream_id,worker_id,body):
    from operations.live_signals import ingest
    if not settings.LIVE_SIGNALS_ENABLED:raise Rejected('LIVE_SIGNALS_DISABLED',503)
    return ingest(stream_id,worker_id,json_object(body))


def claim_signal(account_id,worker_id,body):
    from operations.live_signals import claim
    if not settings.LIVE_SIGNALS_ENABLED:raise Rejected('LIVE_SIGNALS_DISABLED',503)
    data=json_object(body)
    wait = data.pop('wait', False)
    if type(wait) is not bool or set(data)!={'epoch'}:raise Rejected('INVALID_CLAIM_REQUEST',400)
    return claim(account_id,worker_id,**data)


def acknowledge_signal(account_id,worker_id,body):
    from operations.live_signals import acknowledge
    if not settings.LIVE_SIGNALS_ENABLED:raise Rejected('LIVE_SIGNALS_DISABLED',503)
    data=json_object(body)
    if set(data) not in ({'epoch','delivery','token','outcome'},{'epoch','delivery','token','outcome','decision'}):raise Rejected('INVALID_ACK_REQUEST',400)
    return acknowledge(account_id,worker_id,**data)


def runtime_lease(account_id,worker_id,body,*,credential_id=None):
    from operations.runtime_lease import renew
    if not settings.NATIVE_GRANTS_ENABLED or not settings.LIVE_SIGNALS_ENABLED:
        raise Rejected('RUNTIME_DISABLED',503)
    data=json_object(body)
    if set(data)!={'epoch','settings_digest','account_key','identity','terminal_path'}:
        raise Rejected('INVALID_RUNTIME_LEASE',400)
    try:
        return renew(account_id,worker_id,**data,credential_id=credential_id)
    except ValidationError as exc:
        # Only return bounded wait reasons after authentication and binding checks.
        if getattr(exc, 'code', None) in ('BROKER_OBSERVATION_STALE', 'RUNTIME_LEASE_EXPIRED'):
            raise Rejected(exc.code, 409) from None
        raise


async def handle(request,account_id,scope,operation):
    started = monotonic()
    try:
        if not settings.WORKER_GATEWAY_ENABLED:raise Rejected('GATEWAY_DISABLED',503)
        if request.url.hostname not in settings.WORKER_ALLOWED_HOSTS:raise Rejected('HOST_DENIED',400)
        local_http=settings.DEBUG and settings.WORKER_ALLOW_LOOPBACK_HTTP and request.client and request.client.host in ('127.0.0.1','::1')
        if request.url.scheme!='https' and not local_http:raise Rejected('HTTPS_REQUIRED',400)
        names=[k.decode().lower() for k,v in request.scope['headers']]
        for name in ['x-worker-key','x-worker-timestamp','x-worker-nonce','x-worker-signature','content-type','host']:
            if names.count(name)>1:raise Rejected('DUPLICATE_HEADER',400)
        body=bytearray()
        async for chunk in request.stream():
            if len(body)+len(chunk)>65536:raise Rejected('BODY_TOO_LARGE',413)
            body.extend(chunk)
        if request.method=='POST' and request.headers.get('content-type')!='application/json':raise Rejected('JSON_REQUIRED',415)
        if request.method=='GET' and body:raise Rejected('UNEXPECTED_BODY',400)
        raw=request.scope.get('raw_path',b'')
        target=(raw+(b'?'+request.scope['query_string'] if request.scope['query_string'] else b'')).decode('ascii')
        headers=dict(request.headers)
        payload=bytes(body)
        def authenticated_operation():
            # Nonce verification commits before business work. Both use one thread-local connection.
            worker_id=verify(headers,request.method,target,payload,account_id,scope)
            if operation in (runtime_lease,close_lease) or scope=='host.sync':
                return operation(account_id,worker_id,payload,credential_id=headers['x-worker-key'])
            return operation(account_id,worker_id,payload)
        if operation is claim_signal:
            from .signal_wakeup import waiting
            with waiting(account_id) as event:
                result = await run_database_call(authenticated_operation)
                delay = remaining_poll_wait(started)
                if delay and result.get('status') == 'EMPTY' and json_object(payload).get('wait') is True:
                    try:
                        await asyncio.wait_for(event.wait(), timeout=delay)
                    except asyncio.TimeoutError:
                        pass
                    else:
                        result = {'status':'WAKE'}
        else:
            result=await run_database_call(authenticated_operation)
        return JSONResponse(result,headers={'Cache-Control':'no-store','X-Content-Type-Options':'nosniff'})
    except Rejected as exc:return JSONResponse({'error':exc.code},status_code=exc.status,headers={'Cache-Control':'no-store'})
    except ValidationError:return JSONResponse({'error':'COMMAND_NOT_READY'},status_code=409)
    except DatabaseError:return JSONResponse({'error':'STORAGE_UNAVAILABLE'},status_code=503)
    except UnicodeError:return JSONResponse({'error':'INVALID_TARGET'},status_code=400)
    finally:
        elapsed = monotonic() - started
        if elapsed >= 1.5:
            # A client can disconnect before Uvicorn produces its access log.
            # Only report server-defined scope and duration, never signed data.
            logger.warning("Slow gateway request scope=%s duration_ms=%d", scope, round(elapsed * 1000))


def setup_https(request):
    return (settings.WORKER_GATEWAY_ENABLED and request.url.scheme == 'https'
            and request.url.hostname in settings.WORKER_ALLOWED_HOSTS)


@app.get('/setup/windows/')
async def download_windows_setup(request:Request):
    from fastapi.responses import Response
    from operations.worker_release import pairing_installer
    if not setup_https(request):
        return JSONResponse({'error':'PRIVATE_HTTPS_REQUIRED'}, status_code=403)
    try:
        content = await run_in_threadpool(pairing_installer)
    except ValidationError:
        return JSONResponse({'error':'RELEASE_UNAVAILABLE'}, status_code=503)
    return Response(content, media_type='application/zip', headers={
        'Content-Disposition':'attachment; filename="TradeHum-Windows-Setup.zip"'})


@app.post('/v1/setup/approval/')
async def poll_setup(request:Request):
    from operations.remote_hosts import claim_pairing
    if not setup_https(request):
        return JSONResponse({'error':'PRIVATE_HTTPS_REQUIRED'}, status_code=403)
    if request.headers.get('content-type') != 'application/json':
        return JSONResponse({'error':'JSON_REQUIRED'}, status_code=415)
    body = bytearray()
    async for chunk in request.stream():
        if len(body) + len(chunk) > 256:
            return JSONResponse({'error':'BODY_TOO_LARGE'}, status_code=413)
        body.extend(chunk)
    try:
        data = json_object(bytes(body))
        if set(data) != {'device_secret'}:
            raise Rejected('INVALID_DEVICE_REQUEST', 400)
        return await run_database_call(claim_pairing, data['device_secret'])
    except Rejected as error:
        return JSONResponse({'error':error.code}, status_code=error.status)
    except DatabaseError:
        return JSONResponse({'error':'STORAGE_UNAVAILABLE'}, status_code=503)


@app.get('/v1/hosts/{host_id}/installer/{digest}/')
async def worker_installer(host_id:UUID, digest:str, request:Request):
    from operations.remote_hosts import validate_invitation
    from .models import HostConnection
    def authorize(token):
        row = HostConnection.objects.filter(host_id=host_id, host__enabled=True).first()
        validate_invitation(row, token)
    return await _worker_archive(request, digest, authorize)


@app.get('/v1/hosts/{host_id}/update/{digest}/')
async def worker_update(host_id:UUID, digest:str, request:Request):
    from operations.worker_release import authorize_update
    return await _worker_archive(request, digest, lambda token: authorize_update(host_id, token, digest))


async def _worker_archive(request, digest, authorize):
    from starlette.responses import FileResponse
    from operations.worker_release import current_release
    if not settings.WORKER_GATEWAY_ENABLED or request.url.scheme != 'https' or request.url.hostname not in settings.WORKER_ALLOWED_HOSTS:
        return JSONResponse({'error':'PRIVATE_HTTPS_REQUIRED'},status_code=403)
    headers = request.headers.getlist('authorization')
    if len(headers) != 1 or not headers[0].startswith('Bearer '):
        return JSONResponse({'error':'INVITATION_REQUIRED'},status_code=401)
    def authorized_file():
        authorize(headers[0][7:])
        current, path = current_release()
        if digest != current:
            raise Rejected('RELEASE_CHANGED',409)
        return path
    try:
        path = await run_database_call(authorized_file)
    except Rejected as error:
        return JSONResponse({'error':error.code},status_code=error.status)
    except ValidationError:
        return JSONResponse({'error':'RELEASE_UNAVAILABLE'},status_code=503)
    return FileResponse(path, media_type='application/zip', filename='TradeHum-Worker.zip',
                        headers={'Cache-Control':'private, no-store'})


@app.post('/v1/hosts/{host_id}/enroll/')
async def enroll_remote(host_id:UUID, request:Request):
    from operations.remote_hosts import enroll_host
    if not settings.WORKER_GATEWAY_ENABLED or request.url.scheme != 'https' or request.url.hostname not in settings.WORKER_ALLOWED_HOSTS:
        return JSONResponse({'error':'PRIVATE_HTTPS_REQUIRED'},status_code=403)
    if request.headers.get('content-type') != 'application/json':
        return JSONResponse({'error':'JSON_REQUIRED'},status_code=415)
    raw = bytearray()
    async for chunk in request.stream():
        if len(raw) + len(chunk) > 512:
            return JSONResponse({'error':'BODY_TOO_LARGE'},status_code=413)
        raw.extend(chunk)
    try:
        data = json_object(bytes(raw))
        if set(data) != {'token'}:
            raise Rejected('INVALID_INVITATION',400)
        return await run_database_call(enroll_host,host_id,data['token'])
    except Rejected as error:
        return JSONResponse({'error':error.code},status_code=error.status)


@app.post('/v1/hosts/{host_id}/sync/')
async def remote_status(host_id:UUID, request:Request):
    from operations.remote_hosts import sync
    if request.url.scheme != 'https':
        return JSONResponse({'error':'HTTPS_REQUIRED'},status_code=400)
    return await handle(request,host_id,'host.sync',sync)


@app.get('/v1/accounts/{account_id}/commands/')
async def get_commands(account_id:UUID,request:Request):return await handle(request,account_id,'commands.read',commands)


@app.post('/v1/accounts/{account_id}/simulate/')
async def run_simulation(account_id:UUID,request:Request):return await handle(request,account_id,'simulation.execute',simulate)


@app.post('/v1/accounts/{account_id}/native-grant/')
async def request_native_grant(account_id:UUID,request:Request):
    # Authorization for native sends always requires TLS, including loopback.
    if request.url.scheme!='https':return JSONResponse({'error':'HTTPS_REQUIRED'},status_code=400)
    return await handle(request,account_id,'native.authorize',native_grant)


@app.post('/v1/streams/{stream_id}/receipts/')
async def receive_signal(stream_id:int,request:Request):
    if request.url.scheme!='https':return JSONResponse({'error':'HTTPS_REQUIRED'},status_code=400)
    return await handle(request,stream_id,'signals.publish',publish_signal)


@app.post('/v1/accounts/{account_id}/message-claim/')
async def request_signal(account_id:UUID,request:Request):
    if request.url.scheme!='https':return JSONResponse({'error':'HTTPS_REQUIRED'},status_code=400)
    return await handle(request,account_id,'signals.consume',claim_signal)


@app.post('/v1/accounts/{account_id}/message-ack/')
async def confirm_signal(account_id:UUID,request:Request):
    if request.url.scheme!='https':return JSONResponse({'error':'HTTPS_REQUIRED'},status_code=400)
    return await handle(request,account_id,'signals.consume',acknowledge_signal)


@app.post('/v1/accounts/{account_id}/runtime-lease/')
async def renew_runtime(account_id:UUID,request:Request):
    if request.url.scheme!='https':return JSONResponse({'error':'HTTPS_REQUIRED'},status_code=400)
    return await handle(request,account_id,'runtime.lease',runtime_lease)


def close_operation(action,account_id,worker_id,body):
    from operations import close_all
    if not settings.NATIVE_GRANTS_ENABLED:raise Rejected('NATIVE_AUTHORIZATION_DISABLED',503)
    fields={'claim':{'epoch'},'acknowledge':{'epoch','command_id','snapshot'},'grant':{
        'epoch','command_id','effect_id','request_digest','request','account_key','settings_digest','identity','terminal_path'}}
    data=json_object(body)
    if action=='grant' and 'limit_type' in data:fields['grant'].add('limit_type')
    if set(data)!=fields[action]:raise Rejected('INVALID_CLOSE_REQUEST',400)
    return getattr(close_all,action)(account_id,worker_id,**data)


@app.post('/v1/accounts/{account_id}/close-claim/')
async def claim_close(account_id:UUID,request:Request):
    if request.url.scheme!='https':return JSONResponse({'error':'HTTPS_REQUIRED'},status_code=400)
    return await handle(request,account_id,'runtime.lease',lambda *args:close_operation('claim',*args))


def close_lease(account_id,worker_id,body,*,credential_id=None):
    from operations.runtime_lease import renew
    if not settings.NATIVE_GRANTS_ENABLED:raise Rejected('RUNTIME_DISABLED',503)
    data=json_object(body)
    if set(data)!={'epoch','settings_digest','account_key','identity','terminal_path','close_command'}:
        raise Rejected('INVALID_RUNTIME_LEASE',400)
    if not isinstance(data['close_command'],str) or not data['close_command']:
        raise Rejected('INVALID_RUNTIME_LEASE',400)
    return renew(account_id,worker_id,**data,credential_id=credential_id)


@app.post('/v1/accounts/{account_id}/close-lease/')
async def renew_close(account_id:UUID,request:Request):
    if request.url.scheme!='https':return JSONResponse({'error':'HTTPS_REQUIRED'},status_code=400)
    return await handle(request,account_id,'runtime.lease',close_lease)


@app.post('/v1/accounts/{account_id}/close-grant/')
async def grant_close(account_id:UUID,request:Request):
    if request.url.scheme!='https':return JSONResponse({'error':'HTTPS_REQUIRED'},status_code=400)
    return await handle(request,account_id,'native.authorize',lambda *args:close_operation('grant',*args))


@app.post('/v1/accounts/{account_id}/close-ack/')
async def ack_close(account_id:UUID,request:Request):
    if request.url.scheme!='https':return JSONResponse({'error':'HTTPS_REQUIRED'},status_code=400)
    return await handle(request,account_id,'runtime.lease',lambda *args:close_operation('acknowledge',*args))
