"""Download public Makerere archives to a local quarantine; never approve labels."""
import argparse
import hashlib
import json
import os
import shutil
import tempfile
import urllib.request
import zipfile
from pathlib import Path

SOURCE = "https://github.com/AI-Lab-Makerere/ibean"
URLS = {split: f"https://storage.googleapis.com/ibeans/{split}.zip" for split in ("train", "validation", "test")}
LIMIT = 300 * 1024 * 1024
CLASSES = {"bean_rust", "healthy", "angular_leaf_spot"}
EXTENSIONS = {".jpg", ".jpeg", ".png"}
def extract(archive, destination, split):
    counts = {}
    with zipfile.ZipFile(archive) as z:
        if sum(item.file_size for item in z.infolist()) > 600 * 1024 * 1024:
            raise ValueError("Archive exceeds extraction limit")
        for item in z.infolist():
            if item.is_dir():
                continue
            parts = Path(item.filename.replace("\\", "/")).parts
            if len(parts) < 2 or parts[-2] not in CLASSES or Path(parts[-1]).suffix.lower() not in EXTENSIONS:
                continue
            if any(p in {"..", ".", "/"} or ":" in p for p in parts):
                raise ValueError("Unsafe archive path")
            name = parts[-1]
            if not name or name in {".", ".."}:
                raise ValueError("Invalid filename")
            target = destination / split / parts[-2] / name
            target.parent.mkdir(parents=True, exist_ok=True)
            with z.open(item) as src, target.open("xb") as dst:
                shutil.copyfileobj(src, dst)
            counts[parts[-2]] = counts.get(parts[-2], 0) + 1
    if not counts or set(counts) != CLASSES:
        raise ValueError("Archive missing expected source classes")
    return counts

def acquire(root):
    root = Path(root).resolve()
    root.mkdir(parents=True, exist_ok=True)
    target = root / "makerere"
    if target.exists():
        raise FileExistsError("Existing quarantine preserved; choose a new root")
    with tempfile.TemporaryDirectory(prefix="makerere-", dir=root) as tmp:
        tmp = Path(tmp)
        extracted = tmp / "images"
        report = {"source":SOURCE,"declared_license":"MIT","status":"QUARANTINED_NOT_REVIEWED","archives":{}}
        for split, url in URLS.items():
            archive = tmp / (split + ".zip")
            sha = hashlib.sha256()
            total = 0
            with urllib.request.urlopen(url, timeout=60) as response, archive.open("xb") as out:
                while chunk := response.read(1024 * 1024):
                    total += len(chunk)
                    if total > LIMIT:
                        raise ValueError("Download exceeds configured limit")
                    sha.update(chunk); out.write(chunk)
            counts = extract(archive, extracted, split)
            report["archives"][split] = {"url":url,"sha256":sha.hexdigest(),"bytes":total,"counts":counts}
            archive.unlink()
        (extracted/"source_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
        os.rename(extracted, target)
    return report

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", default="ml/data")
    args = parser.parse_args()
    print(json.dumps(acquire(args.root), indent=2))
