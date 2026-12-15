"""MundaWise development API, account-scoped transactional sync."""
import hashlib
import json
import re
from typing import Annotated
from fastapi import FastAPI, HTTPException, Depends, Query, Request
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
from fastapi.security import HTTPBearer,HTTPAuthorizationCredentials
from psycopg.types.json import Jsonb
import psycopg
from .contracts import PushRequest
from .db import connect_api

app=FastAPI(title="MundaWise development sync",version="0.1.0",docs_url=None,redoc_url=None,openapi_url=None)
bearer=HTTPBearer(auto_error=False)
MAX_BODY=256*1024

class BodyLimit:
    """Bound request bytes even for chunked bodies, before JSON parsing."""
    def __init__(self,app):self.app=app
    async def __call__(self,scope,receive,send):
        if scope["type"]!="http" or scope["method"] not in {"POST","PUT"}:
            return await self.app(scope,receive,send)
        body=bytearray()
        while True:
            msg=await receive()
            if msg["type"]=="http.disconnect":return
            body.extend(msg.get("body",b""))
            if len(body)>MAX_BODY:
                return await JSONResponse({"detail":"Request too large"},status_code=413)(scope,receive,send)
            if not msg.get("more_body",False):break
        sent=False
        async def bounded_receive():
            nonlocal sent
            if sent:return await receive()
            sent=True
            return {"type":"http.request","body":bytes(body),"more_body":False}
        return await self.app(scope,bounded_receive,send)
app.add_middleware(BodyLimit)
@app.middleware("http")
async def no_cache(request:Request,call_next):
    response=await call_next(request)
    response.headers["Cache-Control"]="no-store"
    response.headers["X-Content-Type-Options"]="nosniff"
    response.headers["Referrer-Policy"]="no-referrer"
    response.headers["X-Frame-Options"]="DENY"
    return response
@app.exception_handler(RequestValidationError)
async def invalid_request(request:Request,exc:RequestValidationError):
    # Default validation responses may echo user-provided notes, tokens or invalid fields.
    return JSONResponse({"detail":"Request validation failed"},status_code=422)
@app.exception_handler(psycopg.Error)
async def db_failure(request:Request,exc:psycopg.Error):
    return JSONResponse({"detail":"Database operation unavailable; retry later"},status_code=503)
@app.exception_handler(RuntimeError)
async def config_failure(request:Request,exc:RuntimeError):
    return JSONResponse({"detail":"Service unavailable"},status_code=503)

def credential(auth:Annotated[HTTPAuthorizationCredentials|None,Depends(bearer)]) -> str:
    if auth is None or auth.scheme.lower()!="bearer" or not re.fullmatch(r"mw_[A-Za-z0-9_-]{43}",auth.credentials):
        raise HTTPException(401,"Invalid account credential",headers={"WWW-Authenticate":"Bearer"})
    return hashlib.sha256(auth.credentials.encode()).hexdigest()

def account(conn,token_hash,lock=False):
    sql="SELECT id,last_cursor FROM mw_accounts WHERE token_hash=%s AND active=true"
    row=conn.execute(sql+(" FOR UPDATE" if lock else ""),(token_hash,)).fetchone()
    if row is None:raise HTTPException(401,"Invalid account credential",headers={"WWW-Authenticate":"Bearer"})
    conn.execute("SELECT set_config('mundawise.owner_id',%s,true)",(str(row["id"]),))
    return row

def request_hash(m):
    return hashlib.sha256(json.dumps(m.model_dump(mode="json"),sort_keys=True,separators=(",",":"),ensure_ascii=False).encode()).hexdigest()

def parent(conn,owner,kind,rid):
    if conn.execute("SELECT 1 FROM mw_records WHERE owner_id=%s AND kind=%s AND id=%s",(owner,kind,rid)).fetchone() is None:
        raise HTTPException(409,{"code":"PARENT_MISSING","parent_kind":kind})

@app.get("/healthz")
def health():
    with connect_api('farm') as conn:conn.execute("SELECT id FROM mw_accounts LIMIT 1")
    with connect_api('staff') as conn:conn.execute("SELECT 1 FROM mw_content_reviews LIMIT 1")
    return {"status":"ok","service":"mundawise-sync","environment":"development"}
