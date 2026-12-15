"""Operator-only deployment SQL; no remote database selected automatically."""
import argparse
from pathlib import Path
from .db import initialize,initialize_restricted,connect
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--confirm-dedicated-database",action="store_true",required=True)
    p.parse_args()
    initialize();initialize_restricted()
    with connect() as conn:conn.execute(Path(__file__).with_name("hosted_guard.sql").read_text(encoding="utf-8"))
    print("HOSTED_SCHEMA_GUARD_APPLIED")
    print("Provision separate farm and staff logins; run hosted preflight before exposing service.")
if __name__=="__main__":main()
