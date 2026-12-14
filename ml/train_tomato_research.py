"""Actual three-class controlled-image tomato benchmark, not approved for field diagnosis."""
import argparse
import json
import tempfile
import hashlib
from collections import Counter
from pathlib import Path
from types import SimpleNamespace
from tomato_source import REPO,LABELS,metadata,archive,fetch,selected,extract_selected,partition
from train import fit_model,export,predict_tflite,digest,SIZE,SEED
from metrics import probabilities,evaluate,calibrate

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--cache",default="ml/data/tomato/cache")
    p.add_argument("--out",default="ml/runs/tomato-research")
    args=p.parse_args()
    out=Path(args.out);out.mkdir(parents=True,exist_ok=False)
    revision,size,sha=metadata()
    base=f"{REPO}/resolve/{revision}"
    train=fetch(base+"/splits/color_train.txt",12*1024*1024)
    test=fetch(base+"/splits/color_test.txt",12*1024*1024)
    leaves=fetch(base+"/leaf_grouping/leaf-map.json",20*1024*1024)
    rows,audit=selected(train.decode().splitlines(),test.decode().splitlines(),json.loads(leaves))
    print("TOMATO SOURCE GROUP AUDIT:",json.dumps(audit),flush=True)
    path=archive(revision,size,sha,Path(args.cache))
    with tempfile.TemporaryDirectory(prefix="tomato-research-") as tmp:
        root=Path(tmp)/"images"
        clean,quality=extract_selected(path,rows,root)
        splits,challenge=partition(clean)
        counts={s:dict(Counter(LABELS[y] for _,y in rs)) for s,rs in splits.items()}
        report={"revision":revision,"archive_sha256":sha,"archive_bytes":size,"declared_license":"CC-BY-SA-3.0",
                "metadata_sha256":{"train":hashlib.sha256(train).hexdigest(),"test":hashlib.sha256(test).hexdigest(),"leaf_map":hashlib.sha256(leaves).hexdigest()},
                "group_audit":audit,"quality_audit":quality,"counts":counts,"challenge_counts":dict(Counter(c for _,c in challenge))}
        (out/"coverage.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
        print("TOMATO SOURCE COVERAGE:",json.dumps(report),flush=True)
        model=fit_model("mobilenet_v2",LABELS,splits,SimpleNamespace(weights="imagenet",epochs=6,fine_tune=2,batch=16))
        folder=out/"model";export(model,splits["train"],folder)
        q=folder/"int8.tflite";f=folder/"float.tflite"
        vy=[y for _,y in splits["validation"]];ty=[y for _,y in splits["test"]]
        qv,_=predict_tflite(q,splits["validation"]);fv,_=predict_tflite(f,splits["validation"])
        qt=calibrate(qv,vy);ft=calibrate(fv,vy)
        qp,ql=predict_tflite(q,splits["test"]);fp,fl=predict_tflite(f,splits["test"])
        qr=evaluate(qp,ty,LABELS,qt);fr=evaluate(fp,ty,LABELS,ft)
        for m in (qr,fr):
            for key in ("top3","negative_false_acceptance","accepted_accuracy","acceptance_rate"):m.pop(key,None)
        cp,_=predict_tflite(q,challenge);confidence=probabilities(cp,qt).max(axis=1)
        challenge_result={}
        for cls in sorted({c for _,c in challenge}):
            mask=[i for i,(_,c) in enumerate(challenge) if c==cls]
            challenge_result[cls]={"count":len(mask),"fraction_confidence_at_least_0_8":float((confidence[mask]>=.8).mean())}
        result={"status":"RESEARCH_ONLY_NOT_APPROVED","app_install_allowed":False,
                "source":REPO,"citation":"Mohanty, Hughes and Salathe (2016), doi:10.3389/fpls.2016.01419",
                "coverage":report,"labels":LABELS,"test_int8":qr,"test_float":fr,
                "int8_bytes":q.stat().st_size,"float_bytes":f.stat().st_size,
                "int8_invoke_timing":ql,"float_invoke_timing":fl,
                "unsupported_disease_confidence_challenge":challenge_result,
                "limitations":["Author-declared licence; loader notes verification uncertainty; no weight redistribution",
                "Upstream labels not independently reviewed","Controlled leaf photographs, not Zimbabwe field images",
                "Upstream leaf groups used where available; near duplicates and capture independence not guaranteed",
                "No validated unknown/nonplant rejection or bacterial wilt or whitefly recognition"]}
        (out/"evaluation.json").write_text(json.dumps(result,indent=2),encoding="utf-8")
        meta={"status":"RESEARCH_ONLY_NOT_APPROVED","app_install_allowed":False,"model":"model/int8.tflite",
              "sha256":digest(q),"labels":LABELS,"model_size_target_met":q.stat().st_size<10_000_000,
              "input":{"shape":[1,SIZE,SIZE,3],"color":"RGB","real_range":[0,255],"resize":"bilinear_stretch","orientation":"EXIF corrected","dtype":"int8"},
              "output":{"kind":"logits","dtype":"int8","temperature":qt}}
        (out/"candidate_manifest.json").write_text(json.dumps(meta,indent=2),encoding="utf-8")
        print(json.dumps(result,indent=2),flush=True)
        print("TOMATO_RESEARCH_COMPLETE_NOT_APPROVED",flush=True)
if __name__=="__main__":main()
