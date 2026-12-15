"""Local-only field acceptance audit for frozen research candidates.
Requires human-reviewed Zimbabwe field and rejection images; never authorizes deployment."""
import argparse
import csv
import hashlib
import json
import math
import re
from collections import Counter,defaultdict
from pathlib import Path
from uuid import UUID

CONTRACTS={
    "beans":(["beans_healthy","beans_1"],[
        ["beans_healthy","beans_1"],["beans_healthy","beans_1","angular_leaf_spot_research","nonplant_proxy"]]),
    "maize":(["maize_healthy","maize_streak_virus","maize_fall_armyworm_damage"],[
        ["maize_healthy","maize_streak_virus","maize_fall_armyworm_damage"]]),
    "tomato":(["tomato_healthy","tomato_1","tomato_2"],[
        ["tomato_healthy","tomato_1","tomato_2"],
        ["tomato_healthy","tomato_1","tomato_2","bacterial_spot_exclusion","leaf_mold_exclusion","septoria_exclusion","other_crop_proxy"]])}
NEGATIVES=["unsupported_condition","wrong_crop","non_plant","poor_quality"]
FIELDS=["path","label","capture_group","site_code","country","reviewer","review_evidence","permission_status","sha256","independent_test"]
MIN_IMAGES=30
MIN_GROUPS=10
MIN_SITES=3

def read_manifest(manifest,root,crop,prior_hashes):
    root=Path(root).resolve()
    labels=CONTRACTS[crop][0]+NEGATIVES
    rows=[];seen=set();paths=set();bygroup=defaultdict(set)
    with Path(manifest).open(newline="",encoding="utf-8-sig") as f:
        reader=csv.DictReader(f)
        if reader.fieldnames!=FIELDS:raise ValueError("Exact field manifest header required")
        for n,row in enumerate(reader,2):
            def require(ok,message):
                if not ok:raise ValueError(f"Row {n}: {message}")
            require(None not in row and all(isinstance(row.get(k),str) and row[k].strip() for k in FIELDS),"Missing field")
            require(row["label"] in labels and row["country"]=="ZW" and row["independent_test"]=="true","Zimbabwe independent test labels required")
            require(row["permission_status"]=="EXPLICIT_CONSENT_RECORDED" or row["permission_status"]=="PUBLIC_LICENSE_REVIEWED","Permission review required")
            for k in ("capture_group","site_code"):
                require(bool(re.fullmatch(r"[A-Za-z0-9_-]{1,80}",row[k])),"Use pseudonymous site and capture codes")
            p=(root/row["path"]).resolve()
            require(p.is_relative_to(root) and p.is_file() and p.suffix.lower() in {".jpg",".jpeg",".png",".webp"},"Invalid image path")
            require(p not in paths and 0<p.stat().st_size<=24*1024*1024,"Duplicate path or excessive image size")
            with p.open("rb") as stream:digest=hashlib.file_digest(stream,"sha256").hexdigest()
            require(row["sha256"]==digest and digest not in seen and digest not in prior_hashes,"Hash mismatch, duplicate, or prior dataset overlap")
            paths.add(p);seen.add(digest);bygroup[row["capture_group"]].add(row["site_code"])
            require(len(bygroup[row["capture_group"]])==1,"Capture group crosses site codes")
            rows.append(dict(row,file=p))
    counts={}
    for label in labels:
        subset=[r for r in rows if r["label"]==label]
        counts[label]={"images":len(subset),"groups":len({r["capture_group"] for r in subset}),"sites":len({r["site_code"] for r in subset})}
    ready=all(v["images"]>=MIN_IMAGES and v["groups"]>=MIN_GROUPS and v["sites"]>=MIN_SITES for v in counts.values())
    return rows,{"counts":counts,"minimum_images":MIN_IMAGES,"minimum_groups":MIN_GROUPS,"minimum_sites":MIN_SITES,"coverage_ready":ready,
                 "independence":"Human attestation plus exact byte comparison against supplied prior-image hashes; no proof of complete prior list or near-duplicate independence"}

