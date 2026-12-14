"""Train a source-only bean benchmark from pinned public archives. Not for field diagnosis."""
import argparse
import json
import tempfile
from pathlib import Path
from types import SimpleNamespace
import numpy as np
import tensorflow as tf
from acquire_makerere import EXPECTED, URLS, SOURCE, MIRROR, download, extract, verify_archive, file_digest
from pilot_data import LABELS, prepare
from train import fit_model, export, predict_tflite, SEED, SIZE
from metrics import probabilities, calibrate, evaluate

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--archives", default="ml/data/.makerere-downloads")
    p.add_argument("--out", required=True)
    p.add_argument("--download", action="store_true")
    p.add_argument("--epochs", type=int, default=6)
    p.add_argument("--fine-tune", type=int, default=2)
    p.add_argument("--batch", type=int, default=16)
    p.add_argument("--weights", choices=["imagenet","random"], default="imagenet")
    args = p.parse_args()
    if args.epochs < 1 or args.fine_tune < 0 or args.batch < 1:
        p.error("Invalid training settings")
    out = Path(args.out)
    if out.exists():
        raise FileExistsError("Choose a new output folder")
    cache = Path(args.archives)
    # Fresh extraction prevents accidental use of modified local review images.
    with tempfile.TemporaryDirectory(prefix="mundawise-pilot-") as temp:
        root = Path(temp)
        for split in ("validation","test","train"):
            path = download(split, URLS[split], cache) if args.download else cache/(split+".zip")
            verify_archive(split, path.stat().st_size, file_digest(path))
            extract(path,root,split)
        splits, challenge, coverage = prepare(root)
        print("SOURCE COVERAGE:",json.dumps(coverage),flush=True)
        config=SimpleNamespace(weights=args.weights,epochs=args.epochs,fine_tune=args.fine_tune,batch=args.batch)
        # Fixed architecture before examining held-out test.
        arch="mobilenet_v2"
        model=fit_model(arch,LABELS,splits,config)
        out.mkdir(parents=True,exist_ok=False)
        folder=out/"research"
        export(model,splits["train"],folder)
        qpath=folder/"int8.tflite"
        fpath=folder/"float.tflite"
        truth_val=[y for _,y in splits["validation"]]
        truth_test=[y for _,y in splits["test"]]
        qv,_=predict_tflite(qpath,splits["validation"])
        fv,_=predict_tflite(fpath,splits["validation"])
        qt=calibrate(qv,truth_val); ft=calibrate(fv,truth_val)
        q, qtime= predict_tflite(qpath,splits["test"])
        f, ftime= predict_tflite(fpath,splits["test"])
        unknown_logits,_=predict_tflite(qpath,challenge)
        challenge_conf=probabilities(unknown_logits,qt).max(axis=1)
        # A two-class model has no unknown output. Confidence alone cannot validate rejection.
        threshold=.8
        report={"status":"RESEARCH_ONLY_NOT_APPROVED","source":SOURCE,"mirror":MIRROR,
                "label_status":"UPSTREAM_LABELS_NOT_INDEPENDENTLY_REVIEWED",
                "test_scope":"Original Makerere Uganda source test; not independent Zimbabwe field validation",
                "labels":LABELS,"architecture":arch,"seed":SEED,"settings":vars(args),
                "tensorflow_version":tf.__version__,"coverage":coverage,
                "archive_sha256":{s:v[1] for s,v in EXPECTED.items()},
                "test_int8":evaluate(q,truth_test,LABELS,qt,threshold),
                "test_float":evaluate(f,truth_test,LABELS,ft,threshold),
                "top1_agreement":float((q.argmax(1)==f.argmax(1)).mean()),
                "int8_bytes":qpath.stat().st_size,"float_bytes":fpath.stat().st_size,
                "int8_invoke_timing":qtime,"float_invoke_timing":ftime,
                "angular_leaf_spot_challenge":{"count":len(challenge),
                    "fraction_above_exploratory_threshold":float((challenge_conf>=threshold).mean()),
                    "threshold":threshold,"interpretation":"Wrong-domain confidence; not a general non-plant rejection test"},
                "limitations":["No independent agronomist review","Capture-group independence not established",
                    "No near-duplicate audit","No non-plant or other crop testing","No Zimbabwe validation",
                    "Top-3 is not meaningful with two classes","No Android latency or memory measurements"]}
        # Exclude misleading top-3 on a binary benchmark.
        for key in ("test_int8","test_float"):
            report[key].pop("top3",None)
        meta={"status":"RESEARCH_ONLY_NOT_APPROVED","app_install_allowed":False,
              "model":"research/int8.tflite","sha256":file_digest(qpath),"labels":LABELS,
              "input":{"shape":[1,SIZE,SIZE,3],"color":"RGB","real_range":[0,255],
                       "resize":"bilinear_stretch","orientation":"EXIF corrected","dtype":"int8"},
              "output":{"kind":"logits","dtype":"int8","temperature":qt},
              "model_size_target_met":qpath.stat().st_size<10_000_000}
        (out/"evaluation.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
        (out/"candidate_manifest.json").write_text(json.dumps(meta,indent=2),encoding="utf-8")
        print(json.dumps(report,indent=2),flush=True)
        print("PILOT_RESEARCH_COMPLETE; NOT APPROVED FOR APP INSTALLATION",flush=True)
if __name__=="__main__":
    main()
