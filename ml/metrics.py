"""Metrics and validation-only calibration for research classifiers."""
import numpy as np

def probabilities(logits, temperature=1.0):
    if temperature <= 0 or not np.isfinite(temperature):
        raise ValueError("Invalid temperature")
    x = np.asarray(logits, dtype=np.float64) / temperature
    if x.ndim != 2 or not np.isfinite(x).all():
        raise ValueError("Invalid logits")
    e = np.exp(x - x.max(axis=1, keepdims=True))
    return e / e.sum(axis=1, keepdims=True)

def calibrate(logits, y):
    y = np.asarray(y, dtype=int)
    candidates = np.geomspace(0.25, 8.0, 41)
    def loss(t):
        p = probabilities(logits, t)
        return -np.log(np.clip(p[np.arange(len(y)), y], 1e-12, 1)).mean()
    return float(min(candidates, key=loss))

def evaluate(logits, y, labels, temperature=1.0, threshold=0.80):
    y = np.asarray(y, dtype=int)
    p = probabilities(logits, temperature)
    if len(y) == 0 or p.shape != (len(y), len(labels)) or not ((y >= 0) & (y < len(labels))).all():
        raise ValueError("Incompatible labels or predictions")
    top = p.argmax(axis=1)
    conf = p.max(axis=1)
    correct = top == y
    cm = np.zeros((len(labels), len(labels)), dtype=int)
    np.add.at(cm, (y, top), 1)
    by_class = {}
    for i, label in enumerate(labels):
        tp = int(cm[i, i])
        support = int(cm[i].sum())
        predicted = int(cm[:, i].sum())
        prec = tp / predicted if predicted else 0.0
        rec = tp / support if support else 0.0
        by_class[label] = dict(support=support, precision=prec, recall=rec,
                               f1=2*prec*rec/(prec+rec) if prec+rec else 0.0)
    neg = [i for i, name in enumerate(labels) if name in {"unknown", "non_plant"}]
    accepted = (conf >= threshold) & ~np.isin(top, neg)
    negative = np.isin(y, neg)
    ece = 0.0
    for idx in range(10):
        mask = (conf >= idx/10) & (conf < (idx+1)/10 if idx < 9 else conf <= 1)
        if mask.any():
            ece += mask.mean() * abs(correct[mask].mean() - conf[mask].mean())
    k = min(3, len(labels))
    return dict(count=len(y), top1=float(correct.mean()),
                top3=float((np.argsort(p, axis=1)[:, -k:] == y[:, None]).any(axis=1).mean()),
                macro_f1=float(np.mean([v["f1"] for v in by_class.values()])),
                confusion_matrix=cm.tolist(), per_class=by_class,
                ece_10_bins=float(ece), temperature=float(temperature), threshold=float(threshold),
                acceptance_rate=float(accepted.mean()),
                accepted_accuracy=float(correct[accepted].mean()) if accepted.any() else None,
                negative_false_acceptance=float(accepted[negative].mean()) if negative.any() else None,
                weak_classes=[k for k,v in by_class.items() if v["recall"] < .8])
