"""Validation-frozen research abstention; no production approval."""
import math
from collections import Counter

CONFIDENCES=(.5,.6,.7,.8,.85,.9,.95,.98,.99)
MARGINS=(0,.1,.2,.3,.5,.7)

def summarize(scores,truth,groups,supported,policy):
    rows=[list(map(float,r)) for r in scores]
    if not rows or not(len(rows)==len(truth)==len(groups)):raise ValueError("Incompatible evaluation rows")
    width=len(rows[0])
    if not 0<supported<width:raise ValueError("Exclusion outputs required")
    if any(len(r)!=width or any(not math.isfinite(v) or not 0<=v<=1 for v in r) or abs(sum(r)-1)>1e-5 for r in rows):raise ValueError("Invalid probabilities")
    if any(t not in range(-1,width) for t in truth):raise ValueError("Invalid truth")
    pred=[]
    for r in rows:
        order=sorted(range(width),key=lambda j:r[j],reverse=True)
        i,j=order[:2]
        pred.append(i if policy["enabled"] and i<supported and r[i]>=policy["confidence"] and r[i]-r[j]>=policy["margin"] else -1)
    accepted=[i for i,p in enumerate(pred) if p>=0]
    known=[i for i,t in enumerate(truth) if 0<=t<supported]
    def stats(ix):
        n=len(ix);a=sum(pred[i]>=0 for i in ix);c=sum(pred[i]>=0 and pred[i]==truth[i] for i in ix)
        return {"count":n,"accepted":a,"correct":c,"coverage":a/n if n else None,"correct_coverage":c/n if n else None}
    by_class={str(c):stats([i for i,t in enumerate(truth) if t==c]) for c in range(supported)}
    negatives={g:stats([i for i,x in enumerate(groups) if x==g and (truth[i]<0 or truth[i]>=supported)]) for g in sorted(set(groups)) if any(x==g and (truth[i]<0 or truth[i]>=supported) for i,x in enumerate(groups))}
    return {"count":len(rows),"accepted":len(accepted),"accepted_accuracy":sum(pred[i]==truth[i] for i in accepted)/len(accepted) if accepted else None,
        "supported":stats(known),"by_supported_class":by_class,"negative_groups":negatives,
        "diseased_called_healthy":sum(t!=0 and p==0 for t,p in zip(truth,pred))}

def select(scores,truth,groups,supported):
    # Prespecified criteria: do not tune against the source test set.
    feasible=[]
    for confidence in CONFIDENCES:
        for margin in MARGINS:
            p={"enabled":True,"confidence":confidence,"margin":margin}
            m=summarize(scores,truth,groups,supported,p)
            if (m["accepted_accuracy"] is not None and m["accepted_accuracy"]>=.95
                and m["supported"]["coverage"]>=.70
                and all(v["count"]>=20 and v["correct_coverage"]>=.60 for v in m["by_supported_class"].values())
                and m["negative_groups"] and all(v["count"]>=20 and v["coverage"]<=.05 for v in m["negative_groups"].values())
                and m["diseased_called_healthy"]==0):
                feasible.append((m["supported"]["correct_coverage"],m["accepted_accuracy"],confidence,margin,p))
    if not feasible:return {"enabled":False,"confidence":1.0,"margin":1.0,"reason":"No validation rule meets all research criteria"}
    return dict(max(feasible,key=lambda x:x[:4])[-1],reason="Validation-only exploratory policy")
