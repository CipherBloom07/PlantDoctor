"""Restricted author-source PlantVillage tomato benchmark preparation."""
import hashlib
import json
import os
import random
import re
import shutil
import urllib.request
import zipfile
from collections import Counter,defaultdict
from pathlib import Path,PurePosixPath
from maize_acquisition_audit import get_json

REPO="https://huggingface.co/datasets/mohanty/PlantVillage"
API="https://huggingface.co/api/datasets/mohanty/PlantVillage"
CLASSES={"Tomato___healthy":0,"Tomato___Early_blight":1,"Tomato___Late_blight":2}
LABELS=["tomato_healthy","tomato_1","tomato_2"]
CHALLENGE={"Tomato___Bacterial_spot","Tomato___Leaf_Mold","Tomato___Septoria_leaf_spot"}
SEED=2026

def fetch(url,limit,expected=None):
    with urllib.request.urlopen(urllib.request.Request(url,headers={"User-Agent":"MundaWise-Tomato-Research/1.0"}),timeout=120) as r:
        data=r.read(limit+1)
    if len(data)>limit: raise ValueError("Source metadata exceeds limit")
    if expected and hashlib.sha256(data).hexdigest()!=expected: raise ValueError("Metadata checksum mismatch")
    return data

def metadata():
    data=get_json(API+"?blobs=true")
    revision=data.get("sha","")
    if not re.fullmatch(r"[a-f0-9]{40}",revision): raise ValueError("No immutable dataset revision")
    if data.get("cardData",{}).get("license")!="cc-by-sa-3.0":
        raise ValueError("Expected author-declared CC BY-SA 3.0 not confirmed")
    entry=next((s for s in data.get("siblings",[]) if s.get("rfilename")=="data.zip"),{})
    lfs=entry.get("lfs",{})
    size=lfs.get("size");digest=lfs.get("sha256","")
    if not isinstance(size,int) or not 0<size<=3_000_000_000 or not re.fullmatch(r"[a-f0-9]{64}",digest):
        raise ValueError("Missing valid archive LFS size/hash")
    return revision,size,digest

def archive(revision,size,digest,cache):
    cache.mkdir(parents=True,exist_ok=True)
    path=cache/(digest+".zip")
    if not path.exists():
        part=path.with_suffix(".part")
        if part.exists(): raise FileExistsError("Incomplete archive retained; move it before retry")
        h=hashlib.sha256();n=0
        req=urllib.request.Request(f"{REPO}/resolve/{revision}/data.zip",headers={"User-Agent":"MundaWise-Tomato-Research/1.0"})
        with urllib.request.urlopen(req,timeout=120) as r,part.open("xb") as f:
            while chunk:=r.read(256*1024):
                n+=len(chunk)
                if n>size: raise ValueError("Archive exceeded published size")
                f.write(chunk);h.update(chunk)
                if n%(64*1024*1024)<len(chunk): print(f"PlantVillage archive: {n/size:.1%}",flush=True)
        if n!=size or h.hexdigest()!=digest: raise ValueError("Archive checksum mismatch")
        os.replace(part,path)
    with path.open("rb") as f:
        actual=hashlib.file_digest(f,"sha256").hexdigest()
    if path.stat().st_size!=size or actual!=digest: raise ValueError("Cached archive mismatch")
    return path

def leaf_group(path,leafmap):
    p=PurePosixPath(path)
    ident=p.name.replace("_final_masked","")
    if "___" in ident: ident=ident.split("___")[-1]
    ident=ident.split("copy")[0]
    ident=Path(ident).stem.strip().lower()
    options=leafmap.get(ident,[])
    if not isinstance(options,list) or not all(isinstance(x,str) for x in options): return None
    if len(options)==1: return options[0]
    matching=[x for x in options if p.parts[2] in x]
    return matching[0] if len(matching)==1 else None

