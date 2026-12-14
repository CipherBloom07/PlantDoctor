"""Download public Makerere archives to a local quarantine; never approve labels."""
import argparse
import hashlib
import json
import os
import shutil
import tempfile
import urllib.request
import urllib.error
import http.client
import re
import time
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

def file_digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()

def download(split, url, cache, attempts=8, timeout=60):
    """Resume a pinned archive when the server supports Range; never trust partial data."""
    size, digest = EXPECTED[split]
    cache.mkdir(parents=True, exist_ok=True)
    complete = cache / (split + ".zip")
    partial = cache / (split + ".zip.part")
    if complete.exists():
        verify_archive(split, complete.stat().st_size, file_digest(complete))
        print(f"{split}: using verified cached archive", flush=True)
        return complete
    for attempt in range(1, attempts + 1):
        offset = partial.stat().st_size if partial.exists() else 0
        if offset > size:
            raise ValueError(f"{partial}: partial file exceeds expected size; inspect or rename it")
        if offset == size:
            verify_archive(split, offset, file_digest(partial))
            os.replace(partial, complete)
            return complete
        headers = {"User-Agent":"MundaWise-Dataset/1.2", "Accept-Encoding":"identity"}
        if offset:
            headers["Range"] = f"bytes={offset}-"
        print(f"{split}: attempt {attempt}/{attempts}, saved {offset:,}/{size:,} bytes", flush=True)
        try:
            req = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(req, timeout=timeout) as response:
                status = response.status
                if status == 206:
                    match = re.fullmatch(r"bytes (\d+)-(\d+)/(\d+)", response.headers.get("Content-Range", ""))
                    if not match or int(match[1]) != offset or int(match[3]) != size or not offset <= int(match[2]) < size:
                        raise ValueError("Invalid Content-Range; refusing to append")
                    end = int(match[2]) + 1
                    mode = "ab"
                elif status == 200:
                    if offset:
                        print("Server ignored Range; restarting this archive.", flush=True)
                    offset = 0
                    end = size
                    mode = "wb"
                else:
                    raise ValueError(f"Unexpected HTTP status {status}")
                total = offset
                last_report = total
                with partial.open(mode) as out:
                    while chunk := response.read1(128 * 1024):
                        if total + len(chunk) > end:
                            raise ValueError("Response exceeds expected archive range")
                        out.write(chunk)
                        total += len(chunk)
                        if total-last_report >= 2*1024*1024 or total == size:
                            out.flush()
                            print(f"{split}: {total*100/size:.1f}% ({total:,}/{size:,} bytes)", flush=True)
                            last_report = total
                if total != size:
                    raise EOFError("Transfer incomplete; saved bytes retained")
            verify_archive(split, partial.stat().st_size, file_digest(partial))
            os.replace(partial, complete)
            return complete
        except urllib.error.HTTPError as exc:
            if exc.code not in {403,408,416,429,500,502,503,504}:
                raise
            print(f"{split}: HTTP {exc.code}; retrying from saved bytes", flush=True)
        except (OSError, http.client.HTTPException, EOFError) as exc:
            print(f"{split}: {type(exc).__name__}: {exc}; saved bytes retained", flush=True)
        if attempt < attempts:
            time.sleep(min(2**attempt, 30))
    raise RuntimeError(f"{split}: retries exhausted; rerun command to resume from {partial}")

def acquire(root, archive_dir=None, attempts=8, timeout=60):
    root = Path(root).resolve()
    root.mkdir(parents=True, exist_ok=True)
    target = root / "makerere"
    if target.exists():
        raise FileExistsError("Existing quarantine preserved; choose a new root")
    with tempfile.TemporaryDirectory(prefix="makerere-", dir=root) as tmp:
        tmp = Path(tmp)
        extracted = tmp / "images"
        report = {"source":SOURCE,"mirror":MIRROR,"declared_license":"MIT","status":"QUARANTINED_NOT_REVIEWED","archives":{}}
        # Smaller archives first; completed downloads survive a later interruption.
        for split in ("validation", "test", "train"):
            url = URLS[split]
            archive = download(split, url, root / ".makerere-downloads", attempts, timeout) if archive_dir is None else Path(archive_dir) / (split + ".zip")
            total = archive.stat().st_size
            digest = file_digest(archive)
            verify_archive(split, total, digest)
            print(f"{split}: archive checksum PASS ({total:,} bytes)", flush=True)
            counts = extract(archive, extracted, split)
            report["archives"][split] = {"url":url,"acquisition":"mirror" if archive_dir is None else "local_archive","sha256":digest,"bytes":total,"counts":counts}
        (extracted/"source_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
        os.rename(extracted, target)
    return report

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", default="ml/data")
    parser.add_argument("--archive-dir", help="Optional folder containing the three original ZIP archives")
    parser.add_argument("--attempts", type=int, default=8)
    parser.add_argument("--timeout", type=int, default=60)
    args = parser.parse_args()
    if args.attempts < 1 or args.timeout < 1:
        parser.error("attempts and timeout must be positive")
    print(json.dumps(acquire(args.root, args.archive_dir, args.attempts, args.timeout), indent=2))
