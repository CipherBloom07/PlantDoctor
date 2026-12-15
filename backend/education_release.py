"""Operator-only signed educational test pack. Not a publication service."""
import argparse
import base64
import getpass
import hashlib
import json
from pathlib import Path
from uuid import UUID
from cryptography.hazmat.primitives import hashes,serialization
from cryptography.hazmat.primitives.asymmetric import rsa,padding
from .db import connect
from .review import Draft

def snapshot(selections,version):
    if not 1<=version<=2**31-1 or not 1<=len(selections)<=20:
        raise ValueError("Version or selection count invalid")
    entries=[]
    with connect() as conn:
        conn.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
        for rid,revision in selections:
            row=conn.execute("""SELECT r.*, s.role AS reviewer_role,s.active AS reviewer_active
                FROM mw_content_reviews r JOIN mw_staff s ON s.id=r.reviewer_id WHERE r.id=%s""",(rid,)).fetchone()
            if not row or row["status"]!="reviewed" or row["revision"]!=revision or row["reviewer_id"]==row["author_id"] or row["reviewer_role"]!="expert" or not row["reviewer_active"] or not row["review_note"]:
                raise ValueError("Exact independently reviewed active-expert revision required")
            d=Draft(problem_id=row["problem_id"],title=row["title"],body=row["body"],source_url=row["source_url"])
            entries.append({**d.model_dump(mode="json"),"review_id":str(row["id"]),"review_revision":row["revision"]})
    if len({e["problem_id"] for e in entries})!=len(entries):
        raise ValueError("One selected review per problem")
    return {"schema_version":1,"version":version,"language":"en","status":"DEVELOPMENT_EDUCATION_ONLY",
            "treatment_authorized":False,"diagnosis_authorized":False,"entries":sorted(entries,key=lambda e:e["problem_id"])}

def encode_pack(payload,key):
    if not isinstance(key,rsa.RSAPrivateKey) or key.key_size!=3072:
        raise ValueError("RSA 3072-bit key required")
    raw=json.dumps(payload,sort_keys=True,separators=(",",":"),ensure_ascii=False).encode("utf-8")
    if len(raw)>256*1024:raise ValueError("Pack payload exceeds byte limit")
    signature=key.sign(raw,padding.PKCS1v15(),hashes.SHA256())
    return {"algorithm":"RSA3072-SHA256","payload":base64.b64encode(raw).decode(),"signature":base64.b64encode(signature).decode()}

def public_der(key):
    return key.public_key().public_bytes(serialization.Encoding.DER,serialization.PublicFormat.SubjectPublicKeyInfo)

def parse_selection(value):
    rid,rev=value.rsplit(":",1)
    return UUID(rid),int(rev)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--key",type=Path,required=True,help="Encrypted PEM kept outside repository")
    parser.add_argument("--version",type=int,required=True)
    parser.add_argument("--select",type=parse_selection,action="append",required=True,metavar="UUID:REVISION")
    parser.add_argument("--out",type=Path,required=True)
    args=parser.parse_args()
    payload=snapshot(args.select,args.version)
    # Operator must inspect this exact snapshot; staff review alone is not authorization.
    print(json.dumps(payload,ensure_ascii=False,indent=2))
    print("Fictional education test pack only. Check every entry for accuracy, privacy and absence of prescriptions.")
    if input("Type SIGN DEVELOPMENT EDUCATION to authorize this exact snapshot: ")!="SIGN DEVELOPMENT EDUCATION":
        raise SystemExit("NOT_SIGNED")
    password=getpass.getpass("Signing-key passphrase: ").encode()
    if not password:raise ValueError("Encrypted key required")
    key=serialization.load_pem_private_key(args.key.read_bytes(),password=password)
    pack=encode_pack(payload,key)
    with args.out.open("x",encoding="utf-8") as f:
        json.dump(pack,f,separators=(",",":"))
    print("Development pack created. Public-key SHA256:",hashlib.sha256(public_der(key)).hexdigest())
if __name__=="__main__":main()
