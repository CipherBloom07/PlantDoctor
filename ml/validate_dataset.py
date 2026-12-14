"""Validate a local dataset manifest; never download or upload photographs."""
import argparse
import csv
import hashlib
import json
import re
from pathlib import Path

FIELDS = {"path", "label", "source", "license", "reviewer", "group_id", "split", "sha256", "field_image", "consent_status"}
SPLITS = {"train", "validation", "test"}
def validate(manifest, root, labels):
    root = Path(root).resolve()
    seen_paths, seen_hashes, groups, coverage = set(), set(), {}, set()
    count = 0
    with Path(manifest).open(newline="", encoding="utf-8-sig") as fh:
        reader = csv.DictReader(fh)
        if not FIELDS.issubset(reader.fieldnames or []):
            raise ValueError("Missing required manifest columns")
        for line, row in enumerate(reader, 2):
            def require(ok, reason):
                if not ok:
                    raise ValueError(f"Row {line}: {reason}")
            require(all((row.get(k) or "").strip() for k in FIELDS), "empty required field")
            require(row["label"] in labels and row["split"] in SPLITS, "unknown label or split")
            require(row["consent_status"] in {"PUBLIC_LICENSE_REVIEWED", "EXPLICIT_CONSENT_RECORDED"}, "permission review required")
            require(row["field_image"] in {"true", "false"}, "invalid field_image flag")
            require(row["split"] != "test" or row["field_image"] == "true", "test must be field images")
            path = (root / row["path"]).resolve()
            require(path.is_relative_to(root) and path.is_file() and path.suffix.lower() in {".jpg", ".jpeg", ".png", ".webp"}, "invalid image path")
            require(path not in seen_paths, "duplicate path")
            digest = row["sha256"].lower()
            require(bool(re.fullmatch(r"[0-9a-f]{64}", digest)), "invalid hash")
            with path.open("rb") as image:
                actual = hashlib.file_digest(image, "sha256").hexdigest()
            require(actual == digest, "hash mismatch")
            require(digest not in seen_hashes, "duplicate image bytes")
            group = row["group_id"]
            require(group not in groups or groups[group] == row["split"], "capture group crosses splits")
            groups[group] = row["split"]
            seen_paths.add(path); seen_hashes.add(digest); coverage.add((row["label"], row["split"]))
            count += 1
    missing = {(label, split) for label in labels for split in SPLITS} - coverage
    if missing:
        raise ValueError(f"Missing label/split coverage: {sorted(missing)}")
    return count
if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--manifest", required=True)
    parser.add_argument("--root", required=True)
    args = parser.parse_args()
    labels = json.loads(Path(__file__).with_name("labels.json").read_text(encoding="utf-8"))["labels"]
    print("Validated manifest rows:", validate(args.manifest, args.root, set(labels)))
