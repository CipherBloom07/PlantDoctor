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
MIRROR = "https://huggingface.co/datasets/AI-Lab-Makerere/beans"
URLS = {split: f"{MIRROR}/resolve/main/data/{split}.zip" for split in ("train", "validation", "test")}
# Published Hugging Face archive hashes match the original source dataset_infos.json.
EXPECTED = {
    "train": (143812152, "284fe8456ce20687f4367ae7ad94a64577e7f9fde2c2c6b1c74340ab5dc82715"),
    "validation": (18504213, "90b7aa1c26d91d9afff07a30bbc67a5ea34f1f1397f068d8675be09d7d0c602d"),
    "test": (17708541, "ca67b15d960d1e2fd9d23fd8498ce86818ead90755c630a43baf19ec4af09312"),
}
def verify_archive(split, total, digest):
    if (total, digest) != EXPECTED[split]:
        raise ValueError(f"{split}: archive size or SHA256 mismatch; refusing extraction")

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

def acquire(root, archive_dir=None):
    root = Path(root).resolve()
    root.mkdir(parents=True, exist_ok=True)
    target = root / "makerere"
    if target.exists():
        raise FileExistsError("Existing quarantine preserved; choose a new root")
    with tempfile.TemporaryDirectory(prefix="makerere-", dir=root) as tmp:
        tmp = Path(tmp)
        extracted = tmp / "images"
        report = {"source":SOURCE,"mirror":MIRROR,"declared_license":"MIT","status":"QUARANTINED_NOT_REVIEWED","archives":{}}
        for split, url in URLS.items():
            archive = tmp / (split + ".zip")
            sha = hashlib.sha256()
            total = 0
            print(f"Acquiring {split}.zip...", flush=True)
            if archive_dir is None:
                request = urllib.request.Request(url, headers={"User-Agent":"MundaWise-Dataset/1.1"})
                stream = urllib.request.urlopen(request, timeout=120)
            else:
                stream = (Path(archive_dir) / (split + ".zip")).open("rb")
            with stream as response, archive.open("xb") as out:
                while chunk := response.read(1024 * 1024):
                    total += len(chunk)
                    if total > LIMIT:
                        raise ValueError("Download exceeds configured limit")
                    sha.update(chunk); out.write(chunk)
            verify_archive(split, total, sha.hexdigest())
            print(f"{split}: archive checksum PASS ({total:,} bytes)", flush=True)
            counts = extract(archive, extracted, split)
            report["archives"][split] = {"url":url,"acquisition":"mirror" if archive_dir is None else "local_archive","sha256":sha.hexdigest(),"bytes":total,"counts":counts}
            archive.unlink()
        (extracted/"source_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
        os.rename(extracted, target)
    return report

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", default="ml/data")
    parser.add_argument("--archive-dir", help="Optional folder containing the three original ZIP archives")
    args = parser.parse_args()
    print(json.dumps(acquire(args.root, args.archive_dir), indent=2))
