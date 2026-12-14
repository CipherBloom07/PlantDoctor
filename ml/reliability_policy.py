"""Research abstention rule. Never certifies safety or authorizes app diagnosis."""
import math

def decisions(scores, policy):
    results=[]
    for row in scores:
        p=list(map(float,row))
        if len(p)!=4 or any(not math.isfinite(x) or x<0 or x>1 for x in p) or abs(sum(p)-1)>1e-5:
            raise ValueError("Invalid four-class probabilities")
        order=sorted(range(4),key=lambda i:p[i],reverse=True)
        first,second=order[:2]
        accepted=(policy["enabled"] and first in (0,1) and
                  p[first]>=policy["confidence"] and p[first]-p[second]>=policy["margin"])
        results.append(first if accepted else -1)
    return results

def metrics(scores, truth, policy):
    pred=decisions(scores,policy)
    y=list(map(int,truth))
    if not y or len(y)!=len(pred) or any(i not in range(4) for i in y):
        raise ValueError("Invalid truth")
    support=[i for i,t in enumerate(y) if t<2]
    accepted=[i for i,p in enumerate(pred) if p>=0]
    correct=sum(pred[i]==y[i] for i in accepted)
    def group(label):
        ix=[i for i,t in enumerate(y) if t==label]
        n=sum(pred[i]>=0 for i in ix)
        return {"count":len(ix),"accepted":n,"acceptance_rate":n/len(ix) if ix else None}
    sa=sum(pred[i]>=0 for i in support)
    sc=sum(pred[i]==y[i] for i in support)
    return {"count":len(y),"accepted":len(accepted),
            "accepted_accuracy":correct/len(accepted) if accepted else None,
            "supported_coverage":sa/len(support) if support else None,
            "supported_correct_coverage":sc/len(support) if support else None,
            "angular_leaf_spot_false_acceptance":group(2),
            "nonplant_proxy_false_acceptance":group(3),
            "by_supported_class":{"healthy":group(0),"rust":group(1)}}

def select(scores,truth):
    # Fixed grid and criteria, validation only. No fallback to test-set tuning.
    feasible=[]
    for c in (.5,.6,.7,.8,.85,.9,.95,.98,.99):
        for margin in (.0,.1,.2,.3,.5,.7):
            p={"enabled":True,"confidence":c,"margin":margin}
            m=metrics(scores,truth,p)
            if (m["accepted_accuracy"] is not None and m["accepted_accuracy"]>=.95 and
                m["supported_coverage"] is not None and m["supported_coverage"]>=.70 and
                all(m[k]["acceptance_rate"] is not None and m[k]["acceptance_rate"]<=.05
                    for k in ("angular_leaf_spot_false_acceptance","nonplant_proxy_false_acceptance"))):
                feasible.append((m["supported_correct_coverage"],m["accepted_accuracy"],c,margin,p))
    if not feasible:
        return {"enabled":False,"confidence":1.0,"margin":1.0,"reason":"No validation policy meets exploratory criteria"}
    best=max(feasible,key=lambda item:item[:4])[-1]
    return dict(best,reason="Validation-only exploratory policy; not field approval")
