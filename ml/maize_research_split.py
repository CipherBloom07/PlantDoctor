"""Source-only grouped development split; dHash grouping is not true capture-group evidence."""
import random
from collections import Counter,defaultdict
from pathlib import PurePosixPath

LABELS=("maize_healthy","maize_streak_virus","maize_fall_armyworm_damage")
SPLITS=("train","validation","test")
FLOORS=(20,5,5)
def prepare(rows,seed=2026):
    rows=sorted((r for r in rows if r["status"]=="PENDING"),key=lambda r:r["path"])
    if not rows or any(r["label"] not in LABELS for r in rows):
        raise ValueError("Missing or unexpected candidate labels")
    # No invented split for an archive with explicit upstream partitions.
    reserved={"train","training","val","validation","valid","test","testing"}
    if any(reserved.intersection(p.lower() for p in PurePosixPath(r["path"]).parts[:-1]) for r in rows):
        raise ValueError("Upstream partition detected; inspect original split before training")
    if len({r["path"] for r in rows})!=len(rows) or len({r["sha256"] for r in rows})!=len(rows):
        raise ValueError("Duplicate pending rows")
    if len(rows)>10000: raise ValueError("Too many candidates for bounded pairwise grouping")
    hashes=[int(r["dhash64"],16) for r in rows]
    if any(h<0 or h>=2**64 for h in hashes): raise ValueError("Invalid image fingerprint")
    parents=list(range(len(rows)))
    def find(i):
        while parents[i]!=i:
            parents[i]=parents[parents[i]];i=parents[i]
        return i
    for i,h in enumerate(hashes):
        for j in range(i):
            if (h^hashes[j]).bit_count()<=6:
                a,b=find(i),find(j)
                if a!=b: parents[a]=b
    groups=defaultdict(list)
    for i,r in enumerate(rows):groups[find(i)].append(r)
    by_label=defaultdict(list);conflicts=0
    for group in groups.values():
        if len({r["label"] for r in group})>1:
            conflicts+=len(group);continue
        by_label[group[0]["label"]].append(group)
    rng=random.Random(seed)
    output={s:[] for s in SPLITS};group_counts={}
    for label in LABELS:
        gs=by_label[label]
        rng.shuffle(gs)
        # Allocate whole heuristic clusters, balancing target ratios by image counts.
        buckets=[[],[],[]];sizes=[0,0,0];total=sum(map(len,gs))
        targets=[total*.70,total*.15,total*.15]
        if len(gs)<3: raise ValueError("Insufficient heuristic groups for "+label)
        for group in sorted(gs,key=len,reverse=True):
            slot=max(range(3),key=lambda i:targets[i]-sizes[i])
            buckets[slot].append(group);sizes[slot]+=len(group)
        if any(n<floor for n,floor in zip(sizes,FLOORS)) or any(len(b)<2 for b in buckets):
            raise ValueError(f"Insufficient group-separated coverage for {label}: {sizes}")
        group_counts[label]={s:len(buckets[i]) for i,s in enumerate(SPLITS)}
        for i,s in enumerate(SPLITS):
            for group in buckets[i]:
                output[s].extend((r["path"],LABELS.index(label)) for r in group)
    counts={s:dict(Counter(LABELS[y] for _,y in output[s])) for s in SPLITS}
    return output,{"status":"SOURCE_ONLY_HEURISTIC_GROUP_SPLIT","counts":counts,
        "heuristic_groups_by_class":group_counts,"cross_class_near_hash_candidates_withheld":conflicts,
        "dhash_hamming_distance":6,"seed":seed,
        "limitations":["Perceptual hashes are heuristic; capture-group and near-duplicate independence not proven",
                       "Source labels not independently verified","Same Tanzania collection; no external or Zimbabwe test"]}
