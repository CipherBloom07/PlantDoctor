"""Prepare a restricted upstream-labelled research benchmark, never a reviewed manifest."""
from collections import Counter, defaultdict
from pathlib import Path
from acquire_makerere import file_digest

LABELS = ["beans_healthy", "beans_1"]
MAPPING = {"healthy": 0, "bean_rust": 1, "angular_leaf_spot": 2}
SPLITS = ("train", "validation", "test")
def prepare(root):
    root = Path(root).resolve()
    by_hash = defaultdict(list)
    for split in SPLITS:
        for original, label in MAPPING.items():
            folder = root / split / original
            if not folder.is_dir():
                raise ValueError(f"Missing source folder: {split}/{original}")
            for path in sorted(folder.iterdir()):
                if path.is_symlink() or not path.is_file() or path.suffix.lower() not in {".jpg",".jpeg",".png"}:
                    continue
                if not path.resolve().is_relative_to(root):
                    raise ValueError("Image outside source root")
                by_hash[file_digest(path)].append((path, split, label))
    rows = {s:[] for s in SPLITS}
    challenge = []
    duplicates = conflicts = 0
    for group in by_hash.values():
        if len({(s,l) for _,s,l in group}) > 1:
            conflicts += len(group)
            continue
        duplicates += len(group)-1
        path, split, label = group[0]
        if label == 2:
            if split == "test":
                challenge.append((path,label))
        else:
            rows[split].append((path,label))
    counts = {}
    for split, samples in rows.items():
        count = Counter(label for _,label in samples)
        floor = 20 if split == "train" else 5
        if any(count[i] < floor for i in range(len(LABELS))):
            raise ValueError(f"Insufficient pilot coverage in {split}: {count}")
        counts[split] = {name:count[i] for i,name in enumerate(LABELS)}
    if not challenge:
        raise ValueError("Missing out-of-scope challenge images")
    return rows, challenge, {"counts":counts,"challenge_count":len(challenge),
                             "same_partition_duplicate_files_removed":duplicates,
                             "conflicting_duplicate_files_removed":conflicts}
