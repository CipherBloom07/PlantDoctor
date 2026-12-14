"""Inventory candidate folders without asserting rights, identity, or split suitability."""
import argparse
import csv
import hashlib
import json
from collections import Counter
from pathlib import Path

MAPPING = json.loads(Path(__file__).with_name("source_mapping.json").read_text(encoding="utf-8"))
FIELDS = ["path","source_key","original_label","proposed_label","original_split","sha256","review_status",
          "reviewer","license","source","group_id","split","field_image","consent_status","country","review_evidence"]
def inventory(root, output, report):
    root = Path(root).resolve()
    if not root.is_dir():
        raise ValueError("Data root not found")
    output, report = Path(output), Path(report)
    if output.exists() or report.exists() or output.resolve()==report.resolve():
        raise FileExistsError("Refusing to overwrite review data")
    rows = []
    counts, duplicates = Counter(), Counter()
    seen = {}
    conflicts = set()
    for key, folders in MAPPING.items():
        base = root / key
        if not base.is_dir():
            continue
        for image in sorted(base.rglob("*")):
            if not image.is_file() or image.is_symlink() or image.suffix.lower() not in {".jpg",".jpeg",".png",".webp"}:
                continue
            if not image.resolve().is_relative_to(root):
                raise ValueError("Image outside data root")
            original = image.parent.name
            if original not in folders:
                continue
            original_split = next((x for x in image.relative_to(base).parts[:-1] if x in {"train","validation","test"}),"UNASSIGNED")
            with image.open("rb") as f:
                digest = hashlib.file_digest(f, "sha256").hexdigest()
            label = folders[original]
            if digest in seen:
                duplicates[label] += 1
                old = seen[digest]
                if old["proposed_label"] != label or old["original_split"] != original_split:
                    conflicts.add(digest)
                continue
            row = dict.fromkeys(FIELDS, "")
            row.update(path=image.relative_to(root).as_posix(), source_key=key, original_label=original,
                       proposed_label=label, original_split=original_split, sha256=digest, review_status="PENDING")
            seen[digest] = row
            rows.append(row)
            counts[label] += 1
    rows = [row for row in rows if row["sha256"] not in conflicts]
    counts = Counter(row["proposed_label"] for row in rows)
    if not rows:
        raise ValueError("No mapped candidate images found")
    with output.open("x", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS); writer.writeheader(); writer.writerows(rows)
    labels = json.loads(Path(__file__).with_name("labels.json").read_text())["labels"]
    result = {"status":"CANDIDATES_ONLY","candidate_count":len(rows),"approved_count":0,
              "candidates_by_label":{label:counts[label] for label in labels},
              "exact_duplicate_files_skipped":dict(duplicates), "conflicting_duplicate_hashes":sorted(conflicts)}
    with report.open("x", encoding="utf-8") as f:
        json.dump(result, f, indent=2)
    return result

if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--root", required=True)
    p.add_argument("--output", required=True)
    p.add_argument("--report", required=True)
    args = p.parse_args()
    print(json.dumps(inventory(args.root,args.output,args.report), indent=2))
