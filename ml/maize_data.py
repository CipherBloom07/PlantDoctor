"""Safe maize archive extraction, candidate inventory, and reviewed-manifest export."""
import argparse
import csv
import hashlib
import json
import os
import re
import shutil
import stat
import zipfile
from collections import Counter
from pathlib import Path, PurePosixPath

IMAGE_EXTENSIONS={".jpg",".jpeg",".png",".webp"}
REVIEW_FIELDS=["path","source_key","original_label","source_split","sha256","proposed_label",
 "review_status","reviewer","review_evidence","license","license_evidence","group_id",
 "split","field_image","consent_status","country","label_method","duplicate_of"]
MANIFEST_FIELDS=["path","label","source","license","reviewer","group_id","split","sha256","field_image","consent_status"]
SPLITS={"train","validation","test"}
CONSENT={"PUBLIC_LICENSE_REVIEWED","EXPLICIT_CONSENT_RECORDED"}

def sha256(path):
    h=hashlib.sha256()
    with Path(path).open("rb") as f:
        for chunk in iter(lambda:f.read(1024*1024),b""): h.update(chunk)
    return h.hexdigest()

def safe_extract_zip(archive,destination,max_uncompressed=30*1024**3,max_files=500000):
    archive=Path(archive)
    dest=Path(destination).resolve()
    if dest.exists(): raise FileExistsError("Destination exists; refusing overwrite")
    with zipfile.ZipFile(archive) as z:
        infos=z.infolist()
        if len(infos)>max_files or sum(i.file_size for i in infos)>max_uncompressed:
            raise ValueError("Archive exceeds extraction safety limits")
        seen=set()
        for item in infos:
            if item.is_dir(): continue
            name=item.filename.replace("\\","/")
            rel=PurePosixPath(name)
            mode=(item.external_attr>>16)&0xFFFF
            if rel.is_absolute() or not rel.parts or any(p in {"",".",".."} or ":" in p for p in rel.parts) or stat.S_ISLNK(mode):
                raise ValueError("Unsafe archive entry")
            normalized=rel.as_posix().casefold()
            if normalized in seen: raise ValueError("Duplicate archive path")
            seen.add(normalized)
            if item.flag_bits & 1: raise ValueError("Encrypted archive entry is not supported")
            if item.file_size>512*1024**2: raise ValueError("Individual archive member exceeds safety limit")
        dest.mkdir(parents=True)
        try:
            for item in infos:
                if item.is_dir(): continue
                rel=PurePosixPath(item.filename.replace("\\","/"))
                target=(dest/Path(*rel.parts)).resolve()
                if not target.is_relative_to(dest): raise ValueError("Archive path escaped destination")
                target.parent.mkdir(parents=True,exist_ok=True)
                with z.open(item) as src,target.open("xb") as dst: shutil.copyfileobj(src,dst,1024*1024)
        except Exception:
            shutil.rmtree(dest,ignore_errors=True)
            raise
    return {"status":"EXTRACTED_TO_QUARANTINE","files":len(infos),"destination":str(dest)}

def inventory(root,output,report):
    root=Path(root).resolve()
    output,report=Path(output),Path(report)
    if not root.is_dir(): raise ValueError("Maize data root not found")
    if output.exists() or report.exists() or output.resolve()==report.resolve():
        raise FileExistsError("Existing review files are preserved")
    rows=[]
    hashes={}
    counts=Counter()
    duplicates=0
    conflicts=[]
    for image in sorted(root.rglob("*")):
        if image.is_symlink() or not image.is_file() or image.suffix.lower() not in IMAGE_EXTENSIONS: continue
        resolved=image.resolve()
        if not resolved.is_relative_to(root): raise ValueError("Image outside maize data root")
        rel=image.relative_to(root).as_posix()
        parts=Path(rel).parts
        source_key=parts[0] if len(parts)>1 else "UNASSIGNED_SOURCE"
        original_label=parts[-2] if len(parts)>1 else "UNLABELLED_FOLDER"
        source_split=next((p.lower() for p in parts[:-1] if p.lower() in SPLITS),"UNASSIGNED")
        digest=sha256(image)
        duplicate_of=hashes.get(digest,"")
        if duplicate_of:
            duplicates+=1
            previous=next(r for r in rows if r["path"]==duplicate_of)
            if previous["original_label"]!=original_label or previous["source_split"]!=source_split:
                conflicts.append({"sha256":digest,"first":duplicate_of,"duplicate":rel})
        else: hashes[digest]=rel
        row={k:"" for k in REVIEW_FIELDS}
        row.update(path=rel,source_key=source_key,original_label=original_label,source_split=source_split,
                   sha256=digest,review_status="PENDING",duplicate_of=duplicate_of)
        rows.append(row)
        counts[(source_key,original_label)]+=1
    if not rows: raise ValueError("No maize candidate images found")
    with output.open("x",newline="",encoding="utf-8") as f:
        w=csv.DictWriter(f,fieldnames=REVIEW_FIELDS);w.writeheader();w.writerows(rows)
    result={"status":"CANDIDATES_ONLY_NOT_APPROVED","candidate_count":len(rows),
            "exact_duplicate_files":duplicates,"conflicting_duplicate_labels":conflicts,
            "counts_by_source_and_original_folder":[{"source":s,"original_folder":l,"count":n}
                for (s,l),n in sorted(counts.items())],
            "approved_count":0,"review_required":True}
    with report.open("x",encoding="utf-8") as f: json.dump(result,f,indent=2)
    return result

