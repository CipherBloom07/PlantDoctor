"""Offline, non-destructive dataset review and coverage audit."""
import argparse
import csv
import hashlib
import json
import os
import tempfile
from collections import Counter
from pathlib import Path
from inventory import FIELDS, inventory

LABELS = json.loads(Path(__file__).with_name("labels.json").read_text())["labels"]
FLOORS = {"train":20,"validation":5,"test":5}
STATUSES = {"PENDING","APPROVED","REJECTED"}
REQUIRED = ("reviewer","license","source","group_id","split","field_image","consent_status","country","review_evidence")

def read_rows(path):
    with Path(path).open(newline="",encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        if not set(FIELDS).issubset(reader.fieldnames or []):
            raise ValueError("Invalid review columns")
        rows = list(reader)
    if len({r["sha256"] for r in rows}) != len(rows):
        raise ValueError("Duplicate review hashes")
    return rows

def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f,"sha256").hexdigest()

def validate_row(row, root):
    if row["review_status"] not in STATUSES or row["proposed_label"] not in LABELS:
        raise ValueError("Invalid status or label")
    p = (Path(root).resolve()/row["path"]).resolve()
    if not p.is_relative_to(Path(root).resolve()) or not p.is_file() or digest(p) != row["sha256"]:
        raise ValueError("Image missing or hash changed")
    if row["review_status"] == "APPROVED":
        if any(not row[k].strip() for k in REQUIRED):
            raise ValueError("Approval requires all review evidence fields")
        if row["split"] not in FLOORS or row["field_image"] not in {"true","false"}:
            raise ValueError("Invalid split or field image value")
        if row["consent_status"] not in {"PUBLIC_LICENSE_REVIEWED","EXPLICIT_CONSENT_RECORDED"}:
            raise ValueError("Permission evidence required")
        if row["original_split"] == "test" and row["split"] != "test":
            raise ValueError("Original test is reserved")
        if row["split"] == "test" and (row["country"] != "ZW" or row["field_image"] != "true"):
            raise ValueError("Local test requires Zimbabwe field evidence")
    return p

def audit(rows, root):
    counts, statuses, groups = Counter(), Counter(), {}
    issues = []
    for i,row in enumerate(rows, 2):
        statuses[row["review_status"]] += 1
        try:
            validate_row(row,root)
            if row["review_status"] == "APPROVED":
                group = row["group_id"]
                if group in groups and groups[group] != row["split"]:
                    raise ValueError("Capture group crosses splits")
                groups[group] = row["split"]
                counts[row["proposed_label"],row["split"]] += 1
        except (ValueError,OSError) as exc:
            issues.append({"row":i,"error":str(exc)})
    coverage = {label:{s:{"approved":counts[label,s],"minimum":n,"missing":max(0,n-counts[label,s])}
                       for s,n in FLOORS.items()} for label in LABELS}
    ready = not issues and all(x["missing"]==0 for item in coverage.values() for x in item.values())
    return {"status":"REVIEW_AUDIT","candidate_count":len(rows),"statuses":dict(statuses),"coverage":coverage,
            "issues":issues,"engineering_minimum_met":ready,"production_approved":False}

def merge(root, existing, output):
    if Path(output).exists():
        raise FileExistsError("Refusing to overwrite review workspace")
    with tempfile.TemporaryDirectory() as temp:
        temp=Path(temp)
        report=inventory(root,temp/"new.csv",temp/"report.json")
        incoming=read_rows(temp/"new.csv")
    old=read_rows(existing) if existing and Path(existing).exists() else []
    by_hash={r["sha256"]:r for r in old}
    excluded=set(report["conflicting_duplicate_hashes"])
    # Conflicts must be re-reviewed, never silently retain a prior approval.
    for row in old:
        if row["sha256"] in excluded:
            row["review_status"]="PENDING"
            row["review_evidence"]=""
    for row in incoming:
        prior=by_hash.get(row["sha256"])
        if prior is None:
            by_hash[row["sha256"]]=row
        elif any(prior[k]!=row[k] for k in ("proposed_label","original_split")):
            prior["review_status"]="PENDING"
            prior["review_evidence"]=""
    rows=list(by_hash.values())
    write_new(output,rows)
    return audit(rows,root)

def write_new(path,rows):
    with Path(path).open("x",newline="",encoding="utf-8") as f:
        w=csv.DictWriter(f,fieldnames=FIELDS,extrasaction="ignore")
        w.writeheader(); w.writerows(rows)

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--root",default="ml/data")
    sub=p.add_subparsers(dest="command",required=True)
    m=sub.add_parser("merge")
    m.add_argument("--existing")
    m.add_argument("--output",required=True)
    a=sub.add_parser("audit")
    a.add_argument("--review",required=True)
    a.add_argument("--report")
    args=p.parse_args()
    if args.command=="merge":
        result=merge(args.root,args.existing,args.output)
    else:
        result=audit(read_rows(args.review),args.root)
        if args.report:
            with Path(args.report).open("x",encoding="utf-8") as f:
                json.dump(result,f,indent=2)
    print(json.dumps(result,indent=2))
if __name__=="__main__":
    main()
