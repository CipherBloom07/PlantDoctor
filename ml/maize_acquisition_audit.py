"""Bounded acquisition audit: never auto-approve images or publish image bytes."""
import argparse
import hashlib
import json
import os
import re
import shutil
import urllib.request
import urllib.error
import http.client
import time
import urllib.parse
import zipfile
from pathlib import Path
from maize_dataverse import dataset_metadata
from maize_data import safe_extract_zip, inventory, sha256

RECORD=7729285
FILENAME="maize_streak_virus.zip"
PINNED_MD5="39f75a5906d959d973fbfdcf0d69c204"
LIMIT=600_000_000
ALLOWED_LICENSES={"cc-by-4.0","cc0-1.0","cc-by-sa-4.0"}
def get_json(url, attempts=8):
    if attempts<1: raise ValueError("Invalid retry limit")
    for attempt in range(attempts):
        try:
            req=urllib.request.Request(url,headers={"User-Agent":"MundaWise-Research/1.1","Accept":"application/json"})
            with urllib.request.urlopen(req,timeout=90) as r:
                raw=r.read(8*1024*1024+1)
            if len(raw)>8*1024*1024: raise ValueError("Metadata too large")
            return json.loads(raw)
        except urllib.error.HTTPError as exc:
            if exc.code not in {408,429,500,502,503,504} or attempt+1==attempts: raise
            delay=min(2**(attempt+1),60)
            retry=exc.headers.get("Retry-After","") if exc.headers else ""
            if retry.isdigit(): delay=min(120,max(delay,int(retry)))
            print(f"Metadata HTTP {exc.code}; retry {attempt+2}/{attempts}",flush=True)
        except (OSError,http.client.HTTPException) as exc:
            if attempt+1==attempts: raise
            delay=min(2**(attempt+1),60)
            print(f"Metadata {type(exc).__name__}; retry {attempt+2}/{attempts}",flush=True)
        time.sleep(delay)
    raise RuntimeError("Metadata retries exhausted")

def select_yeesi(record):
    if str(record.get("id"))!=str(RECORD):
        raise ValueError("Wrong Zenodo record")
    license_id=record.get("metadata",{}).get("license",{})
    if isinstance(license_id,dict): license_id=license_id.get("id","")
    if not isinstance(license_id,str) or license_id.lower() not in ALLOWED_LICENSES:
        raise ValueError("Source reuse licence not confirmed by live metadata")
    matches=[f for f in record.get("files",[]) if f.get("key")==FILENAME]
    if len(matches)!=1: raise ValueError("Exact source archive missing")
    f=matches[0];size=f.get("size")
    if not isinstance(size,int) or not 0<size<=LIMIT: raise ValueError("Archive exceeds size budget")
    if f.get("checksum")!="md5:"+PINNED_MD5: raise ValueError("Published checksum changed")
    return {"filename":FILENAME,"size":size,"md5":PINNED_MD5,"license":license_id.lower()}

def acquire_yeesi(root,meta):
    root.mkdir(parents=True,exist_ok=True)
    target=root/FILENAME
    if not target.exists():
        partial=target.with_suffix(".zip.part")
        if partial.exists(): raise FileExistsError("Partial archive exists; preserve or rename it before retry")
        url=f"https://zenodo.org/records/{RECORD}/files/{FILENAME}?download=1"
        digest=hashlib.md5(usedforsecurity=False);count=0
        with urllib.request.urlopen(urllib.request.Request(url,headers={"User-Agent":"MundaWise-Research/1.0"}),timeout=120) as r,partial.open("xb") as out:
            while chunk:=r.read(256*1024):
                count+=len(chunk)
                if count>meta["size"]: raise ValueError("Archive exceeds declared bytes")
                digest.update(chunk);out.write(chunk)
        if count!=meta["size"] or digest.hexdigest()!=meta["md5"]: raise ValueError("Archive integrity failure")
        os.replace(partial,target)
    digest=hashlib.md5(usedforsecurity=False)
    with target.open("rb") as f:
        for chunk in iter(lambda:f.read(1024*1024),b""): digest.update(chunk)
    if target.stat().st_size!=meta["size"] or digest.hexdigest()!=meta["md5"]: raise ValueError("Cached archive integrity failure")
    return target

def plan(record):
    files=record["files"]
    choices=[]
    for f in sorted(files,key=lambda f:f["filesize"]):
        name=f["filename"].lower()
        if name.endswith((".zip",".rar")):
            choices.append(dict(f,within_one_gib=f["filesize"]<=1024**3,
                extraction="ZIP_SUPPORTED" if name.endswith(".zip") else "RAR_MANUAL_REVIEW"))
    return {"source":record["source"],"version":record["version"],
            "catalogue_license":record["declared_license"],"total_bytes":sum(f["filesize"] for f in files),
            "archives_by_size":choices,"status":"METADATA_ONLY_NOT_DOWNLOADED"}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root",default="ml/data/maize/stage11b")
    p.add_argument("--acquire-msv",action="store_true")
    args=p.parse_args();root=Path(args.root)
    root.mkdir(parents=True,exist_ok=True)
    report=root/"acquisition_report.json"
    if report.exists(): raise FileExistsError("Choose a new report directory")
    result={"status":"CANDIDATES_ONLY","sources":{},"approved_count":0}
    for source in ("makerere","karaagro"):
        try: result["sources"][source]=plan(dataset_metadata(source))
        except Exception as exc: result["sources"][source]={"status":"METADATA_UNAVAILABLE","error":str(exc)[:400]}
    try:
        meta=select_yeesi(get_json(f"https://zenodo.org/api/records/{RECORD}"))
        entry=dict(meta,status="METADATA_VERIFIED_NOT_DOWNLOADED")
        result["sources"]["yeesi"]=entry
        if args.acquire_msv:
            archive=acquire_yeesi(root/"raw",meta)
            dest=root/"extracted"/"yeesi"/"maize_streak_virus"
            safe_extract_zip(archive,dest,max_uncompressed=2*1024**3,max_files=10000)
            summary=inventory(root/"extracted",root/"review.csv",root/"coverage.json")
            entry.update(status="ACQUIRED_QUARANTINED",sha256=sha256(archive),candidate_count=summary["candidate_count"],
                         duplicate_count=summary["exact_duplicate_files"])
    except Exception as exc:
        result["sources"]["yeesi"]={"status":"ACQUISITION_NOT_COMPLETED","error":str(exc)[:400]}
    with report.open("x",encoding="utf-8") as f: json.dump(result,f,indent=2)
    print(json.dumps(result,indent=2),flush=True)
    if args.acquire_msv and result["sources"]["yeesi"]["status"]!="ACQUIRED_QUARANTINED":
        raise SystemExit("MSV acquisition not complete; see report")
if __name__=="__main__": main()
