"""Four-output public-source research experiment; no farmer diagnosis authorization."""
import argparse
import json
import tempfile
from pathlib import Path
from types import SimpleNamespace
import numpy as np
import tensorflow as tf
from acquire_makerere import EXPECTED,URLS,download,extract,verify_archive,file_digest
from reliability_data import LABELS,leaf_rows,add_proxies
from reliability_policy import select,metrics
from train import fit_model,export,predict_tflite,SIZE,SEED
from metrics import probabilities,calibrate,evaluate

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--archives",default="ml/data/.makerere-downloads")
    p.add_argument("--fashion-cache",default="ml/data/.fashion-mnist")
    p.add_argument("--out",required=True)
    p.add_argument("--epochs",type=int,default=6)
    p.add_argument("--fine-tune",type=int,default=2)
    p.add_argument("--batch",type=int,default=16)
    p.add_argument("--weights",choices=["imagenet","random"],default="imagenet")
    args=p.parse_args()
    if min(args.epochs,args.batch)<1 or args.fine_tune<0:
        p.error("Invalid training settings")
    out=Path(args.out)
    if out.exists(): raise FileExistsError("Choose a new output folder")
    with tempfile.TemporaryDirectory(prefix="mundawise-reliability-") as tmp:
        root=Path(tmp)
        for split in ("validation","test","train"):
            archive=download(split,URLS[split],Path(args.archives))
            verify_archive(split,archive.stat().st_size,file_digest(archive))
            extract(archive,root/"leaf",split)
        rows,coverage=leaf_rows(root/"leaf")
        coverage.update(add_proxies(rows,Path(args.fashion_cache),root/"proxy"))
        print("RELIABILITY SOURCE COVERAGE:",json.dumps(coverage),flush=True)
        arch="mobilenet_v2"
        model=fit_model(arch,LABELS,rows,SimpleNamespace(weights=args.weights,epochs=args.epochs,fine_tune=args.fine_tune,batch=args.batch))
        out.mkdir(parents=True,exist_ok=False)
        folder=out/"research"
        export(model,rows["train"],folder)
        qpath=folder/"int8.tflite"
        fpath=folder/"float.tflite"
        yv=[y for _,y in rows["validation"]]
        qv,_=predict_tflite(qpath,rows["validation"])
        fv,_=predict_tflite(fpath,rows["validation"])
        qt=calibrate(qv,yv)
        ft=calibrate(fv,yv)
        pv=probabilities(qv,qt)
        policy=select(pv,yv)
        # Policy frozen before test inference.
        (out/"frozen_validation_policy.json").write_text(json.dumps(policy,indent=2),encoding="utf-8")
        yt=np.asarray([y for _,y in rows["test"]])
        q,qtime=predict_tflite(qpath,rows["test"])
        f,ftime=predict_tflite(fpath,rows["test"])
        pt=probabilities(q,qt)
        leaf=yt<3
        supported=yt<2
        leaf_report=evaluate(q[leaf],yt[leaf],LABELS,qt)
        leaf_report.pop("top3",None)
        # Macro F1 over all four labels would be misleading for leaf-only subset.
        leaf_report.pop("macro_f1",None)
        leaf_report.pop("weak_classes",None)
        leaf_report.pop("negative_false_acceptance",None)
        leaf_report.pop("acceptance_rate",None)
        leaf_report.pop("accepted_accuracy",None)
        full=evaluate(q,yt,LABELS,qt)
        for k in ("top3","negative_false_acceptance","acceptance_rate","accepted_accuracy"):
            full.pop(k,None)
        report={"status":"RESEARCH_ONLY_NOT_APPROVED","app_install_allowed":False,
                "labels":LABELS,"architecture":arch,"seed":SEED,"settings":vars(args),
                "tensorflow_version":tf.__version__,"coverage":coverage,
                "makerere_archive_sha256":{s:v[1] for s,v in EXPECTED.items()},
                "validation_policy":policy,"validation_selective_metrics":metrics(pv,yv,policy),
                "test_selective_metrics":metrics(pt,yt,policy),
                "test_four_output_raw":full,"test_leaf_raw":leaf_report,
                "test_supported_raw_accuracy":float((q[supported].argmax(1)==yt[supported]).mean()),
                "test_float_raw_accuracy":float((f.argmax(1)==yt).mean()),
                "top1_agreement":float((q.argmax(1)==f.argmax(1)).mean()),
                "int8_bytes":qpath.stat().st_size,"float_bytes":fpath.stat().st_size,
                "int8_invoke_timing":qtime,"float_invoke_timing":ftime,
                "temperature_int8":qt,"temperature_float":ft,
                "limitations":["Makerere upstream labels not independently reviewed",
                    "Same source test reused across development stages; no fresh external field evaluation",
                    "No near-duplicate or capture-group independence audit",
                    "Fashion-MNIST is 28x28 grayscale product imagery, upscaled to RGB; proxy only",
                    "Angular leaf spot is a trained exclusion category, not an unseen disease",
                    "No general unknown rejection or reliable crop identification",
                    "No Zimbabwe or Android field validation"]}
        meta={"status":"RESEARCH_ONLY_NOT_APPROVED","app_install_allowed":False,
              "model":"research/int8.tflite","sha256":file_digest(qpath),"labels":LABELS,
              "model_size_target_met":qpath.stat().st_size<10_000_000,
              "input":{"shape":[1,SIZE,SIZE,3],"color":"RGB","real_range":[0,255],
                       "resize":"bilinear_stretch","orientation":"EXIF corrected","dtype":"int8"},
              "output":{"kind":"logits","dtype":"int8","temperature":qt,"research_policy":policy}}
        (out/"evaluation.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
        (out/"candidate_manifest.json").write_text(json.dumps(meta,indent=2),encoding="utf-8")
        print(json.dumps(report,indent=2),flush=True)
        print("RELIABILITY_RESEARCH_COMPLETE; NOT APPROVED FOR FIELD USE",flush=True)
if __name__=="__main__":main()
