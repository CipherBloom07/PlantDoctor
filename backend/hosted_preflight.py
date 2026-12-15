"""Read-only hosted database preflight; never logs a connection URL."""
import argparse
import os
from .db import connect_api

TABLES=("mw_accounts","mw_records","mw_changes","mw_receipts","mw_staff","mw_content_reviews","mw_review_audit")
def main():
    p=argparse.ArgumentParser(description=__doc__);p.parse_args()
    os.environ["MUNDAWISE_REQUIRE_RESTRICTED_DB"]="YES"
    os.environ["MUNDAWISE_HOSTED"]="YES"
    try:
        for scope in ("farm","staff"):
            with connect_api(scope) as conn:
                rows=conn.execute("""SELECT relname,relrowsecurity FROM pg_class c
                    JOIN pg_namespace n ON n.oid=c.relnamespace
                    WHERE n.nspname='public' AND relname=ANY(%s)""",(list(TABLES),)).fetchall()
                if len(rows)!=len(TABLES) or not all(r["relrowsecurity"] for r in rows):raise RuntimeError("RLS not enabled on all tables")
                if scope=="farm":
                    if conn.execute("SELECT count(*) AS n FROM mw_records").fetchone()["n"]!=0:raise RuntimeError("Missing context exposes farm records")
                else:
                    if conn.execute("SELECT has_table_privilege(current_user,'public.mw_records','SELECT') AS allowed").fetchone()["allowed"]:raise RuntimeError("Staff can read farm data")
                for role in ("anon","authenticated","service_role"):
                    exists=conn.execute("SELECT EXISTS(SELECT 1 FROM pg_roles WHERE rolname=%s) AS ok",(role,)).fetchone()["ok"]
                    if not exists:continue
                    for table in TABLES:
                        # Includes inherited/table/column-level grants, not only direct ACLs.
                        result=conn.execute("""SELECT has_table_privilege(%s,%s,'SELECT,INSERT,UPDATE,DELETE,TRUNCATE,REFERENCES,TRIGGER') OR
                            has_any_column_privilege(%s,%s,'SELECT,INSERT,UPDATE,REFERENCES') AS exposed""",(role,"public."+table,role,"public."+table)).fetchone()
                        if result["exposed"]:raise RuntimeError("Provider API role retains privileges")
                print(scope.upper()+"_RUNTIME_PREFLIGHT: PASS")
    except Exception:
        raise SystemExit("HOSTED_PREFLIGHT_FAILED: inspect configuration, role grants, RLS and TLS locally; do not paste credentials") from None
    print("HOSTED_DATABASE_PREFLIGHT: PASS")
if __name__=="__main__":main()
