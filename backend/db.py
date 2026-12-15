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
