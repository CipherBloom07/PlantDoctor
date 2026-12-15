"""Apply scoped grants only to an explicitly confirmed dedicated database."""
import argparse
from .db import initialize,initialize_restricted
def main():
    p=argparse.ArgumentParser()
    p.add_argument("--confirm-dedicated-database",action="store_true",required=True)
    p.parse_args()
    initialize();initialize_restricted()
    print("RESTRICTED_ROLE_SCHEMA_APPLIED; provision separate login roles")
if __name__=="__main__":main()
