import os
from pathlib import Path
import psycopg
from psycopg.rows import dict_row

def connect():
    dsn=os.environ.get("MUNDAWISE_DATABASE_URL")
    if not dsn:raise RuntimeError("MUNDAWISE_DATABASE_URL is required")
    return psycopg.connect(dsn,row_factory=dict_row,connect_timeout=5,options="-c statement_timeout=10000 -c lock_timeout=5000")

def initialize():
    with connect() as conn:
        conn.execute((Path(__file__).with_name("schema.sql")).read_text(encoding="utf-8"))

def connect_api(scope):
    if scope not in {"farm","staff"}:raise RuntimeError("Invalid API scope")
    farm=os.environ.get("MUNDAWISE_FARM_DATABASE_URL")
    staff=os.environ.get("MUNDAWISE_STAFF_DATABASE_URL")
    required=os.environ.get("MUNDAWISE_REQUIRE_RESTRICTED_DB")=="YES"
    if not farm and not staff and not required:return connect()
    if not farm or not staff:raise RuntimeError("Both restricted URLs required")
    conn=psycopg.connect(farm if scope=="farm" else staff,row_factory=dict_row,connect_timeout=5,
        options="-c statement_timeout=10000 -c lock_timeout=5000 -c search_path=public")
    try:
        r=conn.execute("""SELECT rolsuper,rolcreaterole,rolcreatedb,rolreplication,rolbypassrls,
        pg_has_role(current_user,'mw_farm_runtime','USAGE') AS farm,
        pg_has_role(current_user,'mw_staff_runtime','USAGE') AS staff,
        EXISTS(SELECT 1 FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace
        WHERE n.nspname='public' AND c.relname IN ('mw_accounts','mw_records','mw_changes','mw_receipts','mw_staff','mw_content_reviews','mw_review_audit')
        AND pg_has_role(current_user,c.relowner,'MEMBER')) AS owns_tables
        FROM pg_roles WHERE rolname=current_user""").fetchone()
        if not r or any(r[k] for k in ("rolsuper","rolcreaterole","rolcreatedb","rolreplication","rolbypassrls","owns_tables")) or not r[scope] or r["staff" if scope=="farm" else "farm"]:
            raise RuntimeError("Unsafe runtime role")
        return conn
    except BaseException:
        conn.close()
        raise

def initialize_restricted():
    with connect() as conn:
        conn.execute(Path(__file__).with_name("restricted_roles.sql").read_text(encoding="utf-8"))