def selected(train,test,leafmap):
    entries=[];missing=0
    for split,lines in (("train",train),("test",test)):
        for line in lines:
            p=PurePosixPath(line.strip())
            if len(p.parts)!=4 or p.parts[:2]!=("raw","color"): continue
            cls=p.parts[2]
            if cls not in CLASSES and not(split=="test" and cls in CHALLENGE):continue
            if p.is_absolute() or ".." in p.parts or ":" in p.name:raise ValueError("Unsafe source path")
            group=leaf_group(p.as_posix(),leafmap)
            if not group:missing+=1;continue
            entries.append({"path":p.as_posix(),"group":group,"class":cls,"original_split":split})
    if len({r["path"] for r in entries})!=len(entries): raise ValueError("Duplicate source manifest paths")
    bygroup=defaultdict(list)
    for r in entries:bygroup[r["group"]].append(r)
    blocked={g for g,rs in bygroup.items() if len({(r["class"],r["original_split"]) for r in rs})>1}
    return [r for r in entries if r["group"] not in blocked],{"missing_leaf_group_withheld":missing,"conflicting_group_images_withheld":sum(len(bygroup[g]) for g in blocked)}

def extract_selected(path,rows,root):
    from PIL import Image,ImageOps
    root.mkdir(parents=True,exist_ok=False)
    withheld=Counter();good=[]
    with zipfile.ZipFile(path) as z:
        byname=defaultdict(list)
        for info in z.infolist():byname[info.filename].append(info)
        for i,row in enumerate(rows):
            matches=byname[row["path"]]
            if len(matches)!=1:raise ValueError("Missing or ambiguous source image path: "+row["path"])
            info=matches[0]
            if not 0<info.file_size<=10*1024*1024:withheld["size"]+=1;continue
            dest=root/f"{i}.jpg"
            try:
                with z.open(info) as stream, dest.open("xb") as out:shutil.copyfileobj(stream,out,128*1024)
                with Image.open(dest) as im:
                    if min(im.size)<160 or im.width*im.height>30_000_000:raise ValueError("Image dimensions")
                    rgb=ImageOps.exif_transpose(im).convert("RGB")
                    h=hashlib.sha256(f"{rgb.width}x{rgb.height}:".encode()+rgb.tobytes()).hexdigest()
                good.append(dict(row,file=dest,pixel_hash=h))
            except (OSError,ValueError,Image.DecompressionBombError):
                withheld["unreadable"]+=1
                if dest.exists():dest.unlink()
    bypixel=defaultdict(list)
    for r in good:bypixel[r["pixel_hash"]].append(r)
    # Remove entire duplicate group when the split, source label or physical leaf differs.
    clean=[]
    for rs in bypixel.values():
        if len({(r["original_split"],r["class"],r["group"]) for r in rs})>1:
            withheld["duplicate_conflict"]+=len(rs);continue
        clean.append(rs[0]);withheld["duplicate_same_group"]+=len(rs)-1
    return clean,dict(withheld)

def partition(rows):
    rng=random.Random(SEED)
    splits={s:[] for s in ("train","validation","test")}
    challenge=[]
    for cls,label in CLASSES.items():
        groups=defaultdict(list)
        test=[]
        for r in rows:
            if r["class"]!=cls:continue
            if r["original_split"]=="test":test.append(r)
            else:groups[r["group"]].append(r)
        keys=sorted(groups);rng.shuffle(keys)
        if len(keys)<5:raise ValueError("Insufficient original training leaf groups: "+cls)
        nv=max(2,round(len(keys)*.2))
        for i,g in enumerate(keys):
            split="validation" if i<nv else "train"
            splits[split].extend((r["file"],label) for r in groups[g])
        splits["test"].extend((r["file"],label) for r in test)
        for s,floor in (("train",20),("validation",5),("test",5)):
            if sum(y==label for _,y in splits[s])<floor:raise ValueError(f"Insufficient {cls} {s} coverage")
    for cls in sorted(CHALLENGE):
        pool=sorted((r for r in rows if r["class"]==cls and r["original_split"]=="test"),key=lambda r:r["path"])
        rng.shuffle(pool)
        challenge.extend((r["file"],cls) for r in pool[:100])
    if not challenge:raise ValueError("No unsupported tomato challenge images")
    return splits,challenge