def candidate(path,crop):
    path=Path(path)
    data=json.loads(path.read_text(encoding="utf-8"))
    supported,contracts=CONTRACTS[crop]
    if data.get("status")!="RESEARCH_ONLY_NOT_APPROVED" or data.get("app_install_allowed") is not False or data.get("labels") not in contracts:
        raise ValueError("Candidate contract mismatch")
    inp=data.get("input",{});out=data.get("output",{})
    if inp!={"shape":[1,160,160,3],"color":"RGB","real_range":[0,255],"resize":"bilinear_stretch","orientation":"EXIF corrected","dtype":"int8"} or out.get("kind")!="logits" or out.get("dtype")!="int8":
        raise ValueError("Unsupported tensor contract")
    temp=out.get("temperature")
    if not isinstance(temp,(int,float)) or not math.isfinite(temp) or temp<=0:raise ValueError("Invalid temperature")
    model=(path.parent/data["model"]).resolve()
    if not model.is_relative_to(path.parent.resolve()) or not 0<model.stat().st_size<10_000_000:raise ValueError("Model path or size invalid")
    with model.open("rb") as f:
        if hashlib.file_digest(f,"sha256").hexdigest()!=data["sha256"]:raise ValueError("Model hash mismatch")
    policy=out.get("research_policy",{"enabled":False,"confidence":1.0,"margin":1.0})
    if not isinstance(policy,dict) or type(policy.get("enabled")) is not bool or any(type(policy.get(k)) not in (int,float) or not 0<=policy[k]<=1 for k in ("confidence","margin")):raise ValueError("Invalid frozen research policy")
    if len(data["labels"])==len(supported) and policy["enabled"]:raise ValueError("Closed-set candidate must not claim rejection policy")
    return model,supported,data["labels"],temp,policy

def score(probabilities,truth,supported,policy):
    if len(probabilities)!=len(truth) or not truth:raise ValueError("Empty or mismatched evaluation")
    raw=Counter();summary=defaultdict(Counter)
    for p,t in zip(probabilities,truth):
        p=list(map(float,p))
        if len(p)<len(supported) or any(not math.isfinite(v) or not 0<=v<=1 for v in p) or abs(sum(p)-1)>1e-5:raise ValueError("Invalid scores")
        i,j=sorted(range(len(p)),key=lambda i:p[i],reverse=True)[:2]
        accepted=policy["enabled"] and i<len(supported) and p[i]>=policy["confidence"] and p[i]-p[j]>=policy["margin"]
        c=summary[t];c["count"]+=1;c["accepted"]+=int(accepted)
        c["correct_accepted"]+=int(accepted and supported[i]==t)
        c["accepted_as_healthy"]+=int(accepted and i==0 and t!=supported[0])
        if t in supported:raw["count"]+=1;raw["correct"]+=int(i==supported.index(t))
    a=sum(c["accepted"] for c in summary.values());correct=sum(c["correct_accepted"] for c in summary.values())
    return {"by_label":{k:dict(v,coverage=v["accepted"]/v["count"]) for k,v in summary.items()},
        "accepted_accuracy":correct/a if a else None,"accepted":a,
        "supported_raw_accuracy":raw["correct"]/raw["count"] if raw["count"] else None,
        "supported_count":raw["count"]}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--crop",choices=CONTRACTS,required=True);p.add_argument("--manifest",required=True);p.add_argument("--root",required=True)
    p.add_argument("--prior-hashes",required=True,help="Complete known training/validation/source-test SHA256 list, one per line")
    p.add_argument("--candidate",help="Frozen candidate_manifest.json; omit for intake audit only")
    p.add_argument("--out",required=True)
    a=p.parse_args()
    hashes={s.strip() for s in Path(a.prior_hashes).read_text().splitlines() if s.strip()}
    if not hashes or any(not re.fullmatch(r"[0-9a-f]{64}",s) for s in hashes):raise ValueError("Nonempty valid prior hash list required")
    rows,coverage=read_manifest(a.manifest,a.root,a.crop,hashes)
    report={"status":"RESEARCH_ONLY_NOT_APPROVED","app_install_allowed":False,"crop":a.crop,"coverage":coverage,"evaluation":None}
    if a.candidate and coverage["coverage_ready"]:
        from PIL import Image,ImageOps
        from train import predict_tflite
        from metrics import probabilities
        model,supported,labels,temp,policy=candidate(a.candidate,a.crop)
        pixels=set()
        for row in rows:
            with Image.open(row["file"]) as im:
                if im.width*im.height>30_000_000:raise ValueError("Pixel limit exceeded")
                im=ImageOps.exif_transpose(im).convert("RGB")
                h=hashlib.sha256(f"{im.width}x{im.height}:".encode()+im.tobytes()).hexdigest()
                if h in pixels:raise ValueError("Duplicate decoded pixels")
                pixels.add(h)
        logits,timing=predict_tflite(model,[(r["file"],0) for r in rows])
        if logits.shape!=(len(rows),len(labels)):raise ValueError("Output shape mismatch")
        report["evaluation"]=score(probabilities(logits,temp),[r["label"] for r in rows],supported,policy)
        report["policy"]=policy;report["host_timing"]=timing
        report["limitations"]=["Research inference only; poor-quality category tests classifier abstention, not full Android quality pipeline",
          "No confidence intervals, group-level estimates or near-duplicate review; no automatic acceptance decision"]
    with Path(a.out).open("x",encoding="utf-8") as out:json.dump(report,out,indent=2)
    print(json.dumps(report,indent=2))
if __name__=="__main__":main()
