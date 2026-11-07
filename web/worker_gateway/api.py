"""Private FastAPI application. No real broker adapter or order endpoint exists."""
import os
os.environ.setdefault('DJANGO_SETTINGS_MODULE','config.settings')
import django
from django.apps import apps
if not apps.ready:django.setup()
import json
from uuid import UUID
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from starlette.concurrency import run_in_threadpool
from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import DatabaseError, connections
from .security import verify, Rejected

app=FastAPI(docs_url=None,redoc_url=None,openapi_url=None,redirect_slashes=False)


@app.middleware('http')
async def private_response_headers(request,call_next):
    response=await call_next(request)
    response.headers['Cache-Control']='no-store'
    response.headers['X-Content-Type-Options']='nosniff'
    return response


def database_call(fn,*args):
    # Each worker thread owns its DB connection; no ORM operations in the async loop.
    try:return fn(*args)
    finally:connections.close_all()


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
    if set(data)!={'epoch','operation','request_digest','account_key','settings_digest','identity','terminal_path'}:
        raise Rejected('INVALID_GRANT_REQUEST',400)
    # Worker and account scope come from authenticated credentials and URL, never
    # from caller-selected JSON fields. No caller-controlled clock is accepted.
    return authorize(account_id,worker_id,**data)


def publish_signal(stream_id,worker_id,body):
    from operations.live_signals import ingest
    if not settings.LIVE_SIGNALS_ENABLED:raise Rejected('LIVE_SIGNALS_DISABLED',503)
    return ingest(stream_id,worker_id,json_object(body))


def claim_signal(account_id,worker_id,body):
    from operations.live_signals import claim
    if not settings.LIVE_SIGNALS_ENABLED:raise Rejected('LIVE_SIGNALS_DISABLED',503)
    data=json_object(body)
    if set(data)!={'epoch'}:raise Rejected('INVALID_CLAIM_REQUEST',400)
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
    return renew(account_id,worker_id,**data,credential_id=credential_id)


async def handle(request,account_id,scope,operation):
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
            if operation in (runtime_lease,close_lease):
                return operation(account_id,worker_id,payload,credential_id=headers['x-worker-key'])
            return operation(account_id,worker_id,payload)
        result=await run_in_threadpool(database_call,authenticated_operation)
        return JSONResponse(result,headers={'Cache-Control':'no-store','X-Content-Type-Options':'nosniff'})
    except Rejected as exc:return JSONResponse({'error':exc.code},status_code=exc.status,headers={'Cache-Control':'no-store'})
    except ValidationError:return JSONResponse({'error':'COMMAND_NOT_READY'},status_code=409)
    except DatabaseError:return JSONResponse({'error':'STORAGE_UNAVAILABLE'},status_code=503)
    except UnicodeError:return JSONResponse({'error':'INVALID_TARGET'},status_code=400)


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
