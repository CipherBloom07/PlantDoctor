"""Expanded tomato rejection benchmark using pinned author-source partitions.
Research only; no Zimbabwe field performance or general plant detection asserted."""
import argparse
import json
import random
import tempfile
from collections import Counter,defaultdict
from pathlib import Path,PurePosixPath
from types import SimpleNamespace
from tomato_source import REPO,archive,fetch,leaf_group,extract_selected
from selective_policy import select,summarize

REVISION="9e97599868962bd0079b8db4b7f1efa9185fa1e7"
ARCHIVE_BYTES=2184723441
ARCHIVE_SHA="fba30c6a7965e49be94b47a62f8aff6cfb1c35c27f475f22092b56db41745e84"
METADATA={
"splits/color_train.txt":"c43e0205b321d1c929116f5df1842348ac1e5c4861306e081416785d3c439dbd",
"splits/color_test.txt":"7a7257dcb5f9456feae6ae81248d29c28f45dc4cd41a00c13a5c5c198c5f2f8b",
"leaf_grouping/leaf-map.json":"3b4b253683c6911744959a3870a92509b1faa1ee34e9f8585e21d0fe6337a25b"}
CLASSES={"Tomato___healthy":0,"Tomato___Early_blight":1,"Tomato___Late_blight":2,
"Tomato___Bacterial_spot":3,"Tomato___Leaf_Mold":4,"Tomato___Septoria_leaf_spot":5,
"Potato___healthy":6}
# Stage 19A failed before training: maize healthy had <5 mapped training groups.
# Potato met the original per-class floors. Do not relax grouping or sample floors.
LABELS=["tomato_healthy","tomato_1","tomato_2","bacterial_spot_exclusion","leaf_mold_exclusion","septoria_exclusion","other_crop_proxy"]
UNSEEN={"Tomato___Target_Spot","Tomato___Tomato_mosaic_virus"}
SEED=2026

def select_rows(train,test,leafmap):
    rows=[];missing=0
    for split,lines in (("train",train),("test",test)):
        for line in lines:
            p=PurePosixPath(line.strip())
            if len(p.parts)!=4 or p.parts[:2]!=("raw","color"):continue
            cls=p.parts[2]
            if cls not in CLASSES and not(split=="test" and cls in UNSEEN):continue
            if p.is_absolute() or ".." in p.parts or ":" in p.name:raise ValueError("Unsafe path")
            group=leaf_group(p.as_posix(),leafmap)
            if not group:missing+=1;continue
            rows.append({"path":p.as_posix(),"group":group,"class":cls,"original_split":split})
    if len({r["path"] for r in rows})!=len(rows):raise ValueError("Duplicate paths")
    bygroup=defaultdict(list)
    for r in rows:bygroup[r["group"]].append(r)
    conflicts={g for g,rs in bygroup.items() if len({(r["class"],r["original_split"]) for r in rs})>1}
    return [r for r in rows if r["group"] not in conflicts],{"missing_groups":missing,"conflicting_group_images":sum(len(bygroup[g]) for g in conflicts)}

def coverage_by_source(rows):
    report={}
    for cls in sorted(set(CLASSES)|UNSEEN):
        report[cls]={}
        for split in ("train","test"):
            matching=[r for r in rows if r["class"]==cls and r["original_split"]==split]
            report[cls][split]={"images":len(matching),"leaf_groups":len({r["group"] for r in matching})}
    return report

def partition(rows,allow_missing_unseen=False):
    rng=random.Random(SEED);splits={s:[] for s in ("train","validation","test")}
    groups={s:[] for s in splits}
    def add(s,rs,label,cls):
        splits[s].extend((r["file"],label) for r in rs);groups[s].extend([cls]*len(rs))
    for cls,label in CLASSES.items():
        bygroup=defaultdict(list);test=[]
        for r in rows:
            if r["class"]!=cls:continue
            if r["original_split"]=="test":test.append(r)
            else:bygroup[r["group"]].append(r)
        keys=sorted(bygroup);rng.shuffle(keys)
        if len(keys)<5:raise ValueError("Not enough groups: "+cls)
        nv=max(2,round(len(keys)*.2))
        for i,g in enumerate(keys):add("validation" if i<nv else "train",bygroup[g],label,cls)
        add("test",test,label,cls)
        for s,floor in (("train",20),("validation",20),("test",20)):
            if groups[s].count(cls)<floor:raise ValueError(f"Insufficient {s}: {cls}")
    unseen=[]
    for cls in sorted(UNSEEN):
        pool=sorted([r for r in rows if r["class"]==cls],key=lambda r:r["path"])
        if any(r["original_split"]!="test" for r in pool):raise ValueError("Unseen class leaked")
        # Do not turn very small groups into evidence of reliable rejection.
        if len(pool)<20:continue
        rng.shuffle(pool);unseen.extend((r["file"],cls) for r in pool[:100])
    if not unseen and not allow_missing_unseen:raise ValueError("No unseen disease challenge meeting 20-image floor")
    return splits,groups,unseen

