"""Export only explicitly approved rows; original source test images stay held out."""
import argparse
import csv
from pathlib import Path
from validate_dataset import FIELDS, validate
import json
import tempfile

def export(review, root, output):
    output = Path(output)
    if output.exists():
        raise FileExistsError("Existing manifest preserved")
    labels = set(json.loads(Path(__file__).with_name("labels.json").read_text())["labels"])
    with Path(review).open(newline="", encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    approved = []
    for row in rows:
        if row.get("review_status") != "APPROVED":
            continue
        if not row.get("review_evidence","").strip():
            raise ValueError("Approval evidence missing")
        if row.get("original_split") == "test" and row.get("split") != "test":
            raise ValueError("Original source test image cannot be reassigned")
        if row.get("split") == "test" and row.get("country") != "ZW":
            raise ValueError("Independent MundaWise field test must be Zimbabwean")
        item = {key:row.get(key,"") for key in FIELDS}
        item["label"] = row.get("proposed_label","")
        approved.append(item)
    if not approved:
        raise ValueError("No approved images")
    with tempfile.TemporaryDirectory() as temp:
        candidate = Path(temp)/"manifest.csv"
        with candidate.open("x", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=sorted(FIELDS)); w.writeheader(); w.writerows(approved)
        # Fail closed if any class or split remains missing.
        count = validate(candidate, root, labels)
        with output.open("xb") as f:
            f.write(candidate.read_bytes())
    return count

if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--review", required=True)
    p.add_argument("--root", required=True)
    p.add_argument("--output", required=True)
    args = p.parse_args()
    print("Approved manifest rows:", export(args.review,args.root,args.output))
