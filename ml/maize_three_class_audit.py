"""Acquire three pinned YEESI archives and audit real candidate image quality. No approval."""
import argparse
import hashlib
import json
import os
import re
import time
import urllib.request
import urllib.error
import http.client
import tempfile
from collections import Counter,defaultdict
from pathlib import Path
from maize_acquisition_audit import get_json, RECORD, ALLOWED_LICENSES
from maize_data import safe_extract_zip, IMAGE_EXTENSIONS, sha256

ARCHIVES={
    "maize_healthy":("maize_healthy.zip","3f4bf41a38b3feb8a88c627b7610472d",2_500_000_000),
    "maize_streak_virus":("maize_streak_virus.zip","39f75a5906d959d973fbfdcf0d69c204",600_000_000),
    "maize_fall_armyworm_damage":("maize_faw.zip","2f74a5e786fdcd04060d7c3bca9c6b93",2_500_000_000),
}
def select_archives(record):
    if str(record.get("id"))!=str(RECORD): raise ValueError("Wrong source record")
    license_id=record.get("metadata",{}).get("license",{})
    if isinstance(license_id,dict): license_id=license_id.get("id","")
    if not isinstance(license_id,str) or license_id.lower() not in ALLOWED_LICENSES:
        raise ValueError("Reuse licence not confirmed")
    result={}
    for label,(name,md5,limit) in ARCHIVES.items():
        matches=[f for f in record.get("files",[]) if f.get("key")==name]
        if len(matches)!=1: raise ValueError("Missing exact source archive: "+name)
        f=matches[0];size=f.get("size")
        if not isinstance(size,int) or not 0<size<=limit: raise ValueError("Archive exceeds size limit: "+name)
        if f.get("checksum")!="md5:"+md5: raise ValueError("Published checksum changed: "+name)
        result[label]={"filename":name,"size":size,"md5":md5,"license":license_id.lower()}
    return result

def md5_file(path):
    h=hashlib.md5(usedforsecurity=False)
    with path.open("rb") as f:
        for chunk in iter(lambda:f.read(1024*1024),b""): h.update(chunk)
    return h.hexdigest()

def download(meta,cache,attempts=8):
    cache.mkdir(parents=True,exist_ok=True)
    target=cache/meta["filename"];part=target.with_suffix(".zip.part")
    size=meta["size"]
    def check(path):
        if path.stat().st_size!=size or md5_file(path)!=meta["md5"]:
            raise ValueError("Archive integrity failure: "+path.name)
    if target.exists():
        check(target);return target
    for attempt in range(attempts):
        offset=part.stat().st_size if part.exists() else 0
        if offset>size: raise ValueError("Partial archive too large")
        if offset==size:
            check(part);os.replace(part,target);return target
        headers={"User-Agent":"MundaWise-Research/1.1","Accept-Encoding":"identity"}
        if offset: headers["Range"]=f"bytes={offset}-"
        url=f"https://zenodo.org/records/{RECORD}/files/{meta['filename']}?download=1"
        print(f"{meta['filename']}: attempt {attempt+1}, retained {offset:,}/{size:,} bytes",flush=True)
        try:
            with urllib.request.urlopen(urllib.request.Request(url,headers=headers),timeout=120) as r:
                if r.status==206:
                    m=re.fullmatch(r"bytes (\d+)-(\d+)/(\d+)",r.headers.get("Content-Range",""))
                    if not m or int(m[1])!=offset or int(m[3])!=size or not offset<=int(m[2])<size:
                        raise ValueError("Invalid range response")
                    end=int(m[2])+1;mode="ab"
                elif r.status==200: offset=0;end=size;mode="wb"
                else: raise ValueError("Unexpected HTTP status")
                total=offset;last=total
                with part.open(mode) as out:
                    while chunk:=r.read1(256*1024):
                        if total+len(chunk)>end: raise ValueError("Response exceeds declared size")
                        out.write(chunk);total+=len(chunk)
                        if total-last>=64*1024*1024:
                            print(f"{meta['filename']}: {total/size:.1%}",flush=True);last=total
                if total!=size: raise EOFError("Incomplete response")
            check(part);os.replace(part,target);return target
        except urllib.error.HTTPError as exc:
            if exc.code not in {403,408,416,429,500,502,503,504}: raise
            print(f"HTTP {exc.code}; partial retained",flush=True)
        except (OSError,EOFError,http.client.HTTPException) as exc:
            print(f"{type(exc).__name__}: {exc}; partial retained",flush=True)
        if attempt+1<attempts: time.sleep(min(2**(attempt+1),30))
    raise RuntimeError("Download retries exhausted")

