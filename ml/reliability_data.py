"""Pinned Makerere leaf partitions and public Fashion-MNIST non-plant proxies."""
import gzip
import hashlib
import struct
import urllib.request
from collections import Counter,defaultdict
from pathlib import Path
from acquire_makerere import file_digest

LABELS=["beans_healthy","beans_1","angular_leaf_spot_research","nonplant_proxy"]
SPLITS=("train","validation","test")
LEAF_MAP={"healthy":0,"bean_rust":1,"angular_leaf_spot":2}
FASHION_URL="https://raw.githubusercontent.com/zalandoresearch/fashion-mnist/master/data/fashion/"
FASHION_FILES={
    "train-images-idx3-ubyte.gz":("8d4fb7e6c68d591d4c3dfef9ec88bf0d",60000),
    "t10k-images-idx3-ubyte.gz":("bef4ecab320f06d8554ea6380940ec79",10000),
}
def leaf_rows(root):
    root=Path(root).resolve()
    entries=defaultdict(list)
    for split in SPLITS:
        for name,label in LEAF_MAP.items():
            folder=root/split/name
            if not folder.is_dir():
                raise ValueError(f"Missing leaf directory: {split}/{name}")
            for p in sorted(folder.iterdir()):
                if p.is_symlink() or not p.is_file() or p.suffix.lower() not in {".jpg",".jpeg",".png"}:
                    continue
                if not p.resolve().is_relative_to(root):
                    raise ValueError("Image path outside root")
                entries[file_digest(p)].append((p,split,label))
    rows={s:[] for s in SPLITS}
    conflicts=duplicates=0
    for group in entries.values():
        if len({(s,l) for _,s,l in group})>1:
            conflicts+=len(group)
            continue
        duplicates+=len(group)-1
        p,s,l=group[0]
        rows[s].append((p,l))
    return rows,{"conflicting_leaf_files_removed":conflicts,"leaf_duplicates_removed":duplicates}

def read_fashion(cache,name):
    cache.mkdir(parents=True,exist_ok=True)
    path=cache/name
    md5,n=FASHION_FILES[name]
    if not path.exists():
        # Published upstream MD5 is a byte-integrity check, not a signature.
        with urllib.request.urlopen(FASHION_URL+name,timeout=120) as response:
            data=response.read(32*1024*1024+1)
        if len(data)>32*1024*1024 or hashlib.md5(data).hexdigest()!=md5:
            raise ValueError("Fashion-MNIST archive checksum failed")
        with path.open("xb") as f: f.write(data)
    data=path.read_bytes()
    if hashlib.md5(data).hexdigest()!=md5:
        raise ValueError("Cached Fashion-MNIST archive checksum failed")
    with gzip.open(path,"rb") as f:
        header=f.read(16)
        if struct.unpack(">IIII",header)!=(2051,n,28,28):
            raise ValueError("Invalid Fashion-MNIST header")
        pixels=f.read(n*784+1)
        if len(pixels)!=n*784:
            raise ValueError("Invalid Fashion-MNIST pixel count")
    return pixels,n,hashlib.sha256(data).hexdigest()

def add_proxies(rows, cache, destination):
    import numpy as np
    from PIL import Image
    destination.mkdir(parents=True,exist_ok=False)
    train,n,h1=read_fashion(cache,"train-images-idx3-ubyte.gz")
    test,nt,h2=read_fashion(cache,"t10k-images-idx3-ubyte.gz")
    rng=np.random.default_rng(2026)
    order=rng.permutation(n)
    # Predeclared disjoint indices; source test never enters train/calibration.
    plans={"train":(train,order[:350]),"validation":(train,order[350:470]),
           "test":(test,rng.permutation(nt)[:200])}
    selected=defaultdict(list)
    for split,(raw,indices) in plans.items():
        for index in indices:
            i=int(index)
            px=raw[i*784:(i+1)*784]
            selected[hashlib.sha256(px).hexdigest()].append((split,i,px))
    conflicts=duplicates=0
    for group in selected.values():
        if len({s for s,_,_ in group})>1:
            conflicts+=len(group)
            continue
        duplicates+=len(group)-1
        split,index,px=group[0]
        p=destination/f"{split}-{index}.png"
        Image.frombytes("L",(28,28),px).save(p)
        rows[split].append((p,3))
    counts={}
    for split in SPLITS:
        count=Counter(y for _,y in rows[split])
        if any(count[i]<(20 if split=="train" else 5) for i in range(4)):
            raise ValueError(f"Insufficient four-class data: {split}: {count}")
        counts[split]={name:count[i] for i,name in enumerate(LABELS)}
    return {"counts":counts,"proxy_conflicting_files_removed":conflicts,
            "proxy_duplicate_files_removed":duplicates,
            "fashion_archive_sha256":{"train":h1,"test":h2}}
