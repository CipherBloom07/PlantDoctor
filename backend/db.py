import os
import tempfile
from psycopg.conninfo import conninfo_to_dict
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
    dsn=farm if scope=="farm" else staff
    hosted=os.environ.get("MUNDAWISE_HOSTED")=="YES"
    if hosted:
        params=hosted_connection_params(dsn)
        ca=os.environ.get("MUNDAWISE_DB_CA_PEM","")
        # CA is public trust material; use a private temporary path for libpq.
        if not ca.strip() or len(ca)>65536 or "-----BEGIN CERTIFICATE-----" not in ca:
            raise RuntimeError("Hosted database CA required")
        with tempfile.NamedTemporaryFile(mode="w",suffix=".pem",encoding="ascii",delete=False) as f:
            certpath=f.name
            try:f.write(ca);f.flush()
            except BaseException:
                f.close();os.unlink(certpath);raise
        try:
            conn=psycopg.connect(dsn,row_factory=dict_row,connect_timeout=5,sslrootcert=certpath,
                sslmode="verify-full",prepare_threshold=None)
        finally:
            os.unlink(certpath)
    else:
        conn=psycopg.connect(dsn,row_factory=dict_row,connect_timeout=5,
            options="-c statement_timeout=10000 -c lock_timeout=5000 -c search_path=public")
    try:
        if hosted:
            conn.execute("SET LOCAL statement_timeout = '10s'")
            conn.execute("SET LOCAL lock_timeout = '5s'")
            conn.execute("SET LOCAL search_path = public")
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

def hosted_connection_params(dsn):
    """Reject insecure or ambiguous hosted connection strings before network access."""
    try:params=conninfo_to_dict(dsn)
    except Exception:raise RuntimeError("Invalid hosted database connection configuration") from None
    if params.get("sslmode")!="verify-full" or not params.get("host") or "," in params["host"] or params["host"].startswith("/") or not params.get("user") or not params.get("dbname") or not params.get("password"):
        raise RuntimeError("Hosted DSN requires a single host, database, user, password and sslmode=verify-full")
    # Disallow overriding connection routing, trust, auth or startup settings.
    if set(params)-{"host","port","dbname","user","password","sslmode","connect_timeout"}:
        raise RuntimeError("Unsupported hosted connection parameter")
    return params
