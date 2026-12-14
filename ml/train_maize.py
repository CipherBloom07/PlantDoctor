"""Research-only maize model training from a manually reviewed, Zimbabwe-field-tested manifest."""
import argparse
import json
from pathlib import Path
import tensorflow as tf
from train import ARCHITECTURES,SEED,fit_model,export,load_rows,predict_tflite,digest
from metrics import calibrate,evaluate
from maize_data import validate_maize_manifest

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--manifest",required=True)
    p.add_argument("--root",required=True)
    p.add_argument("--out",required=True)
    p.add_argument("--labels",default="ml/maize_pilot_labels.json")
    p.add_argument("--epochs",type=int,default=15)
    p.add_argument("--fine-tune",type=int,default=5)
    p.add_argument("--batch",type=int,default=16)
    p.add_argument("--weights",choices=["imagenet","random"],default="imagenet")
    args=p.parse_args()
    if args.epochs<1 or args.fine_tune<0 or args.batch<1: p.error("Invalid training settings")
    labels=json.loads(Path(args.labels).read_text(encoding="utf-8"))["labels"]
    validate_maize_manifest(args.manifest,args.root,set(labels))
    splits=load_rows(args.manifest,args.root,labels)
    out=Path(args.out);out.mkdir(parents=True,exist_ok=False)
    scores={}
    for arch in ARCHITECTURES:
        model=fit_model(arch,labels,splits,args)
        folder=out/arch
        export(model,splits["train"],folder)
        logits,timing=predict_tflite(folder/"int8.tflite",splits["validation"])
        val_y=[y for _,y in splits["validation"]]
        temp=calibrate(logits,val_y)
        scores[arch]={"validation":evaluate(logits,val_y,labels,temp),"latency":timing,
                      "bytes":(folder/"int8.tflite").stat().st_size,"temperature":temp}
        del model
        tf.keras.backend.clear_session()
    eligible=[a for a in ARCHITECTURES if scores[a]["bytes"]<10_000_000]
    if not eligible: raise RuntimeError("No maize model meets research size target")
    chosen=max(eligible,key=lambda a:(scores[a]["validation"]["macro_f1"],-scores[a]["bytes"]))
    folder=out/chosen
    test=splits["test"];truth=[y for _,y in test]
    q,qt=predict_tflite(folder/"int8.tflite",test)
    f,ft=predict_tflite(folder/"float.tflite",test)
    report={"status":"RESEARCH_ONLY_NOT_APPROVED","crop":"maize","chosen":chosen,"labels":labels,
      "seed":SEED,"settings":vars(args),"tensorflow_version":tf.__version__,
      "manifest_sha256":digest(args.manifest),"validation_comparison":scores,
      "test_int8":evaluate(q,truth,labels,scores[chosen]["temperature"]),
      "test_float":evaluate(f,truth,labels,calibrate(*predict_tflite(folder/"float.tflite",splits["validation"])[:1],
                                                   [y for _,y in splits["validation"]])),
      "top1_agreement":float((q.argmax(1)==f.argmax(1)).mean()),
      "int8_latency":qt,"float_latency":ft,
      "limitations":["Public-source results are not Zimbabwe field performance",
       "No plant-presence/unknown rejection gate is implied by this classifier",
       "Model is not approved for Android diagnosis or prescriptions",
       "Independent field groups and expert labels must be audited"]}
    (out/"evaluation.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
    meta={"status":"RESEARCH_ONLY_NOT_APPROVED","app_install_allowed":False,"crop":"maize",
      "model":chosen+"/int8.tflite","sha256":digest(folder/"int8.tflite"),"labels":labels,
      "input":{"shape":[1,160,160,3],"color":"RGB","real_range":[0,255],
       "resize":"bilinear_stretch","orientation":"EXIF corrected","dtype":"int8"},
      "output":{"kind":"logits","dtype":"int8","temperature":scores[chosen]["temperature"]}}
    (out/"candidate_manifest.json").write_text(json.dumps(meta,indent=2),encoding="utf-8")
    print(json.dumps(report,indent=2))
if __name__=="__main__":main()
