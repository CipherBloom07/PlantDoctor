"""Trusted local staff provisioning; never run in an untrusted environment."""
import argparse,hashlib,secrets
from uuid import uuid4,UUID
from .db import connect
def create_staff(label,role):
    label=label.strip()
    if not 1<=len(label)<=80 or role not in {"admin","expert"}:raise ValueError("Invalid staff identity")
    sid=uuid4();token="mws_"+secrets.token_urlsafe(32)
    with connect() as conn:
        conn.execute("INSERT INTO mw_staff(id,label,role,token_hash) VALUES (%s,%s,%s,%s)",(sid,label,role,hashlib.sha256(token.encode()).hexdigest()))
    return sid,token
def main():
    p=argparse.ArgumentParser()
    sub=p.add_subparsers(dest="action",required=True)
    c=sub.add_parser("create");c.add_argument("--label",required=True);c.add_argument("--role",choices=["admin","expert"],required=True)
    r=sub.add_parser("revoke");r.add_argument("--id",type=UUID,required=True)
    a=p.parse_args()
    if a.action=="create":
        sid,token=create_staff(a.label,a.role);print("Staff ID:",sid);print("One-time credential (keep private):",token)
    else:
        with connect() as conn:
            if conn.execute("UPDATE mw_staff SET active=false WHERE id=%s",(a.id,)).rowcount!=1:raise SystemExit("STAFF_NOT_FOUND")
        print("STAFF_REVOKED")
if __name__=="__main__":main()
