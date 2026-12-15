"""Staff-only educational review workflow. No publication or treatment authorization."""
import hashlib
import re
from pathlib import Path
from typing import Annotated,Literal
from uuid import UUID,uuid4
from fastapi import APIRouter,Depends,HTTPException,Query
from fastapi.security import HTTPBearer,HTTPAuthorizationCredentials
from fastapi.responses import FileResponse
from pydantic import BaseModel,ConfigDict,Field,StringConstraints,HttpUrl,field_validator
from psycopg.types.json import Jsonb
from .db import connect_api

router=APIRouter()
security=HTTPBearer(auto_error=False)
PROBLEMS=set(["maize_1","maize_2","maize_3","maize_4","tomato_1","tomato_2","tomato_3","tomato_4","beans_1","beans_2","beans_3","beans_4","potato_1","potato_2","potato_3","potato_4","cabbage_1","cabbage_2","cabbage_3","cabbage_4"])
PORTAL=Path(__file__).with_name("portal")
class Strict(BaseModel):
    model_config=ConfigDict(extra="forbid")
class Draft(Strict):
    problem_id:str
    title:Annotated[str,StringConstraints(strip_whitespace=True,min_length=1,max_length=160)]
    body:Annotated[str,StringConstraints(strip_whitespace=True,min_length=1,max_length=8000)]
    source_url:HttpUrl
    @field_validator("problem_id")
    @classmethod
    def valid_problem(cls,v):
        if v not in PROBLEMS:raise ValueError("Unknown problem")
        return v
    @field_validator("source_url")
    @classmethod
    def secure_source(cls,v):
        if v.scheme!="https" or v.username or v.password:raise ValueError("HTTPS reference required")
        return v
class Edit(Draft):
    expected_revision:Annotated[int,Field(strict=True,ge=1)]
class Submit(Strict):
    expected_revision:Annotated[int,Field(strict=True,ge=1)]
class Decision(Submit):
    decision:Literal["reviewed","returned"]
    note:Annotated[str,StringConstraints(strip_whitespace=True,min_length=1,max_length=2000)]
def credential(auth:Annotated[HTTPAuthorizationCredentials|None,Depends(security)]):
    if auth is None or auth.scheme.lower()!="bearer" or not re.fullmatch(r"mws_[A-Za-z0-9_-]{43}",auth.credentials):
        raise HTTPException(401,"Staff credential required")
    return hashlib.sha256(auth.credentials.encode()).hexdigest()
def staff(conn,token,roles):
    row=conn.execute("SELECT id,label,role FROM mw_staff WHERE token_hash=%s AND active=true",(token,)).fetchone()
    if row is None:raise HTTPException(401,"Invalid staff credential")
    if row["role"] not in roles:raise HTTPException(403,"Role not authorized")
    return row
def fetch_review(conn,rid,revision):
    row=conn.execute("SELECT * FROM mw_content_reviews WHERE id=%s FOR UPDATE",(rid,)).fetchone()
    if row is None:raise HTTPException(404,"Review not found")
    if row["revision"]!=revision:raise HTTPException(409,"Revision conflict; reload")
    return row
def audit(conn,rid,actor,action,revision,detail):
    conn.execute("INSERT INTO mw_review_audit(review_id,actor_id,action,revision,detail) VALUES (%s,%s,%s,%s,%s)",
        (rid,actor,action,revision,Jsonb(detail)))
def result(row):
    return {**row,"publication_authorized":False,"treatment_authorized":False}
@router.get("/portal",include_in_schema=False)
def portal():
    return FileResponse(PORTAL/"index.html",headers={"Content-Security-Policy":"default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; base-uri 'none'; frame-ancestors 'none'; form-action 'none'","X-Content-Type-Options":"nosniff","Referrer-Policy":"no-referrer"})
@router.get("/portal/app.js",include_in_schema=False)
def script():return FileResponse(PORTAL/"app.js",media_type="application/javascript",headers={"X-Content-Type-Options":"nosniff"})
@router.get("/portal/style.css",include_in_schema=False)
def style():return FileResponse(PORTAL/"style.css",media_type="text/css",headers={"X-Content-Type-Options":"nosniff"})
@router.get("/v1/staff/me")
def me(token:Annotated[str,Depends(credential)]):
    with connect_api('staff') as conn:return staff(conn,token,{"admin","expert"})
