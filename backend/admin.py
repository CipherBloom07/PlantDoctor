"""Local trusted operator CLI. No public registration or administrator HTTP endpoint."""
import argparse
import hashlib
import secrets
from uuid import UUID,uuid4
from .db import connect,initialize
def create_account(label):
    label=label.strip()
    if not 1<=len(label)<=80:raise ValueError("Account label must have 1-80 characters")
    token="mw_"+secrets.token_urlsafe(32)
    aid=uuid4()
    with connect() as conn:
        conn.execute("INSERT INTO mw_accounts(id,label,token_hash) VALUES (%s,%s,%s)",
            (aid,label,hashlib.sha256(token.encode()).hexdigest()))
    return aid,token
def main():
    p=argparse.ArgumentParser()
    sub=p.add_subparsers(dest="action",required=True)
    sub.add_parser("init")
    create=sub.add_parser("create-account");create.add_argument("--label",required=True)
    revoke=sub.add_parser("revoke-account");revoke.add_argument("--id",required=True,type=UUID)
    args=p.parse_args()
    if args.action=="init":
        initialize();print("DEVELOPMENT_SCHEMA_READY")
    elif args.action=="create-account":
        aid,token=create_account(args.label)
        print("Account ID:",aid)
        print("One-time displayed bearer credential (keep private):",token)
    else:
        with connect() as conn:
            result=conn.execute("UPDATE mw_accounts SET active=false WHERE id=%s",(args.id,))
            if result.rowcount!=1:raise SystemExit("ACCOUNT_NOT_FOUND")
        print("ACCOUNT_REVOKED")
if __name__=="__main__":main()
