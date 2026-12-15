"""Read-only HTTPS deployment checks; no credentials or writes."""
import argparse,json
from urllib.parse import urlsplit
import httpx
def check(origin):
    u=urlsplit(origin)
    if u.scheme!="https" or not u.hostname or u.username or u.password or u.path not in ("","/") or u.query or u.fragment:
        raise ValueError("HTTPS origin required")
    origin=origin.rstrip("/")
    with httpx.Client(timeout=20,follow_redirects=False,trust_env=False) as c:
        for path,status in (("/healthz",200),("/portal",200),("/portal/app.js",200),("/portal/style.css",200),("/v1/account",401),("/v1/staff/reviews",401),("/v1/sync/pull",401)):
            r=c.get(origin+path)
            if r.status_code!=status:raise RuntimeError(f"{path}: expected {status}, got {r.status_code}")
            if r.headers.get("cache-control")!="no-store":raise RuntimeError(path+": cache policy missing")
            if path=="/healthz" and (r.json().get("status")!="ok" or r.json().get("service")!="mundawise-sync"):raise RuntimeError("Unexpected service")
            if path=="/portal" and "frame-ancestors 'none'" not in r.headers.get("content-security-policy",""):raise RuntimeError("Portal CSP missing")
            print(path,status,"PASS")
    print("HOSTED_SMOKE_PASS (read-only; not production acceptance)")
def main():
    p=argparse.ArgumentParser();p.add_argument("--origin",required=True);a=p.parse_args();check(a.origin)
if __name__=="__main__":main()