def main():
    from train import fit_model,export,predict_tflite,digest
    from metrics import calibrate,probabilities,evaluate
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache",default="ml/data/tomato/cache")
    parser.add_argument("--out",default="ml/runs/tomato-reliability")
    parser.add_argument("--known-only-if-unavailable",action="store_true",help="Allow restricted known-exclusion experiment; never counts as unseen validation")
    args=parser.parse_args()
    out=Path(args.out);out.mkdir(parents=True,exist_ok=False)
    base=f"{REPO}/resolve/{REVISION}"
    data={p:fetch(base+"/"+p,20*1024*1024,h) for p,h in METADATA.items()}
    rows,audit=select_rows(data["splits/color_train.txt"].decode().splitlines(),data["splits/color_test.txt"].decode().splitlines(),json.loads(data["leaf_grouping/leaf-map.json"]))
    preflight={"source_revision":REVISION,"group_audit":audit,"source_coverage":coverage_by_source(rows),
        "maize_proxy_withheld":"Stage 19A had insufficient mapped training leaf groups",
        "scope":"metadata only, before image quality and duplicate checks"}
    (out/"preflight.json").write_text(json.dumps(preflight,indent=2),encoding="utf-8")
    print("METADATA PREFLIGHT:",json.dumps(preflight),flush=True)
    # The same deterministic partition and floors must pass before a multi-GB download.
    partition([dict(r,file=Path(r["path"])) for r in rows],args.known_only_if_unavailable)
    path=archive(REVISION,ARCHIVE_BYTES,ARCHIVE_SHA,Path(args.cache))
    with tempfile.TemporaryDirectory(prefix="tomato-reliability-") as tmp:
        clean,quality=extract_selected(path,rows,Path(tmp)/"images")
        postflight={"source_coverage":coverage_by_source(clean),"quality":quality}
        (out/"postflight.json").write_text(json.dumps(postflight,indent=2),encoding="utf-8")
        print("IMAGE AUDIT:",json.dumps(postflight),flush=True)
        splits,groups,unseen=partition(clean,args.known_only_if_unavailable)
        coverage={"source_revision":REVISION,"archive_sha256":ARCHIVE_SHA,"group_audit":audit,"quality":quality,
                  "counts":{s:dict(Counter(g)) for s,g in groups.items()},"unseen":dict(Counter(c for _,c in unseen)),
                  "unseen_withheld":[c for c in sorted(UNSEEN) if c not in {name for _,name in unseen}],
                  "proxy_scope":"healthy potato only","unseen_status":"SOURCE_CHALLENGE_AVAILABLE" if unseen else "NOT_EVALUATED_NO_ELIGIBLE_GROUPS"}
        (out/"coverage.json").write_text(json.dumps(coverage,indent=2))
        print("RELIABILITY COVERAGE:",json.dumps(coverage),flush=True)
        model=fit_model("mobilenet_v2",LABELS,splits,SimpleNamespace(weights="imagenet",epochs=10,fine_tune=3,batch=16))
        export(model,splits["train"],out/"model")
        q=out/"model/int8.tflite"
        val,_=predict_tflite(q,splits["validation"]);vy=[y for _,y in splits["validation"]]
        temp=calibrate(val,vy);vp=probabilities(val,temp)
        policy=select(vp,vy,groups["validation"],3)
        frozen={"policy":policy,"temperature":temp,"validation":summarize(vp,vy,groups["validation"],3,policy)}
        (out/"frozen_policy.json").write_text(json.dumps(frozen,indent=2))
        test,timing=predict_tflite(q,splits["test"]);ty=[y for _,y in splits["test"]]
        import numpy as np
        tp=probabilities(test,temp)
        up=probabilities(predict_tflite(q,unseen)[0],temp) if unseen else None
        baseline=evaluate(test,ty,LABELS,temp)
        for key in ("top3","accepted_accuracy","acceptance_rate","negative_false_acceptance"):baseline.pop(key,None)
        report={"status":"RESEARCH_ONLY_NOT_APPROVED","app_install_allowed":False,"labels":LABELS,
            "coverage":coverage,"frozen":frozen,"test_raw":baseline,
            "test_selective":summarize(tp,ty,groups["test"],3,policy),
            "unseen_selective":summarize(up,[-1]*len(unseen),[c for _,c in unseen],3,policy) if unseen else None,
            "combined_selective":summarize(np.concatenate([tp,up]),ty+[-1]*len(unseen),groups["test"]+[c for _,c in unseen],3,policy) if unseen else None,
            "unseen_validation_complete":False,
            "model_sha256":digest(q),"int8_bytes":q.stat().st_size,"host_timing":timing,
            "limitations":["Reused PlantVillage source test; not independent field validation",
            "Only healthy potato is used as the other-crop proxy; no maize mismatch or nonplant performance established","Known exclusions are not additional supported diagnoses",
            "Unseen challenge is not evaluated if mapped source groups are unavailable; any same-source challenge is not an open-world safety guarantee","No Zimbabwe field or expert approval",
            "No weight redistribution; licence verification pending","Android contract not enabled"]}
        (out/"evaluation.json").write_text(json.dumps(report,indent=2))
        candidate={"status":"RESEARCH_ONLY_NOT_APPROVED","app_install_allowed":False,"model":"model/int8.tflite","sha256":digest(q),"labels":LABELS,
                   "input":{"shape":[1,160,160,3],"color":"RGB","real_range":[0,255],"resize":"bilinear_stretch","orientation":"EXIF corrected","dtype":"int8"},
                   "output":{"kind":"logits","dtype":"int8","temperature":temp,"research_policy":policy}}
        (out/"candidate_manifest.json").write_text(json.dumps(candidate,indent=2),encoding="utf-8")
        print(json.dumps(report,indent=2),flush=True)
if __name__=="__main__":main()
