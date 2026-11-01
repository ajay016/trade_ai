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
        worker_id=await run_in_threadpool(database_call,verify,dict(request.headers),request.method,target,bytes(body),account_id,scope)
        result=await run_in_threadpool(database_call,operation,account_id,worker_id,bytes(body))
        return JSONResponse(result,headers={'Cache-Control':'no-store','X-Content-Type-Options':'nosniff'})
    except Rejected as exc:return JSONResponse({'error':exc.code},status_code=exc.status,headers={'Cache-Control':'no-store'})
    except ValidationError:return JSONResponse({'error':'COMMAND_NOT_READY'},status_code=409)
    except DatabaseError:return JSONResponse({'error':'STORAGE_UNAVAILABLE'},status_code=503)
    except UnicodeError:return JSONResponse({'error':'INVALID_TARGET'},status_code=400)


@app.get('/v1/accounts/{account_id}/commands/')
async def get_commands(account_id:UUID,request:Request):return await handle(request,account_id,'commands.read',commands)


@app.post('/v1/accounts/{account_id}/simulate/')
async def run_simulation(account_id:UUID,request:Request):return await handle(request,account_id,'simulation.execute',simulate)