@router.get("/v1/staff/reviews")
def listing(token:Annotated[str,Depends(credential)],status:Literal["draft","submitted","reviewed","returned"]|None=None,offset:Annotated[int,Query(ge=0,le=100000)]=0):
    with connect_api('staff') as conn:
        s=staff(conn,token,{"admin","expert"})
        if s["role"]=="expert":
            rows=conn.execute("SELECT * FROM mw_content_reviews WHERE status IN ('submitted','reviewed','returned') AND (%s::text IS NULL OR status=%s) ORDER BY updated_at DESC,id LIMIT 50 OFFSET %s",(status,status,offset)).fetchall()
        else:
            rows=conn.execute("SELECT * FROM mw_content_reviews WHERE (%s::text IS NULL OR status=%s) ORDER BY updated_at DESC,id LIMIT 50 OFFSET %s",(status,status,offset)).fetchall()
        return {"items":[result(r) for r in rows],"next_offset":offset+50 if len(rows)==50 else None}
@router.post("/v1/staff/reviews",status_code=201)
def create(body:Draft,token:Annotated[str,Depends(credential)]):
    with connect_api('staff') as conn:
        s=staff(conn,token,{"admin"});rid=uuid4()
        row=conn.execute("INSERT INTO mw_content_reviews(id,problem_id,title,body,source_url,status,revision,author_id) VALUES (%s,%s,%s,%s,%s,'draft',1,%s) RETURNING *",(rid,body.problem_id,body.title,body.body,str(body.source_url),s["id"])).fetchone()
        audit(conn,rid,s["id"],"created",1,body.model_dump(mode="json"))
        return result(row)
@router.put("/v1/staff/reviews/{rid}")
def edit(rid:UUID,body:Edit,token:Annotated[str,Depends(credential)]):
    with connect_api('staff') as conn:
        s=staff(conn,token,{"admin"});old=fetch_review(conn,rid,body.expected_revision)
        if old["status"] not in {"draft","returned"}:raise HTTPException(409,"Only draft or returned content can be edited")
        row=conn.execute("UPDATE mw_content_reviews SET problem_id=%s,title=%s,body=%s,source_url=%s,status='draft',revision=revision+1,author_id=%s,reviewer_id=NULL,review_note=NULL,updated_at=now() WHERE id=%s RETURNING *",(body.problem_id,body.title,body.body,str(body.source_url),s["id"],rid)).fetchone()
        audit(conn,rid,s["id"],"edited",row["revision"],body.model_dump(mode="json"))
        return result(row)
@router.post("/v1/staff/reviews/{rid}/submit")
def submit(rid:UUID,body:Submit,token:Annotated[str,Depends(credential)]):
    with connect_api('staff') as conn:
        s=staff(conn,token,{"admin"});old=fetch_review(conn,rid,body.expected_revision)
        if old["status"]!="draft":raise HTTPException(409,"Draft required")
        row=conn.execute("UPDATE mw_content_reviews SET status='submitted',revision=revision+1,updated_at=now() WHERE id=%s RETURNING *",(rid,)).fetchone()
        audit(conn,rid,s["id"],"submitted",row["revision"],{})
        return result(row)
@router.post("/v1/staff/reviews/{rid}/decision")
def decide(rid:UUID,body:Decision,token:Annotated[str,Depends(credential)]):
    with connect_api('staff') as conn:
        s=staff(conn,token,{"expert"});old=fetch_review(conn,rid,body.expected_revision)
        if old["status"]!="submitted" or s["id"]==old["author_id"]:raise HTTPException(409,"Independent submitted review required")
        row=conn.execute("UPDATE mw_content_reviews SET status=%s,reviewer_id=%s,review_note=%s,revision=revision+1,updated_at=now() WHERE id=%s RETURNING *",(body.decision,s["id"],body.note,rid)).fetchone()
        audit(conn,rid,s["id"],body.decision,row["revision"],{"note":body.note})
        return result(row)
@router.get("/v1/staff/reviews/{rid}/audit")
def history(rid:UUID,token:Annotated[str,Depends(credential)],offset:Annotated[int,Query(ge=0,le=100000)]=0):
    with connect_api('staff') as conn:
        s=staff(conn,token,{"admin","expert"})
        row=conn.execute("SELECT status FROM mw_content_reviews WHERE id=%s",(rid,)).fetchone()
        if not row or (s["role"]=="expert" and row["status"]=="draft"):raise HTTPException(404,"Review not found")
        rows=conn.execute("SELECT id,actor_id,action,revision,detail,occurred_at FROM mw_review_audit WHERE review_id=%s ORDER BY id LIMIT 50 OFFSET %s",(rid,offset)).fetchall()
        return {"items":rows,"next_offset":offset+50 if len(rows)==50 else None}