def inspect(root):
    from PIL import Image,ImageOps
    from PIL import ImageFile
    ImageFile.LOAD_TRUNCATED_IMAGES=False
    rows=[];counts=Counter();issues=Counter();by_bytes=defaultdict(list);by_pixels=defaultdict(list)
    for label in ARCHIVES:
        folder=root/label
        if not folder.is_dir(): raise ValueError("Missing source class: "+label)
        for p in sorted(folder.rglob("*")):
            if p.is_symlink() or not p.is_file() or p.suffix.lower() not in IMAGE_EXTENSIONS: continue
            counts[label]+=1
            row={"label":label,"path":p.relative_to(root).as_posix(),"sha256":sha256(p),"status":"PENDING"}
            rows.append(row)
            by_bytes[row["sha256"]].append(row)
            try:
                with Image.open(p) as im:
                    w,h=im.size
                    if w*h>30_000_000 or min(w,h)<160: raise ValueError("Image dimensions outside pilot bounds")
                    im=ImageOps.exif_transpose(im).convert("RGB")
                    row["width"],row["height"]=im.size
                    d=hashlib.sha256(f"{im.width}x{im.height}:".encode())
                    d.update(im.tobytes());row["pixel_sha256"]=d.hexdigest()
                    by_pixels[row["pixel_sha256"]].append(row)
                    small=im.convert("L").resize((9,8),Image.Resampling.LANCZOS)
                    px=list(small.getdata())
                    bits=0
                    for y in range(8):
                        for x in range(8):
                            bits=(bits<<1)|int(px[y*9+x]>px[y*9+x+1])
                    row["dhash64"]=f"{bits:016x}"
            except (OSError,ValueError,Image.DecompressionBombError):
                row["status"]="WITHHELD_QUALITY"
                issues[label]+=1
    # Exclude every member of any exact cross-label conflict; never auto-fix labels.
    for groups in (by_bytes,by_pixels):
        for group in groups.values():
            if len({r["label"] for r in group})>1:
                for r in group:r["status"]="WITHHELD_CONFLICT"
    # Only one candidate per identical byte or decoded-pixel hash within a label.
    seen_bytes=set();seen_pixels=set()
    for r in rows:
        if r["status"]!="PENDING":continue
        if r["sha256"] in seen_bytes or r["pixel_sha256"] in seen_pixels:
            r["status"]="WITHHELD_DUPLICATE"
        else:
            seen_bytes.add(r["sha256"]);seen_pixels.add(r["pixel_sha256"])
    usable=Counter(r["label"] for r in rows if r["status"]=="PENDING")
    status=Counter(r["status"] for r in rows)
    report={"status":"QUARANTINED_NOT_REVIEWED","source_record":RECORD,
            "raw_counts":dict(counts),"pending_unique_readable":{l:usable[l] for l in ARCHIVES},
            "status_counts":dict(status),"quality_flags_by_label":dict(issues),
            "approved_count":0,"training_authorized":False,
            "limitations":["Source archive labels only; no independent image-level diagnosis",
              "Exact byte and decoded-pixel duplicates checked; near duplicates not ruled out",
              "Capture groups and independent Zimbabwe test set not established",
              "Fall armyworm label refers to archive category, not verified pest identity"]}
    return report,rows

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--cache",default="ml/data/maize/yeesi-cache")
    p.add_argument("--out",default="ml/data/maize/stage11c")
    p.add_argument("--train-research",action="store_true",help="Explicit source-only experiment; no reviewed manifest or deployment")
    args=p.parse_args();out=Path(args.out)
    out.mkdir(parents=True,exist_ok=False)
    try:
        meta=select_archives(get_json(f"https://zenodo.org/api/records/{RECORD}"))
    except Exception as exc:
        (out/"failure.json").write_text(json.dumps({"status":"METADATA_FAILED","error":str(exc)[:400]},indent=2),encoding="utf-8")
        raise
    # Separate temporary extraction; no images in CI artifacts.
    with tempfile.TemporaryDirectory(prefix="yeesi-",dir=out) as tmp:
        root=Path(tmp)
        for label in ("maize_streak_virus","maize_healthy","maize_fall_armyworm_damage"):
            archive=download(meta[label],Path(args.cache))
            meta[label]["sha256"]=sha256(archive)
            safe_extract_zip(archive,root/label,max_uncompressed=4*1024**3,max_files=20000)
        report,rows=inspect(root)
        report["archives"]=meta
        (out/"coverage.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
        # Local-only evidence index; source image paths are relative to class extraction.
        (out/"candidate_index.json").write_text(json.dumps(rows,indent=2),encoding="utf-8")
        print(json.dumps(report,indent=2),flush=True)
        if args.train_research:
            from train_yeesi_research import run
            run(root,rows,report,out/"research-benchmark")
if __name__=="__main__":main()