@app.get("/v1/account")
def me(token:Annotated[str,Depends(credential)]):
    with connect_api('farm') as conn:
        row=account(conn,token)
        return {"account_id":str(row["id"]),"server_cursor":row["last_cursor"]}
@app.post("/v1/sync/push")
def push(body:PushRequest,token:Annotated[str,Depends(credential)]):
    # Entire batch is atomic. Per-account lock makes cursor assignment commit-ordered.
    with connect_api('farm') as conn:
        owner=account(conn,token,lock=True)
        aid=owner["id"];cursor=owner["last_cursor"];results=[]
        for m in body.changes:
            digest=request_hash(m)
            receipt=conn.execute("SELECT request_hash,response FROM mw_receipts WHERE owner_id=%s AND mutation_id=%s",(aid,m.mutation_id)).fetchone()
            if receipt:
                if receipt["request_hash"]!=digest:raise HTTPException(409,{"code":"MUTATION_ID_REUSED","mutation_id":str(m.mutation_id)})
                results.append(receipt["response"]);continue
            old=conn.execute("SELECT revision,payload FROM mw_records WHERE owner_id=%s AND kind=%s AND id=%s",(aid,m.kind,m.record_id)).fetchone()
            revision=old["revision"] if old else 0
            if m.base_revision!=revision:
                raise HTTPException(409,{"code":"REVISION_CONFLICT","record_id":str(m.record_id),"kind":m.kind,
                    "current_revision":revision,"current_payload":old["payload"] if old else None})
            data=m.payload.model_dump(mode="json")
            if m.kind=="field":
                parent(conn,aid,"farm",data["farm_id"])
                if old and old["payload"]["farm_id"]!=data["farm_id"]:raise HTTPException(409,{"code":"FIELD_PARENT_IMMUTABLE"})
            elif m.kind=="activity":
                parent(conn,aid,"field",data["field_id"])
                if old:raise HTTPException(409,{"code":"ACTIVITY_APPEND_ONLY"})
            revision+=1;cursor+=1
            conn.execute("""INSERT INTO mw_records(owner_id,kind,id,revision,payload)
                VALUES (%s,%s,%s,%s,%s)
                ON CONFLICT(owner_id,kind,id) DO UPDATE SET revision=excluded.revision,payload=excluded.payload,updated_at=now()""",
                (aid,m.kind,m.record_id,revision,Jsonb(data)))
            conn.execute("INSERT INTO mw_changes(owner_id,cursor,kind,record_id,revision,payload) VALUES (%s,%s,%s,%s,%s,%s)",
                (aid,cursor,m.kind,m.record_id,revision,Jsonb(data)))
            result={"mutation_id":str(m.mutation_id),"record_id":str(m.record_id),"kind":m.kind,"revision":revision,"cursor":cursor}
            conn.execute("INSERT INTO mw_receipts(owner_id,mutation_id,request_hash,response) VALUES (%s,%s,%s,%s)",
                (aid,m.mutation_id,digest,Jsonb(result)))
            results.append(result)
        conn.execute("UPDATE mw_accounts SET last_cursor=%s WHERE id=%s",(cursor,aid))
        return {"results":results,"server_cursor":cursor}
@app.get("/v1/sync/pull")
def pull(token:Annotated[str,Depends(credential)],after:Annotated[int,Query(ge=0,le=2**53-1)]=0,limit:Annotated[int,Query(ge=1,le=100)]=50):
    with connect_api('farm') as conn:
        # Same account lock for a consistent page and cursor ceiling.
        owner=account(conn,token,lock=True)
        if after>owner["last_cursor"]:raise HTTPException(409,{"code":"CURSOR_AHEAD"})
        rows=conn.execute("""SELECT cursor,kind,record_id,revision,payload FROM mw_changes
            WHERE owner_id=%s AND cursor>%s ORDER BY cursor LIMIT %s""",(owner["id"],after,limit)).fetchall()
        next_cursor=rows[-1]["cursor"] if rows else after
        return {"changes":rows,"next_cursor":next_cursor,"has_more":next_cursor<owner["last_cursor"],"server_cursor":owner["last_cursor"]}

from .review import router as review_router
app.include_router(review_router)
