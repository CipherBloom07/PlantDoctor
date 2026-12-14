"""Discover and selectively download CC0 maize archives from Harvard Dataverse."""
import argparse
import hashlib
import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

BASE = "https://dataverse.harvard.edu"
SOURCES = {
    "makerere": {"doi":"doi:10.7910/DVN/LPGHKK","name":"Makerere University Maize Image Dataset","license":"CC0-1.0"},
    "karaagro": {"doi":"doi:10.7910/DVN/CXUMDS","name":"The KaraAgro AI Maize Dataset","license":"CC0-1.0"},
}

def _request(url, headers=None, timeout=60):
    req=urllib.request.Request(url,headers={"User-Agent":"MundaWise-Maize-Research/1.0",**(headers or {})})
    return urllib.request.urlopen(req,timeout=timeout)

def dataset_metadata(source, timeout=60):
    if source not in SOURCES:
        raise ValueError("Unknown source key")
    record=SOURCES[source]
    url=BASE+"/api/datasets/:persistentId/?persistentId="+urllib.parse.quote(record["doi"],safe="")
    with _request(url,timeout=timeout) as response:
        payload=json.loads(response.read(8*1024*1024+1))
    if payload.get("status")!="OK" or not isinstance(payload.get("data"),dict):
        raise ValueError("Dataverse did not return a valid dataset record")
    data=payload["data"]
    version=data.get("latestVersion") or {}
    files=[]
    for item in version.get("files",[]):
        info=item.get("dataFile") or {}
        fid=info.get("id")
        name=info.get("filename")
        size=info.get("filesize")
        md5=info.get("md5")
        if fid is None or not isinstance(name,str) or not isinstance(size,int) or size<0 or not isinstance(md5,str) or not re.fullmatch(r"[0-9a-fA-F]{32}",md5):
            raise ValueError("Dataverse file metadata is incomplete; refusing unverified download")
        files.append({"id":int(fid),"filename":name,"filesize":size,"md5":md5.lower(),
                      "directory_label":item.get("directoryLabel") or ""})
    return {"source":source,"name":record["name"],"persistent_id":record["doi"],
            "declared_license":record["license"],"version":version.get("versionNumber"),
            "version_published":version.get("releaseTime"),"files":files}

def _md5(path):
    h=hashlib.md5(usedforsecurity=False)
    with Path(path).open("rb") as f:
        for chunk in iter(lambda:f.read(1024*1024),b""): h.update(chunk)
    return h.hexdigest()

def _sha256(path):
    h=hashlib.sha256()
    with Path(path).open("rb") as f:
        for chunk in iter(lambda:f.read(1024*1024),b""): h.update(chunk)
    return h.hexdigest()

def _safe_name(name):
    base=Path(name.replace("\\","/")).name
    if not base or base in {".",".."} or ":" in base:
        raise ValueError("Unsafe Dataverse filename")
    return base

def download_file(source, file_id, output, max_bytes=1024**3, attempts=6, timeout=120):
    record=dataset_metadata(source,timeout)
    if record["declared_license"]!="CC0-1.0":
        raise ValueError("Source is not in the verified CC0 allowlist")
    match=next((f for f in record["files"] if f["id"]==int(file_id)),None)
    if match is None:
        raise ValueError("File ID does not belong to this dataset version")
    size=match["filesize"]
    if size<=0 or size>max_bytes:
        raise ValueError(f"File size {size:,} exceeds the configured download limit {max_bytes:,}; inspect the file list and deliberately raise --max-gb if appropriate")
    folder=Path(output).resolve()/source
    folder.mkdir(parents=True,exist_ok=True)
    target=folder/_safe_name(match["filename"])
    partial=target.with_name(target.name+".part")
    if target.exists():
        if target.stat().st_size==size and _md5(target)==match["md5"]:
            return {"status":"VERIFIED_CACHED","path":str(target),"bytes":size,"md5":match["md5"]}
        raise FileExistsError("Existing file does not match this source record; preserve it and choose another output folder")
    url=BASE+"/api/access/datafile/"+str(match["id"])
    for attempt in range(1,attempts+1):
        offset=partial.stat().st_size if partial.exists() else 0
        if offset>size: raise ValueError("Partial file exceeds declared source size")
        if offset==size:
            if _md5(partial)!=match["md5"]: raise ValueError("Completed partial file failed MD5 verification")
            os.replace(partial,target)
            return {"status":"VERIFIED","path":str(target),"bytes":size,"md5":match["md5"]}
        headers={"Accept-Encoding":"identity"}
        if offset: headers["Range"]=f"bytes={offset}-"
        try:
            with _request(url,headers,timeout) as response:
                if response.status==206:
                    m=re.fullmatch(r"bytes (\d+)-(\d+)/(\d+)",response.headers.get("Content-Range",""))
                    if not m or int(m[1])!=offset or int(m[3])!=size or int(m[2])<offset or int(m[2])>=size:
                        raise ValueError("Invalid range response; refusing to append")
                    end=int(m[2])+1
                    mode="ab"
                elif response.status==200:
                    offset=0;end=size;mode="wb"
                else:
                    raise ValueError("Unexpected Dataverse download response")
                total=offset
                with partial.open(mode) as out:
                    while True:
                        chunk=response.read(256*1024)
                        if not chunk: break
                        total+=len(chunk)
                        if total>end: raise ValueError("Download exceeded advertised byte range")
                        out.write(chunk)
                    out.flush()
                    os.fsync(out.fileno())
                if total!=size: raise EOFError(f"Interrupted transfer ({total}/{size} bytes); partial file retained")
            if _md5(partial)!=match["md5"]:
                raise ValueError("Downloaded archive failed Dataverse MD5 verification")
            os.replace(partial,target)
            sha=_sha256(target)
            return {"status":"VERIFIED","path":str(target),"bytes":size,"md5":match["md5"],"sha256":sha}
        except urllib.error.HTTPError as exc:
            if exc.code not in {408,416,429,500,502,503,504}: raise
            print(f"HTTP {exc.code}; retrying from verified byte offset",flush=True)
        except (OSError,EOFError) as exc:
            print(f"{type(exc).__name__}: {exc}; partial data retained",flush=True)
        if attempt<attempts: time.sleep(min(2**attempt,30))
    raise RuntimeError("Download retries exhausted; rerun the same command to resume")

def main():
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest="command",required=True)
    ls=sub.add_parser("list")
    ls.add_argument("source",choices=SOURCES)
    dl=sub.add_parser("download")
    dl.add_argument("source",choices=SOURCES)
    dl.add_argument("--file-id",required=True,type=int)
    dl.add_argument("--output",default="ml/data/maize/raw")
    dl.add_argument("--max-gb",type=float,default=1.0)
    dl.add_argument("--attempts",type=int,default=6)
    dl.add_argument("--timeout",type=int,default=120)
    dl.add_argument("--accept-cc0",action="store_true",help="Confirm you have checked the source CC0 record")
    args=p.parse_args()
    if args.command=="list":
        print(json.dumps(dataset_metadata(args.source),indent=2))
    else:
        if not args.accept_cc0: p.error("Review the source record and pass --accept-cc0 to download")
        if args.max_gb<=0 or args.attempts<1 or args.timeout<1: p.error("Invalid limits")
        print(json.dumps(download_file(args.source,args.file_id,args.output,int(args.max_gb*1024**3),args.attempts,args.timeout),indent=2))
if __name__=="__main__": main()