def validate_maize_manifest(manifest,root,labels):
    root=Path(root).resolve()
    seen_paths=set();seen_hashes=set();groups={};coverage=set();count=0
    with Path(manifest).open(newline="",encoding="utf-8-sig") as f:
        reader=csv.DictReader(f)
        if not set(MANIFEST_FIELDS).issubset(reader.fieldnames or []):
            raise ValueError("Maize manifest missing required fields")
        for line,row in enumerate(reader,2):
            def need(ok,msg):
                if not ok: raise ValueError(f"Row {line}: {msg}")
            need(all((row.get(k) or "").strip() for k in MANIFEST_FIELDS),"empty required field")
            need(row["label"] in labels and row["split"] in SPLITS,"invalid maize label or split")
            need(row["consent_status"] in CONSENT,"rights/consent review required")
            need(row["field_image"] in {"true","false"},"invalid field_image flag")
            need(row["split"]!="test" or (row["field_image"]=="true" and row.get("country")=="ZW"),
                 "test split must contain Zimbabwe field images")
            need(bool(row.get("review_evidence","").strip()) and bool(row.get("license_evidence","").strip()),
                 "review and licence evidence required")
            path=(root/row["path"]).resolve()
            need(path.is_relative_to(root) and path.is_file() and path.suffix.lower() in IMAGE_EXTENSIONS,"invalid image path")
            need(path not in seen_paths,"duplicate image path")
            digest=row["sha256"].lower()
            need(re.fullmatch(r"[0-9a-f]{64}",digest) is not None,"invalid SHA256")
            need(sha256(path)==digest,"image hash mismatch")
            need(digest not in seen_hashes,"duplicate image bytes")
            group=row["group_id"]
            need(group not in groups or groups[group]==row["split"],"capture group crosses splits")
            groups[group]=row["split"]
            seen_paths.add(path);seen_hashes.add(digest);coverage.add((row["label"],row["split"]));count+=1
    missing={(label,split) for label in labels for split in SPLITS}-coverage
    if missing: raise ValueError(f"Missing label/split coverage: {sorted(missing)}")
    return count

def export_review(review,root,output,labels_file):
    output=Path(output)
    if output.exists(): raise FileExistsError("Existing maize manifest preserved")
    labels=set(json.loads(Path(labels_file).read_text(encoding="utf-8"))["labels"])
    with Path(review).open(newline="",encoding="utf-8-sig") as f: rows=list(csv.DictReader(f))
    approved=[];withheld_source_test=0
    for row in rows:
        if row.get("review_status")!="APPROVED": continue
        if row.get("source_split")=="test" and not (row.get("country")=="ZW" and row.get("split")=="test" and row.get("field_image")=="true"):
            # Keep non-Zimbabwe upstream test images outside the Zimbabwe field test and training data.
            withheld_source_test+=1
            continue
        if row.get("source_split")=="test" and row.get("split")!="test":
            raise ValueError("Original source test images cannot be reassigned to train or validation")
        if row.get("duplicate_of"): raise ValueError("Exact duplicate must be resolved before approval")
        if row.get("proposed_label") not in labels: raise ValueError("Approved row has invalid proposed maize label")
        item={"path":row["path"],"label":row["proposed_label"],"source":row["source_key"],
              "license":row["license"],"reviewer":row["reviewer"],"group_id":row["group_id"],
              "split":row["split"],"sha256":row["sha256"],"field_image":row["field_image"],
              "consent_status":row["consent_status"]}
        item.update(country=row.get("country",""),review_evidence=row.get("review_evidence",""),
                    license_evidence=row.get("license_evidence",""))
        approved.append(item)
    if not approved: raise ValueError("No approved non-test source images; upstream source tests are withheld")
    # Validate using a temporary manifest; then write the canonical required columns.
    import tempfile
    with tempfile.TemporaryDirectory() as tmp:
        candidate=Path(tmp)/"manifest.csv"
        extra=MANIFEST_FIELDS+["country","review_evidence","license_evidence"]
        with candidate.open("x",newline="",encoding="utf-8") as f:
            w=csv.DictWriter(f,fieldnames=extra);w.writeheader();w.writerows(approved)
        count=validate_maize_manifest(candidate,root,labels)
        with output.open("x",newline="",encoding="utf-8") as f:
            w=csv.DictWriter(f,fieldnames=extra);w.writeheader();w.writerows(approved)
    return {"status":"REVIEWED_MANIFEST_EXPORTED","rows":count,"withheld_original_source_test_images":withheld_source_test}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest="command",required=True)
    ex=sub.add_parser("extract");ex.add_argument("--archive",required=True);ex.add_argument("--destination",required=True)
    inv=sub.add_parser("inventory");inv.add_argument("--root",required=True);inv.add_argument("--output",required=True);inv.add_argument("--report",required=True)
    exp=sub.add_parser("export");exp.add_argument("--review",required=True);exp.add_argument("--root",required=True);exp.add_argument("--output",required=True);exp.add_argument("--labels",default="ml/maize_pilot_labels.json")
    args=p.parse_args()
    if args.command=="extract": result=safe_extract_zip(args.archive,args.destination)
    elif args.command=="inventory": result=inventory(args.root,args.output,args.report)
    else: result=export_review(args.review,args.root,args.output,args.labels)
    print(json.dumps(result,indent=2))
if __name__=="__main__":main()
