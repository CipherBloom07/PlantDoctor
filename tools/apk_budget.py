"""Report actual debug APK size and native-library footprint. No device performance inference."""
import argparse,json,zipfile
from pathlib import Path
def inspect(path):
    with zipfile.ZipFile(path) as z:
        native={}
        for info in z.infolist():
            p=info.filename.split("/")
            if len(p)>=3 and p[0]=="lib" and p[-1].endswith(".so"):
                a=native.setdefault(p[1],{"uncompressed_bytes":0,"compressed_bytes":0})
                a["uncompressed_bytes"]+=info.file_size;a["compressed_bytes"]+=info.compress_size
        models=[i.filename for i in z.infolist() if i.filename.endswith((".tflite",".onnx"))]
    return {"file":path.name,"apk_bytes":path.stat().st_size,"target_bytes":25_000_000,
            "apk_size_target_met":path.stat().st_size<25_000_000,"native_libraries":native,"bundled_model_files":models,
            "scope":"debug APK archive only, not installed size, release size or device RAM"}
def main():
    p=argparse.ArgumentParser();p.add_argument("--directory",required=True);p.add_argument("--out",required=True);a=p.parse_args()
    paths=sorted(Path(a.directory).glob("*.apk"))
    if not paths:raise SystemExit("No APKs found")
    report={"apks":[inspect(p) for p in paths],"production_ready":False}
    Path(a.out).write_text(json.dumps(report,indent=2),encoding="utf-8")
    print("APK SIZE AUDIT:",json.dumps(report),flush=True)
if __name__=="__main__":main()
