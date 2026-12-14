"""Separate source-only maize experiment. Does not bypass the canonical reviewed manifest gate."""
import hashlib
import json
from pathlib import Path
from types import SimpleNamespace
from maize_research_split import prepare,LABELS
from train import fit_model,export,predict_tflite,SEED,SIZE,digest
from metrics import evaluate,calibrate

def run(root,rows,coverage,out):
    root=Path(root).resolve();out=Path(out)
    out.mkdir(parents=True,exist_ok=False)
    split,report=prepare(rows)
    (out/"split_report.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
    print("MAIZE SOURCE RESEARCH SPLIT:",json.dumps(report),flush=True)
    split_hash=hashlib.sha256(json.dumps(split,sort_keys=True).encode()).hexdigest()
    paths={s:[(root/p,y) for p,y in items] for s,items in split.items()}
    # Fix one architecture and settings before reading test scores.
    labels=list(LABELS)
    model=fit_model("mobilenet_v2",labels,paths,SimpleNamespace(weights="imagenet",epochs=8,fine_tune=3,batch=16))
    folder=out/"model"
    export(model,paths["train"],folder)
    q=folder/"int8.tflite";f=folder/"float.tflite"
    vy=[y for _,y in paths["validation"]]
    qv,_=predict_tflite(q,paths["validation"]);fv,_=predict_tflite(f,paths["validation"])
    qt=calibrate(qv,vy);ft=calibrate(fv,vy)
    y=[y for _,y in paths["test"]]
    qp,ql=predict_tflite(q,paths["test"]);fp,fl=predict_tflite(f,paths["test"])
    qr=evaluate(qp,y,labels,qt);fr=evaluate(fp,y,labels,ft)
    for metric in (qr,fr):
        for key in ("top3","negative_false_acceptance","accepted_accuracy","acceptance_rate"):
            metric.pop(key,None)
    result={"status":"RESEARCH_ONLY_NOT_APPROVED","app_install_allowed":False,
        "source":"YEESI v1, https://doi.org/10.5281/zenodo.7729285","source_licence":"CC BY 4.0 (live checked)",
        "labels":labels,"label_status":"UPSTREAM_NOT_INDEPENDENTLY_REVIEWED","architecture":"mobilenet_v2",
        "seed":SEED,"split_sha256":split_hash,"split":report,"archive_sha256":{k:v["sha256"] for k,v in coverage["archives"].items()},
        "test_scope":"Heuristic group-separated same-source development test, not Zimbabwe field validation",
        "test_int8":qr,"test_float":fr,"int8_bytes":q.stat().st_size,"float_bytes":f.stat().st_size,
        "int8_invoke_timing":ql,"float_invoke_timing":fl,
        "top1_agreement":float((qp.argmax(1)==fp.argmax(1)).mean()),
        "limitations":report["limitations"]+["No unknown or non-plant rejection","No verified pest identity or prescriptions","No Android device test"]}
    (out/"evaluation.json").write_text(json.dumps(result,indent=2),encoding="utf-8")
    meta={"status":"RESEARCH_ONLY_NOT_APPROVED","app_install_allowed":False,"model":"model/int8.tflite",
        "sha256":digest(q),"labels":labels,"model_size_target_met":q.stat().st_size<10_000_000,
        "input":{"shape":[1,SIZE,SIZE,3],"color":"RGB","real_range":[0,255],
                 "resize":"bilinear_stretch","orientation":"EXIF corrected","dtype":"int8"},
        "output":{"kind":"logits","dtype":"int8","temperature":qt}}
    (out/"candidate_manifest.json").write_text(json.dumps(meta,indent=2),encoding="utf-8")
    print(json.dumps(result,indent=2),flush=True)
    print("MAIZE_RESEARCH_COMPLETE_NOT_APPROVED",flush=True)
